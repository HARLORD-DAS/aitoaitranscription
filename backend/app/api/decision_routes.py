import uuid
from fastapi import APIRouter, Depends, HTTPException, status

from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.decision_engine.engine import DecisionEngine, get_decision_engine
from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles
from app.schemas.agents import DecisionOverrideRequest, DecisionPolicyUpdateRequest

router = APIRouter(prefix="/decisions", tags=["Decision Engine"])


@router.get("")
async def list_decisions(
    user: AuthenticatedUser = Depends(get_current_user),
    db: SupabaseClient = Depends(get_supabase_client),
):
    decisions, _ = await db.select(
        "transaction_decisions", order="decided_at.desc", limit=100, access_token=user.access_token
    )
    return {"decisions": decisions}


@router.get("/policy")
async def get_policy(
    user: AuthenticatedUser = Depends(get_current_user),
    engine: DecisionEngine = Depends(get_decision_engine),
):
    policy = await engine.get_active_policy(access_token=user.access_token)
    return {"policy": policy}


@router.patch("/policy")
async def update_policy(
    body: DecisionPolicyUpdateRequest,
    user: AuthenticatedUser = Depends(require_roles("admin")),
    engine: DecisionEngine = Depends(get_decision_engine),
):
    policy = await engine.update_policy(
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"policy": policy}


@router.post("/evaluate/{transaction_id}")
async def evaluate_transaction_decision(
    transaction_id: str,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    db: SupabaseClient = Depends(get_supabase_client),
    engine: DecisionEngine = Depends(get_decision_engine),
):
    tx = await db.select_one("transactions", filters={"id": f"eq.{transaction_id}"}, access_token=user.access_token)
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    decision = await engine.evaluate_transaction(
        transaction=tx,
        protocol_id=tx.get("protocol_id"),
        correlation_id=f"CORR-EVAL-{uuid.uuid4().hex[:8].upper()}",
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"decision": decision}


@router.post("/{decision_id}/override")
async def manual_override(
    decision_id: str,
    body: DecisionOverrideRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    engine: DecisionEngine = Depends(get_decision_engine),
):
    decision = await engine.manual_override(
        decision_id,
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"decision": decision}
