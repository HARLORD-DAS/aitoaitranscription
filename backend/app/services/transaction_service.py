from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.audit.service import AuditService, get_audit_service
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.schemas.transactions import TransactionCreate, TransactionUpdate
from app.services.account_service import AccountService, get_account_service


class TransactionService:
    """Transaction management, duplicate prevention, validation, and history service."""

    def __init__(
        self,
        db: Optional[SupabaseClient] = None,
        accounts: Optional[AccountService] = None,
        audit: Optional[AuditService] = None,
    ):
        self.db = db or get_supabase_client()
        self.accounts = accounts or get_account_service()
        self.audit = audit or get_audit_service()

    async def list_transactions(
        self,
        *,
        access_token: str,
        search: Optional[str] = None,
        tx_type: Optional[str] = None,
        tx_status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        filters: Dict[str, str] = {}
        if tx_type:
            filters["transaction_type"] = f"eq.{tx_type}"
        if tx_status:
            filters["status"] = f"eq.{tx_status}"
        if date_from:
            filters["transaction_timestamp"] = f"gte.{date_from}"
        if date_to:
            # PostgREST supports multiple filters only via distinct keys or `and`; combine if both provided
            if date_from:
                filters.pop("transaction_timestamp", None)
                filters["and"] = f"(transaction_timestamp.gte.{date_from},transaction_timestamp.lte.{date_to})"
            else:
                filters["transaction_timestamp"] = f"lte.{date_to}"

        rows, _ = await self.db.select(
            "transactions",
            filters=filters or None,
            order="created_at.desc",
            limit=limit,
            access_token=access_token,
        )
        if search:
            needle = search.lower().strip()
            rows = [
                r
                for r in rows
                if needle in (r.get("transaction_code") or "").lower()
                or needle in (r.get("sender_account_ref") or "").lower()
                or needle in (r.get("receiver_account_ref") or "").lower()
                or needle in (r.get("description") or "").lower()
            ]
        return rows

    async def get_transaction(self, transaction_id: str, *, access_token: str) -> Dict[str, Any]:
        tx = await self.db.select_one(
            "transactions",
            filters={"id": f"eq.{transaction_id}"},
            access_token=access_token,
        )
        if not tx:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
        return tx

    async def get_transaction_full_details(self, transaction_id: str, *, access_token: str) -> Dict[str, Any]:
        tx = await self.get_transaction(transaction_id, access_token=access_token)
        protocols, _ = await self.db.select(
            "protocols", filters={"transaction_id": f"eq.{transaction_id}"}, order="created_at.desc", access_token=access_token
        )
        tasks, _ = await self.db.select(
            "agent_tasks", filters={"transaction_id": f"eq.{transaction_id}"}, order="created_at.asc", access_token=access_token
        )
        executions, _ = await self.db.select(
            "agent_executions", filters={"transaction_id": f"eq.{transaction_id}"}, order="started_at.asc", access_token=access_token
        )
        messages, _ = await self.db.select(
            "agent_messages", filters={"transaction_id": f"eq.{transaction_id}"}, order="sent_at.asc", access_token=access_token
        )
        responses, _ = await self.db.select(
            "agent_responses", filters={"transaction_id": f"eq.{transaction_id}"}, order="created_at.asc", access_token=access_token
        )
        decisions, _ = await self.db.select(
            "transaction_decisions", filters={"transaction_id": f"eq.{transaction_id}"}, order="decided_at.desc", access_token=access_token
        )
        findings, _ = await self.db.select(
            "compliance_findings", filters={"transaction_id": f"eq.{transaction_id}"}, order="created_at.asc", access_token=access_token
        )
        return {
            "transaction": tx,
            "protocols": protocols,
            "agent_tasks": tasks,
            "agent_executions": executions,
            "agent_messages": messages,
            "agent_responses": responses,
            "decisions": decisions,
            "compliance_findings": findings,
        }

    async def create_transaction(
        self,
        data: TransactionCreate,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        # Duplicate prevention via idempotency_key
        if data.idempotency_key:
            existing = await self.db.select_one(
                "transactions",
                filters={"idempotency_key": f"eq.{data.idempotency_key}"},
                access_token=access_token,
            )
            if existing:
                return existing

        # Deterministic pre-check against simulated ledger
        verification = await self.accounts.verify_deterministic_eligibility(
            sender_ref=data.sender_account_ref.strip(),
            receiver_ref=data.receiver_account_ref.strip(),
            amount=data.amount,
            currency=data.currency.upper(),
            transaction_type=data.transaction_type,
            access_token=access_token,
        )

        now = datetime.now(timezone.utc)
        tx_code = f"TXN-{now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        initial_status = "validated" if verification["eligibility_status"] == "eligible" else "pending"

        payload = {
            "transaction_code": tx_code,
            "idempotency_key": data.idempotency_key or f"IDEMP-{uuid.uuid4().hex[:16]}",
            "sender_account_ref": data.sender_account_ref.strip(),
            "receiver_account_ref": data.receiver_account_ref.strip(),
            "amount": round(float(data.amount), 2),
            "currency": data.currency.upper(),
            "transaction_type": data.transaction_type,
            "transaction_timestamp": (data.transaction_timestamp or now).isoformat(),
            "description": (data.description or "").strip(),
            "status": initial_status,
            "metadata": {
                **data.metadata,
                "precheck": verification,
            },
            "created_by": user_id,
        }
        rows = await self.db.insert("transactions", payload, access_token=access_token)
        tx = rows[0]

        await self.audit.record(
            action="transaction.created",
            entity_type="transaction",
            entity_id=tx["id"],
            transaction_id=tx["id"],
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success",
            details={
                "transaction_code": tx_code,
                "amount": payload["amount"],
                "currency": payload["currency"],
                "type": payload["transaction_type"],
                "precheck_eligibility": verification["eligibility_status"],
            },
            access_token=access_token,
        )
        await self.audit.record_system_event(
            event_type="transaction_created",
            severity="info",
            source="transaction_service",
            message=f"Transaction {tx_code} ({payload['transaction_type']} {payload['amount']} {payload['currency']}) created.",
            metadata={"transaction_id": tx["id"], "transaction_code": tx_code},
            access_token=access_token,
        )
        return tx

    async def update_transaction(
        self,
        transaction_id: str,
        data: TransactionUpdate,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        tx = await self.get_transaction(transaction_id, access_token=access_token)
        if tx["status"] not in ("draft", "pending", "validated"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Transaction in status '{tx['status']}' cannot be modified.",
            )

        updates = {k: v for k, v in data.model_dump().items() if v is not None}
        if not updates:
            return tx
        if "currency" in updates:
            updates["currency"] = updates["currency"].upper()

        sender_ref = updates.get("sender_account_ref", tx["sender_account_ref"])
        receiver_ref = updates.get("receiver_account_ref", tx["receiver_account_ref"])
        amount = float(updates.get("amount", tx["amount"]))
        currency = updates.get("currency", tx["currency"])
        tx_type = updates.get("transaction_type", tx["transaction_type"])

        verification = await self.accounts.verify_deterministic_eligibility(
            sender_ref=sender_ref,
            receiver_ref=receiver_ref,
            amount=amount,
            currency=currency,
            transaction_type=tx_type,
            access_token=access_token,
        )
        updates["status"] = "validated" if verification["eligibility_status"] == "eligible" else "pending"
        updates["metadata"] = {**(tx.get("metadata") or {}), "precheck": verification}

        rows = await self.db.update(
            "transactions",
            filters={"id": f"eq.{transaction_id}"},
            payload=updates,
            access_token=access_token,
        )
        updated = rows[0]
        await self.audit.record(
            action="transaction.updated",
            entity_type="transaction",
            entity_id=transaction_id,
            transaction_id=transaction_id,
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            result="success",
            details={"updated_fields": list(updates.keys())},
            access_token=access_token,
        )
        return updated


def get_transaction_service() -> TransactionService:
    return TransactionService()
