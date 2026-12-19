import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.communication.engine import A2ACommunicationEngine, get_a2a_engine
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles
from app.services.agent_registry_service import AgentRegistryService, get_agent_registry_service

router = APIRouter(prefix="/communication", tags=["A2A Communication Monitor"])


@router.get("/messages")
async def list_messages(
    transaction_id: Optional[str] = Query(default=None),
    agent: Optional[str] = Query(default=None),
    protocol_id: Optional[str] = Query(default=None),
    delivery_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    db: SupabaseClient = Depends(get_supabase_client),
):
    filters = {}
    if transaction_id:
        filters["transaction_id"] = f"eq.{transaction_id}"
    if protocol_id:
        filters["protocol_id"] = f"eq.{protocol_id}"
    if delivery_status:
        filters["delivery_status"] = f"eq.{delivery_status}"

    messages, _ = await db.select(
        "agent_messages",
        filters=filters or None,
        order="sent_at.desc",
        limit=200,
        access_token=user.access_token,
    )
    if agent:
        messages = [
            m for m in messages
            if m.get("sender_agent") == agent or m.get("receiver_agent") == agent
        ]
    if search:
        q = search.lower().strip()
        messages = [
            m for m in messages
            if q in (m.get("message_code") or "").lower()
            or q in (m.get("correlation_id") or "").lower()
            or q in (m.get("sender_agent") or "").lower()
            or q in (m.get("receiver_agent") or "").lower()
            or q in (m.get("message_type") or "").lower()
        ]
    return {"messages": messages}


@router.post("/tasks/{task_id}/retry")
async def retry_failed_task(
    task_id: str,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    db: SupabaseClient = Depends(get_supabase_client),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
    a2a: A2ACommunicationEngine = Depends(get_a2a_engine),
):
    task = await db.select_one("agent_tasks", filters={"id": f"eq.{task_id}"}, access_token=user.access_token)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent task not found")
    if task["status"] not in ("failed", "timed_out"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only failed or timed_out tasks can be retried (current status: {task['status']}).",
        )

    agent = await registry.get_agent(task["agent_key"], access_token=user.access_token)
    tx = (task.get("input_payload") or {}).get("transaction")
    if not tx and task.get("transaction_id"):
        tx = await db.select_one("transactions", filters={"id": f"eq.{task['transaction_id']}"}, access_token=user.access_token)
    if not tx:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Associated transaction payload missing")

    return await a2a.dispatch_agent_task(
        agent=agent,
        transaction=tx,
        protocol_id=task.get("protocol_id"),
        correlation_id=task.get("correlation_id") or f"CORR-RETRY-{uuid.uuid4().hex[:8].upper()}",
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
        message_type="a2a.task.retry",
    )
