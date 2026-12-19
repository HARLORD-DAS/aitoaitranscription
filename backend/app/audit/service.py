import uuid
from typing import Any, Dict, Optional

from app.database.supabase_client import SupabaseClient, get_supabase_client


class AuditService:
    """Append-only audit trail and system event recorder."""

    def __init__(self, db: Optional[SupabaseClient] = None):
        self.db = db or get_supabase_client()

    async def record(
        self,
        *,
        action: str,
        entity_type: str,
        result: str = "success",
        entity_id: Optional[str] = None,
        transaction_id: Optional[str] = None,
        agent_key: Optional[str] = None,
        actor_id: Optional[str] = None,
        actor_email: Optional[str] = None,
        actor_role: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        access_token: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        payload = {
            "audit_code": f"AUD-{uuid.uuid4().hex[:12].upper()}",
            "actor_id": actor_id,
            "actor_email": actor_email or "system@aipg.internal",
            "actor_role": actor_role or "system",
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "transaction_id": transaction_id,
            "agent_key": agent_key,
            "result": result,
            "details": details or {},
            "ip_address": ip_address,
        }
        try:
            rows = await self.db.insert("audit_logs", payload, access_token=access_token)
            return rows[0] if rows else None
        except Exception:
            # Never silently swallow critical business actions, but audit failures should not crash read paths
            return None

    async def record_system_event(
        self,
        *,
        event_type: str,
        severity: str,
        source: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        access_token: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        payload = {
            "event_type": event_type,
            "severity": severity,
            "source": source,
            "message": message,
            "metadata": metadata or {},
        }
        try:
            rows = await self.db.insert("system_events", payload, access_token=access_token)
            return rows[0] if rows else None
        except Exception:
            return None


def get_audit_service() -> AuditService:
    return AuditService()
