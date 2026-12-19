from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.middleware.auth import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/audit-logs", tags=["Audit Logs"])


@router.get("")
async def list_audit_logs(
    action: Optional[str] = Query(default=None),
    agent_key: Optional[str] = Query(default=None),
    result: Optional[str] = Query(default=None),
    transaction_id: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    db: SupabaseClient = Depends(get_supabase_client),
):
    filters = {}
    if action:
        filters["action"] = f"eq.{action}"
    if agent_key:
        filters["agent_key"] = f"eq.{agent_key}"
    if result:
        filters["result"] = f"eq.{result}"
    if transaction_id:
        filters["transaction_id"] = f"eq.{transaction_id}"

    logs, _ = await db.select(
        "audit_logs",
        filters=filters or None,
        order="created_at.desc",
        limit=200,
        access_token=user.access_token,
    )
    if search:
        q = search.lower().strip()
        logs = [
            row for row in logs
            if q in (row.get("audit_code") or "").lower()
            or q in (row.get("action") or "").lower()
            or q in (row.get("actor_email") or "").lower()
            or q in (row.get("entity_type") or "").lower()
        ]
    return {"audit_logs": logs}
