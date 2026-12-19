from fastapi import APIRouter, Depends

from app.config.settings import Settings, get_settings
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.decision_engine.engine import DecisionEngine, get_decision_engine
from app.middleware.auth import AuthenticatedUser, get_current_user
from app.services.llm_service import LLMService, get_llm_service

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("")
async def get_platform_settings(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
    db: SupabaseClient = Depends(get_supabase_client),
    llm: LLMService = Depends(get_llm_service),
    decisions: DecisionEngine = Depends(get_decision_engine),
):
    db_status = await db.health_check()
    roles, _ = await db.select("roles", order="name.asc", access_token=user.access_token)
    policy = await decisions.get_active_policy(access_token=user.access_token)
    return {
        "environment": settings.app_env,
        "supabase": {
            "url": settings.supabase_url,
            "connected": db_status.get("connected", False),
            "service_role_configured": settings.has_service_role,
        },
        "llm": llm.status_summary(),
        "a2a": {
            "timeout_seconds": settings.a2a_timeout_seconds,
            "max_retries": settings.a2a_max_retries,
            "auth_scheme": "hmac-sha256",
            "endpoints": {
                "fraud-detection-agent": settings.fraud_agent_url,
                "risk-assessment-agent": settings.risk_agent_url,
                "account-verification-agent": settings.account_agent_url,
                "compliance-agent": settings.compliance_agent_url,
            },
        },
        "active_policy": policy,
        "roles": roles,
        "current_user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
        },
    }
