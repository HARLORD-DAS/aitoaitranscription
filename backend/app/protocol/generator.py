from datetime import datetime, timezone
import re
import uuid
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.audit.service import AuditService, get_audit_service
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.protocol.templates import PROTOCOL_TEMPLATES
from app.protocol.validator import validate_protocol_payload
from app.schemas.protocols import ProtocolGenerateRequest, ProtocolUpdateRequest
from app.services.llm_service import LLMService, get_llm_service


class ProtocolService:
    """Protocol Studio generation, NL parsing, validation, and versioning service."""

    def __init__(
        self,
        db: Optional[SupabaseClient] = None,
        llm: Optional[LLMService] = None,
        audit: Optional[AuditService] = None,
    ):
        self.db = db or get_supabase_client()
        self.llm = llm or get_llm_service()
        self.audit = audit or get_audit_service()

    async def list_protocols(self, *, access_token: str) -> List[Dict[str, Any]]:
        rows, _ = await self.db.select("protocols", order="created_at.desc", limit=100, access_token=access_token)
        return rows

    async def get_protocol(self, protocol_id: str, *, access_token: str) -> Dict[str, Any]:
        proto = await self.db.select_one("protocols", filters={"id": f"eq.{protocol_id}"}, access_token=access_token)
        if not proto:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Protocol not found")
        versions, _ = await self.db.select(
            "protocol_versions",
            filters={"protocol_id": f"eq.{protocol_id}"},
            order="version_number.desc",
            access_token=access_token,
        )
        return {**proto, "versions": versions}

    def _parse_nl_deterministically(self, prompt: str) -> Dict[str, Any]:
        """Extract transaction parameters from natural language when LLM is not configured."""
        amount_match = re.search(r"(?:INR|USD|EUR|GBP|Rs\.?|₹|\$)?\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", prompt, re.IGNORECASE)
        amount = float(amount_match.group(1).replace(",", "")) if amount_match else 25000.0

        currency = "INR"
        for curr in ("USD", "EUR", "GBP", "INR"):
            if re.search(rf"\b{curr}\b", prompt, re.IGNORECASE):
                currency = curr
                break

        tx_type = "Bank Transfer"
        for candidate in ("RTGS", "NEFT", "IMPS", "UPI", "Deposits", "Withdrawals", "Bank Transfer"):
            if candidate.lower() in prompt.lower():
                tx_type = candidate
                break

        accounts = re.findall(r"\bACC-[A-Z0-9-]+\b", prompt.upper())
        sender_ref = accounts[0] if len(accounts) >= 1 else "ACC-CORP-1001"
        receiver_ref = accounts[1] if len(accounts) >= 2 else "ACC-CORP-1002"

        return {
            "sender_account_ref": sender_ref,
            "receiver_account_ref": receiver_ref,
            "amount": amount,
            "currency": currency,
            "transaction_type": tx_type,
            "description": prompt[:240],
        }

    def _build_envelope(
        self,
        *,
        protocol_code: str,
        tx_data: Dict[str, Any],
        target_agents: List[str],
        template_name: Optional[str],
        generation_mode: str,
    ) -> Dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        message_id = f"MSG-{uuid.uuid4().hex[:12].upper()}"
        task_id = f"TASK-{uuid.uuid4().hex[:12].upper()}"
        correlation_id = f"CORR-{uuid.uuid4().hex[:12].upper()}"
        tx_id = str(tx_data.get("id") or tx_data.get("transaction_code") or f"TXN-DRAFT-{uuid.uuid4().hex[:6].upper()}")

        template = next((t for t in PROTOCOL_TEMPLATES if t["template_name"] == template_name), PROTOCOL_TEMPLATES[0])

        return {
            "protocol_id": protocol_code,
            "message_id": message_id,
            "transaction_id": tx_id,
            "task_id": task_id,
            "sender_agent": "aipg-orchestrator",
            "receiver_agent": "a2a-multi-agent-router",
            "message_type": "a2a.protocol.transaction_assessment",
            "timestamp": now_iso,
            "correlation_id": correlation_id,
            "execution_status": "ready",
            "payload": {
                "schema_standard": "AIPG-A2A-ISO20022-Inspired-v1",
                "compliance_note": "ISO 20022-inspired structure for A2A banking assessment; not certified ISO 20022 compliance.",
                "generation_mode": generation_mode,
                "template_name": template["template_name"],
                "transaction": {
                    "id": tx_data.get("id"),
                    "transaction_code": tx_data.get("transaction_code") or tx_id,
                    "sender_account_ref": tx_data["sender_account_ref"],
                    "receiver_account_ref": tx_data["receiver_account_ref"],
                    "amount": float(tx_data["amount"]),
                    "currency": str(tx_data["currency"]).upper(),
                    "transaction_type": tx_data["transaction_type"],
                    "transaction_timestamp": tx_data.get("transaction_timestamp") or now_iso,
                    "description": tx_data.get("description") or "",
                },
                "iso20022_inspired": {
                    "MessageFamily": template["iso_message_family"],
                    "GrpHdr": {
                        "MsgId": message_id,
                        "CreDtTm": now_iso,
                        "NbOfTxs": "1",
                        "CtrlSum": float(tx_data["amount"]),
                    },
                    "CdtTrfTxInf": {
                        "PmtId": {"InstrId": protocol_code, "EndToEndId": correlation_id},
                        "PmtTpInf": {"LclInstrm": tx_data["transaction_type"]},
                        "IntrBkSttlmAmt": {"Ccy": str(tx_data["currency"]).upper(), "Value": float(tx_data["amount"])},
                        "DbtrAcct": {"Id": tx_data["sender_account_ref"]},
                        "CdtrAcct": {"Id": tx_data["receiver_account_ref"]},
                        "RmtInf": {"Ustrd": tx_data.get("description") or "AIPG Simulated Transfer"},
                    },
                },
            },
            "response_requirements": {
                "expected_format": "application/json",
                "target_agents": target_agents,
                "require_structured_evidence": True,
                "timeout_ms": template["response_sla_ms"],
                "require_deterministic_balance_check": True,
            },
        }

    async def generate_protocol(
        self,
        req: ProtocolGenerateRequest,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        tx_row: Optional[Dict[str, Any]] = None
        generation_mode = "structured_transaction"

        if req.transaction_id:
            tx_row = await self.db.select_one(
                "transactions",
                filters={"id": f"eq.{req.transaction_id}"},
                access_token=access_token,
            )
            if not tx_row:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced transaction not found")
            tx_data = tx_row
        elif req.natural_language_prompt:
            llm_parsed = await self.llm.generate_structured_json(
                system_instruction=(
                    "Extract banking transaction intent into JSON with keys: "
                    "sender_account_ref, receiver_account_ref, amount (number), currency (3-letter code), "
                    "transaction_type (one of: Bank Transfer, UPI, NEFT, RTGS, IMPS, Deposits, Withdrawals), description."
                ),
                prompt=req.natural_language_prompt,
            )
            if llm_parsed and isinstance(llm_parsed, dict) and llm_parsed.get("amount"):
                tx_data = {
                    "sender_account_ref": llm_parsed.get("sender_account_ref", "ACC-CORP-1001"),
                    "receiver_account_ref": llm_parsed.get("receiver_account_ref", "ACC-CORP-1002"),
                    "amount": float(llm_parsed.get("amount", 25000)),
                    "currency": str(llm_parsed.get("currency", "INR")).upper(),
                    "transaction_type": llm_parsed.get("transaction_type", "Bank Transfer"),
                    "description": llm_parsed.get("description", req.natural_language_prompt[:240]),
                }
                generation_mode = "gemini_nl_assisted"
            else:
                tx_data = self._parse_nl_deterministically(req.natural_language_prompt)
                generation_mode = "deterministic_nl_parser"
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Either transaction_id or natural_language_prompt must be provided.",
            )

        protocol_code = f"PRT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        envelope = self._build_envelope(
            protocol_code=protocol_code,
            tx_data=tx_data,
            target_agents=req.target_agents,
            template_name=req.template_name,
            generation_mode=generation_mode,
        )
        is_valid, errors = validate_protocol_payload(envelope)

        proto_record = {
            "protocol_code": protocol_code,
            "name": req.name or f"Protocol for {tx_data.get('transaction_code') or tx_data['transaction_type']}",
            "transaction_id": tx_row["id"] if tx_row else None,
            "description": tx_data.get("description") or "AIPG A2A banking protocol message",
            "natural_language_prompt": req.natural_language_prompt,
            "current_version": 1,
            "schema_standard": "AIPG-A2A-ISO20022-Inspired-v1",
            "template_name": req.template_name or PROTOCOL_TEMPLATES[0]["template_name"],
            "validation_status": "valid" if is_valid else "invalid",
            "validation_errors": errors,
            "execution_status": "ready" if is_valid else "draft",
            "payload_json": envelope,
            "created_by": user_id,
        }
        inserted = await self.db.insert("protocols", proto_record, access_token=access_token)
        protocol = inserted[0]

        await self.db.insert(
            "protocol_versions",
            {
                "protocol_id": protocol["id"],
                "version_number": 1,
                "payload_json": envelope,
                "validation_status": protocol["validation_status"],
                "validation_errors": errors,
                "change_note": f"Initial generation ({generation_mode})",
                "created_by": user_id,
            },
            access_token=access_token,
        )

        if tx_row:
            await self.db.update(
                "transactions",
                filters={"id": f"eq.{tx_row['id']}"},
                payload={"protocol_id": protocol["id"]},
                access_token=access_token,
            )

        await self.audit.record(
            action="protocol.generated",
            entity_type="protocol",
            entity_id=protocol["id"],
            transaction_id=tx_row["id"] if tx_row else None,
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success" if is_valid else "warning",
            details={"protocol_code": protocol_code, "generation_mode": generation_mode, "valid": is_valid},
            access_token=access_token,
        )
        return protocol

    async def update_protocol(
        self,
        protocol_id: str,
        req: ProtocolUpdateRequest,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        existing = await self.get_protocol(protocol_id, access_token=access_token)
        next_version = int(existing["current_version"]) + 1
        is_valid, errors = validate_protocol_payload(req.payload_json)

        updates: Dict[str, Any] = {
            "current_version": next_version,
            "payload_json": req.payload_json,
            "validation_status": "valid" if is_valid else "invalid",
            "validation_errors": errors,
            "execution_status": "ready" if is_valid else "draft",
        }
        if req.name is not None:
            updates["name"] = req.name
        if req.description is not None:
            updates["description"] = req.description

        rows = await self.db.update("protocols", filters={"id": f"eq.{protocol_id}"}, payload=updates, access_token=access_token)
        updated = rows[0]

        await self.db.insert(
            "protocol_versions",
            {
                "protocol_id": protocol_id,
                "version_number": next_version,
                "payload_json": req.payload_json,
                "validation_status": updated["validation_status"],
                "validation_errors": errors,
                "change_note": req.change_note or f"Version {next_version}",
                "created_by": user_id,
            },
            access_token=access_token,
        )

        await self.audit.record(
            action="protocol.updated",
            entity_type="protocol",
            entity_id=protocol_id,
            transaction_id=existing.get("transaction_id"),
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success" if is_valid else "warning",
            details={"version": next_version, "valid": is_valid},
            access_token=access_token,
        )
        return await self.get_protocol(protocol_id, access_token=access_token)


def get_protocol_service() -> ProtocolService:
    return ProtocolService()
