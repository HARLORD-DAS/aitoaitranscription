import asyncio
import uuid
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.audit.service import AuditService, get_audit_service
from app.communication.engine import A2ACommunicationEngine, get_a2a_engine
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.decision_engine.engine import DecisionEngine, get_decision_engine
from app.protocol.generator import ProtocolService, get_protocol_service
from app.protocol.validator import validate_protocol_payload
from app.schemas.protocols import ProtocolGenerateRequest
from app.services.agent_registry_service import AgentRegistryService, get_agent_registry_service


class TransactionOrchestrator:
    """Executes the complete AIPG workflow from transaction -> protocol -> A2A agents -> decision."""

    def __init__(
        self,
        db: Optional[SupabaseClient] = None,
        protocols: Optional[ProtocolService] = None,
        registry: Optional[AgentRegistryService] = None,
        a2a: Optional[A2ACommunicationEngine] = None,
        decisions: Optional[DecisionEngine] = None,
        audit: Optional[AuditService] = None,
    ):
        self.db = db or get_supabase_client()
        self.protocols = protocols or get_protocol_service()
        self.registry = registry or get_agent_registry_service()
        self.a2a = a2a or get_a2a_engine()
        self.decisions = decisions or get_decision_engine()
        self.audit = audit or get_audit_service()

    async def process_transaction(
        self,
        transaction_id: str,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        tx = await self.db.select_one("transactions", filters={"id": f"eq.{transaction_id}"}, access_token=access_token)
        if not tx:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

        await self.db.update(
            "transactions",
            filters={"id": f"eq.{transaction_id}"},
            payload={"status": "processing"},
            access_token=access_token,
        )

        # Step 1: Generate or reuse valid protocol
        protocol: Optional[Dict[str, Any]] = None
        if tx.get("protocol_id"):
            protocol = await self.db.select_one(
                "protocols", filters={"id": f"eq.{tx['protocol_id']}"}, access_token=access_token
            )
        if not protocol:
            protocol = await self.protocols.generate_protocol(
                ProtocolGenerateRequest(transaction_id=transaction_id),
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                access_token=access_token,
            )

        is_valid, val_errors = validate_protocol_payload(protocol["payload_json"])
        if not is_valid:
            await self.db.update(
                "transactions",
                filters={"id": f"eq.{transaction_id}"},
                payload={"status": "failed"},
                access_token=access_token,
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"message": "Protocol validation failed", "errors": val_errors},
            )

        await self.db.update(
            "protocols",
            filters={"id": f"eq.{protocol['id']}"},
            payload={"execution_status": "executing"},
            access_token=access_token,
        )

        correlation_id = protocol["payload_json"].get("correlation_id") or f"CORR-{uuid.uuid4().hex[:12].upper()}"
        target_agent_keys: List[str] = (
            protocol["payload_json"].get("response_requirements", {}).get("target_agents")
            or [
                "fraud-detection-agent",
                "risk-assessment-agent",
                "account-verification-agent",
                "compliance-agent",
            ]
        )

        # Step 2: Discover agents from registry
        all_agents = await self.registry.list_agents(access_token=access_token)
        agent_map = {a["agent_key"]: a for a in all_agents}

        # Dispatch non-risk agents concurrently first, then risk-assessment-agent (or allow risk to query peer account agent)
        first_wave_keys = [k for k in target_agent_keys if k != "risk-assessment-agent" and k in agent_map]
        first_wave_results = await asyncio.gather(
            *[
                self.a2a.dispatch_agent_task(
                    agent=agent_map[k],
                    transaction=tx,
                    protocol_id=protocol["id"],
                    correlation_id=correlation_id,
                    user_id=user_id,
                    user_email=user_email,
                    user_role=user_role,
                    access_token=access_token,
                )
                for k in first_wave_keys
            ]
        )

        results = list(first_wave_results)

        if "risk-assessment-agent" in target_agent_keys and "risk-assessment-agent" in agent_map:
            # Note: intentionally do not inject account_verification directly if we want Risk Agent
            # to demonstrate genuine peer A2A communication when peer_endpoints are available.
            risk_res = await self.a2a.dispatch_agent_task(
                agent=agent_map["risk-assessment-agent"],
                transaction=tx,
                protocol_id=protocol["id"],
                correlation_id=correlation_id,
                user_id=user_id,
                user_email=user_email,
                user_role=user_role,
                access_token=access_token,
            )
            results.append(risk_res)

        all_ok = all(r["status"] == "completed" for r in results)
        await self.db.update(
            "protocols",
            filters={"id": f"eq.{protocol['id']}"},
            payload={"execution_status": "completed" if all_ok else "failed"},
            access_token=access_token,
        )

        # Step 3: Consolidate via Decision Engine
        decision = await self.decisions.evaluate_transaction(
            transaction=tx,
            protocol_id=protocol["id"],
            correlation_id=correlation_id,
            user_id=user_id,
            user_email=user_email,
            user_role=user_role,
            access_token=access_token,
        )

        updated_tx = await self.db.select_one("transactions", filters={"id": f"eq.{transaction_id}"}, access_token=access_token)
        return {
            "transaction": updated_tx,
            "protocol": protocol,
            "a2a_summary": {
                "correlation_id": correlation_id,
                "dispatched_count": len(results),
                "completed_count": sum(1 for r in results if r["status"] == "completed"),
                "failed_count": sum(1 for r in results if r["status"] != "completed"),
                "agents": [{"agent_key": r["agent_key"], "status": r["status"], "error": r["error"]} for r in results],
            },
            "decision": decision,
        }


def get_orchestrator() -> TransactionOrchestrator:
    return TransactionOrchestrator()
