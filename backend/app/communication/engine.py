import asyncio
from datetime import datetime, timezone
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.audit.service import AuditService, get_audit_service
from app.communication.a2a_models import A2ATaskRequest, A2ATaskResponse
from app.communication.security import sign_a2a_message
from app.config.settings import Settings, get_settings
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.services.agent_registry_service import AgentRegistryService, get_agent_registry_service

REQUIRED_AGENT_OUTPUT_FIELDS: Dict[str, List[str]] = {
    "fraud-detection-agent": ["fraud_assessment_id", "risk_score", "risk_classification", "suspicious_indicators", "explanation"],
    "risk-assessment-agent": ["risk_assessment_id", "risk_score", "risk_category", "identified_factors", "assessment_explanation"],
    "account-verification-agent": ["verification_id", "sender_account_status", "receiver_account_status", "balance_verification", "eligibility_status"],
    "compliance-agent": ["compliance_assessment_id", "compliance_status", "rules_applied", "missing_fields", "identified_violations"],
}


def validate_agent_output(agent_key: str, output: Dict[str, Any]) -> Tuple[bool, List[str]]:
    if not isinstance(output, dict):
        return False, ["Agent output must be a JSON object."]
    required = REQUIRED_AGENT_OUTPUT_FIELDS.get(agent_key, [])
    errors = [f"Missing output field '{field}'" for field in required if field not in output]
    return len(errors) == 0, errors


class A2ACommunicationEngine:
    """Real HTTP/JSON A2A task dispatcher with correlation IDs, HMAC signing, retries, and persistence."""

    def __init__(
        self,
        db: Optional[SupabaseClient] = None,
        registry: Optional[AgentRegistryService] = None,
        audit: Optional[AuditService] = None,
        settings: Optional[Settings] = None,
    ):
        self.db = db or get_supabase_client()
        self.registry = registry or get_agent_registry_service()
        self.audit = audit or get_audit_service()
        self.settings = settings or get_settings()

    async def discover_peer_endpoints(self, *, access_token: str) -> Dict[str, str]:
        agents = await self.registry.list_agents(access_token=access_token)
        return {
            ag["agent_key"]: ag["endpoint_url"]
            for ag in agents
            if ag.get("is_enabled", True)
        }

    async def dispatch_agent_task(
        self,
        *,
        agent: Dict[str, Any],
        transaction: Dict[str, Any],
        protocol_id: Optional[str],
        correlation_id: str,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
        extra_payload: Optional[Dict[str, Any]] = None,
        message_type: str = "a2a.task.request",
    ) -> Dict[str, Any]:
        agent_key = agent["agent_key"]
        tx_id = transaction.get("id")
        a2a_tx_ref = str(tx_id or transaction.get("transaction_code") or f"ADHOC-{uuid.uuid4().hex[:8].upper()}")
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        task_code = f"TSK-{uuid.uuid4().hex[:10].upper()}"
        msg_code = f"MSG-{uuid.uuid4().hex[:10].upper()}"
        exec_code = f"EXE-{uuid.uuid4().hex[:10].upper()}"
        idempotency_key = f"A2A:{correlation_id}:{agent_key}:{uuid.uuid4().hex[:8]}"

        peer_endpoints = await self.discover_peer_endpoints(access_token=access_token)
        request_payload_inner = {
            "transaction": transaction,
            "peer_endpoints": peer_endpoints,
            **(extra_payload or {}),
        }

        # 1. Create persistent task record
        task_rows = await self.db.insert(
            "agent_tasks",
            {
                "task_code": task_code,
                "transaction_id": tx_id,
                "protocol_id": protocol_id,
                "agent_id": agent["id"],
                "agent_key": agent_key,
                "correlation_id": correlation_id,
                "idempotency_key": idempotency_key,
                "status": "queued",
                "attempt_count": 0,
                "max_attempts": self.settings.a2a_max_retries + 1,
                "timeout_ms": int(self.settings.a2a_timeout_seconds * 1000),
                "input_payload": request_payload_inner,
            },
            access_token=access_token,
        )
        task = task_rows[0]

        # 2. Check if agent is enabled before dispatching
        if not agent.get("is_enabled", True):
            await self.db.update(
                "agent_tasks",
                filters={"id": f"eq.{task['id']}"},
                payload={"status": "failed", "error_message": "Agent is disabled in Agent Registry."},
                access_token=access_token,
            )
            msg_rows = await self.db.insert(
                "agent_messages",
                {
                    "message_code": msg_code,
                    "protocol_id": protocol_id,
                    "transaction_id": tx_id,
                    "task_id": task["id"],
                    "correlation_id": correlation_id,
                    "sender_agent": "aipg-orchestrator",
                    "receiver_agent": agent_key,
                    "message_type": message_type,
                    "request_payload": request_payload_inner,
                    "delivery_status": "failed",
                    "validation_status": "invalid",
                    "validation_errors": ["Target agent is disabled in registry."],
                    "error_detail": "Target agent is disabled in registry.",
                },
                access_token=access_token,
            )
            return {
                "agent_key": agent_key,
                "status": "failed",
                "task": task,
                "message": msg_rows[0],
                "execution": None,
                "response": None,
                "error": "Agent is disabled in registry.",
            }

        # 3. Create execution & initial A2A message record
        exec_rows = await self.db.insert(
            "agent_executions",
            {
                "execution_code": exec_code,
                "task_id": task["id"],
                "transaction_id": tx_id,
                "protocol_id": protocol_id,
                "agent_id": agent["id"],
                "agent_key": agent_key,
                "correlation_id": correlation_id,
                "status": "running",
                "input_payload": request_payload_inner,
                "triggered_by": user_id,
            },
            access_token=access_token,
        )
        execution = exec_rows[0]

        a2a_req = A2ATaskRequest(
            protocol_id=protocol_id or "STANDALONE-WORKSPACE",
            message_id=msg_code,
            transaction_id=a2a_tx_ref,
            task_id=task_code,
            correlation_id=correlation_id,
            sender_agent="aipg-orchestrator",
            receiver_agent=agent_key,
            message_type=message_type,
            timestamp=now_iso,
            idempotency_key=idempotency_key,
            payload=request_payload_inner,
            response_requirements={"expected_format": "application/json"},
        )

        msg_rows = await self.db.insert(
            "agent_messages",
            {
                "message_code": msg_code,
                "protocol_id": protocol_id,
                "transaction_id": tx_id,
                "task_id": task["id"],
                "correlation_id": correlation_id,
                "sender_agent": "aipg-orchestrator",
                "receiver_agent": agent_key,
                "message_type": message_type,
                "request_payload": a2a_req.model_dump(),
                "response_requirements": a2a_req.response_requirements,
                "delivery_status": "sent",
                "validation_status": "pending",
            },
            access_token=access_token,
        )
        message_row = msg_rows[0]

        # 4. Execute real HTTP call with retries and timeout
        signature = sign_a2a_message(self.settings.a2a_shared_secret, now_iso, msg_code, correlation_id)
        headers = {
            "X-AIPG-Agent-Token": signature,
            "X-Supabase-User-Token": access_token,
            "Content-Type": "application/json",
        }

        last_err: Optional[str] = None
        parsed_resp: Optional[A2ATaskResponse] = None
        timed_out = False
        attempts = 0
        start_total = time.perf_counter()

        for attempt in range(1, self.settings.a2a_max_retries + 2):
            attempts = attempt
            await self.db.update(
                "agent_tasks",
                filters={"id": f"eq.{task['id']}"},
                payload={"status": "dispatched" if attempt == 1 else "retrying", "attempt_count": attempt},
                access_token=access_token,
            )
            try:
                async with httpx.AsyncClient(timeout=self.settings.a2a_timeout_seconds) as client:
                    http_resp = await client.post(agent["endpoint_url"], json=a2a_req.model_dump(), headers=headers)
                if http_resp.status_code == 200:
                    parsed_resp = A2ATaskResponse.model_validate(http_resp.json())
                    if parsed_resp.status == "completed":
                        last_err = None
                        break
                    last_err = parsed_resp.error or "Agent returned failed task status"
                else:
                    last_err = f"HTTP {http_resp.status_code}: {http_resp.text[:300]}"
            except httpx.TimeoutException as exc:
                timed_out = True
                last_err = f"A2A request timed out after {self.settings.a2a_timeout_seconds}s: {exc}"
            except Exception as exc:
                last_err = f"A2A transport error: {exc}"

            if attempt <= self.settings.a2a_max_retries:
                await asyncio.sleep(0.25 * attempt)

        elapsed_ms = max(1, int((time.perf_counter() - start_total) * 1000))

        # 5. Handle failure / timeout cleanly
        if parsed_resp is None or parsed_resp.status != "completed":
            final_task_status = "timed_out" if timed_out else "failed"
            await self.db.update(
                "agent_tasks",
                filters={"id": f"eq.{task['id']}"},
                payload={"status": final_task_status, "error_message": last_err},
                access_token=access_token,
            )
            exec_updated = await self.db.update(
                "agent_executions",
                filters={"id": f"eq.{execution['id']}"},
                payload={
                    "status": final_task_status,
                    "duration_ms": elapsed_ms,
                    "error_logs": [{"attempt": attempts, "error": last_err}],
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                },
                access_token=access_token,
            )
            msg_updated = await self.db.update(
                "agent_messages",
                filters={"id": f"eq.{message_row['id']}"},
                payload={
                    "delivery_status": final_task_status,
                    "validation_status": "invalid",
                    "validation_errors": [last_err or "Delivery failed"],
                    "response_time_ms": elapsed_ms,
                    "error_detail": last_err,
                    "responded_at": datetime.now(timezone.utc).isoformat(),
                },
                access_token=access_token,
            )
            await self.db.update(
                "agents",
                filters={"id": f"eq.{agent['id']}"},
                payload={"operational_status": "offline", "last_error": last_err},
                access_token=access_token,
            )
            await self.audit.record(
                action="a2a.task_failed",
                entity_type="agent_task",
                entity_id=task["id"],
                transaction_id=tx_id,
                agent_key=agent_key,
                actor_id=user_id,
                actor_email=user_email,
                actor_role=user_role,
                result="failure",
                details={"error": last_err, "attempts": attempts},
                access_token=access_token,
            )
            return {
                "agent_key": agent_key,
                "status": final_task_status,
                "task": task,
                "message": msg_updated[0],
                "execution": exec_updated[0],
                "response": None,
                "error": last_err,
            }

        # 6. Validate structured response and persist results
        schema_valid, val_errors = validate_agent_output(agent_key, parsed_resp.output)

        # Persist any genuine peer-to-peer A2A exchanges (e.g. risk -> account)
        for peer in parsed_resp.peer_exchanges:
            await self.db.insert(
                "agent_messages",
                {
                    "message_code": peer.message_id,
                    "protocol_id": protocol_id,
                    "transaction_id": tx_id,
                    "task_id": task["id"],
                    "correlation_id": correlation_id,
                    "sender_agent": peer.sender_agent,
                    "receiver_agent": peer.receiver_agent,
                    "message_type": peer.message_type,
                    "request_payload": peer.request_payload,
                    "response_payload": peer.response_payload,
                    "delivery_status": peer.delivery_status,
                    "validation_status": "valid" if peer.delivery_status == "acknowledged" else "invalid",
                    "response_time_ms": peer.response_time_ms,
                    "responded_at": datetime.now(timezone.utc).isoformat(),
                },
                access_token=access_token,
            )

        await self.db.update(
            "agent_tasks",
            filters={"id": f"eq.{task['id']}"},
            payload={"status": "completed", "error_message": None},
            access_token=access_token,
        )
        exec_updated = await self.db.update(
            "agent_executions",
            filters={"id": f"eq.{execution['id']}"},
            payload={
                "status": "completed",
                "analysis_mode": parsed_resp.analysis_mode,
                "duration_ms": parsed_resp.duration_ms,
                "output_payload": parsed_resp.output,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            },
            access_token=access_token,
        )
        msg_updated = await self.db.update(
            "agent_messages",
            filters={"id": f"eq.{message_row['id']}"},
            payload={
                "response_payload": parsed_resp.model_dump(),
                "delivery_status": "acknowledged",
                "validation_status": "valid" if schema_valid else "invalid",
                "validation_errors": val_errors,
                "response_time_ms": elapsed_ms,
                "responded_at": datetime.now(timezone.utc).isoformat(),
            },
            access_token=access_token,
        )

        # Extract common summary fields for agent_responses
        out = parsed_resp.output
        risk_score = out.get("risk_score")
        classification = (
            out.get("risk_classification")
            or out.get("risk_category")
            or out.get("eligibility_status")
            or out.get("compliance_status")
        )
        summary = (
            out.get("explanation")
            or out.get("assessment_explanation")
            or ("; ".join(out.get("validation_findings") or []))
            or out.get("validation_results", {}).get("explanation")
        )

        resp_rows = await self.db.insert(
            "agent_responses",
            {
                "execution_id": execution["id"],
                "message_id": message_row["id"],
                "transaction_id": tx_id,
                "agent_id": agent["id"],
                "agent_key": agent_key,
                "schema_valid": schema_valid,
                "validation_errors": val_errors,
                "risk_score": float(risk_score) if risk_score is not None else None,
                "classification": str(classification) if classification else None,
                "summary": summary,
                "structured_output": out,
            },
            access_token=access_token,
        )

        # If compliance agent produced violations/rules, persist to compliance_findings
        if agent_key == "compliance-agent" and tx_id:
            for rule in out.get("rules_applied", []):
                matching_viol = next(
                    (v for v in out.get("identified_violations", []) if v.get("rule_code") == rule.get("rule_code")),
                    None,
                )
                await self.db.insert(
                    "compliance_findings",
                    {
                        "transaction_id": tx_id,
                        "execution_id": execution["id"],
                        "rule_code": rule.get("rule_code", "CMP"),
                        "rule_name": rule.get("rule_name", "Rule Check"),
                        "severity": matching_viol.get("severity", "info") if matching_viol else "info",
                        "status": rule.get("status", "passed"),
                        "missing_fields": out.get("missing_fields", []),
                        "finding_detail": matching_viol.get("detail") if matching_viol else "Rule passed.",
                        "requires_additional_verification": bool(out.get("review_requirements")),
                    },
                    access_token=access_token,
                )

        # Update agent metrics & status
        await self.db.update(
            "agents",
            filters={"id": f"eq.{agent['id']}"},
            payload={
                "operational_status": "operational",
                "avg_response_time_ms": float(elapsed_ms),
                "last_health_check_at": datetime.now(timezone.utc).isoformat(),
                "last_error": None,
            },
            access_token=access_token,
        )

        await self.audit.record(
            action="a2a.task_completed",
            entity_type="agent_execution",
            entity_id=execution["id"],
            transaction_id=tx_id,
            agent_key=agent_key,
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success" if schema_valid else "warning",
            details={"duration_ms": elapsed_ms, "schema_valid": schema_valid, "classification": classification},
            access_token=access_token,
        )

        return {
            "agent_key": agent_key,
            "status": "completed",
            "task": task,
            "message": msg_updated[0],
            "execution": exec_updated[0],
            "response": resp_rows[0],
            "error": None,
        }


def get_a2a_engine() -> A2ACommunicationEngine:
    return A2ACommunicationEngine()
