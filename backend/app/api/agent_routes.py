import uuid
from fastapi import APIRouter, Depends, HTTPException, status

from app.communication.engine import A2ACommunicationEngine, get_a2a_engine
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles
from app.schemas.agents import (
    AgentConfigUpdateRequest,
    AgentRegisterRequest,
    AgentRunWorkspaceRequest,
)
from app.services.agent_registry_service import AgentRegistryService, get_agent_registry_service

router = APIRouter(prefix="/agents", tags=["Agents & Workspaces"])


@router.get("")
async def list_agents(
    user: AuthenticatedUser = Depends(get_current_user),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
):
    agents = await registry.list_agents(access_token=user.access_token)
    return {"agents": agents}


@router.post("/health-check")
async def probe_all_agents(
    user: AuthenticatedUser = Depends(get_current_user),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
):
    agents = await registry.probe_all_agents(access_token=user.access_token)
    return {"agents": agents}


@router.post("")
async def register_agent(
    body: AgentRegisterRequest,
    user: AuthenticatedUser = Depends(require_roles("admin")),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
):
    agent = await registry.register_agent(
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"agent": agent}


@router.patch("/{agent_key}")
async def update_agent(
    agent_key: str,
    body: AgentConfigUpdateRequest,
    user: AuthenticatedUser = Depends(require_roles("admin")),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
):
    agent = await registry.update_agent(
        agent_key,
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"agent": agent}


@router.post("/{agent_key}/probe")
async def probe_single_agent(
    agent_key: str,
    user: AuthenticatedUser = Depends(get_current_user),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
):
    agent = await registry.probe_agent_health(agent_key, access_token=user.access_token)
    return {"agent": agent}


@router.get("/{agent_key}/executions")
async def get_agent_executions(
    agent_key: str,
    user: AuthenticatedUser = Depends(get_current_user),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
    db: SupabaseClient = Depends(get_supabase_client),
):
    agent = await registry.get_agent(agent_key, access_token=user.access_token)
    executions, _ = await db.select(
        "agent_executions",
        filters={"agent_key": f"eq.{agent_key}"},
        order="started_at.desc",
        limit=50,
        access_token=user.access_token,
    )
    responses, _ = await db.select(
        "agent_responses",
        filters={"agent_key": f"eq.{agent_key}"},
        order="created_at.desc",
        limit=50,
        access_token=user.access_token,
    )
    return {
        "agent": agent,
        "executions": executions,
        "responses": responses,
    }


@router.post("/{agent_key}/execute")
async def execute_agent_workspace(
    agent_key: str,
    body: AgentRunWorkspaceRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    registry: AgentRegistryService = Depends(get_agent_registry_service),
    a2a: A2ACommunicationEngine = Depends(get_a2a_engine),
    db: SupabaseClient = Depends(get_supabase_client),
):
    agent = await registry.get_agent(agent_key, access_token=user.access_token)
    if body.transaction_id:
        tx = await db.select_one(
            "transactions",
            filters={"id": f"eq.{body.transaction_id}"},
            access_token=user.access_token,
        )
        if not tx:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    elif body.custom_input:
        tx = body.custom_input
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide transaction_id or custom_input to execute the agent workspace.",
        )

    correlation_id = f"CORR-WS-{uuid.uuid4().hex[:10].upper()}"
    return await a2a.dispatch_agent_task(
        agent=agent,
        transaction=tx,
        protocol_id=body.protocol_id,
        correlation_id=correlation_id,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
