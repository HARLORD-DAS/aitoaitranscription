from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Optional
import httpx
from fastapi import HTTPException, status

from app.audit.service import AuditService, get_audit_service
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.schemas.agents import AgentConfigUpdateRequest, AgentRegisterRequest


class AgentRegistryService:
    """Manages registered AI agents, real HTTP health probes, and A2A Agent Card discovery."""

    def __init__(self, db: Optional[SupabaseClient] = None, audit: Optional[AuditService] = None):
        self.db = db or get_supabase_client()
        self.audit = audit or get_audit_service()

    async def list_agents(self, *, access_token: str) -> List[Dict[str, Any]]:
        rows, _ = await self.db.select("agents", order="agent_key.asc", access_token=access_token)
        return rows

    async def get_agent(self, agent_key: str, *, access_token: str) -> Dict[str, Any]:
        agent = await self.db.select_one("agents", filters={"agent_key": f"eq.{agent_key}"}, access_token=access_token)
        if not agent:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Agent '{agent_key}' not found")
        return agent

    async def register_agent(
        self,
        req: AgentRegisterRequest,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        payload = req.model_dump()
        payload["operational_status"] = "unknown"
        rows = await self.db.insert("agents", payload, access_token=access_token)
        agent = rows[0]
        await self.audit.record(
            action="agent.registered",
            entity_type="agent",
            entity_id=agent["id"],
            agent_key=agent["agent_key"],
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            details={"endpoint_url": agent["endpoint_url"]},
            access_token=access_token,
        )
        return await self.probe_agent_health(agent["agent_key"], access_token=access_token)

    async def update_agent(
        self,
        agent_key: str,
        req: AgentConfigUpdateRequest,
        *,
        user_id: str,
        user_email: str,
        user_role: str,
        access_token: str,
    ) -> Dict[str, Any]:
        await self.get_agent(agent_key, access_token=access_token)
        updates = {k: v for k, v in req.model_dump().items() if v is not None}
        if "is_enabled" in updates and not updates["is_enabled"]:
            updates["operational_status"] = "disabled"
        rows = await self.db.update("agents", filters={"agent_key": f"eq.{agent_key}"}, payload=updates, access_token=access_token)
        updated = rows[0]
        await self.audit.record(
            action="agent.updated",
            entity_type="agent",
            entity_id=updated["id"],
            agent_key=agent_key,
            actor_id=user_id,
            actor_email=user_email,
            actor_role=user_role,
            details={"updated_fields": list(updates.keys())},
            access_token=access_token,
        )
        return updated

    async def probe_agent_health(self, agent_key: str, *, access_token: str) -> Dict[str, Any]:
        """Actively probe an agent's /health and /.well-known/agent.json endpoints."""
        agent = await self.get_agent(agent_key, access_token=access_token)
        if not agent.get("is_enabled", True):
            rows = await self.db.update(
                "agents",
                filters={"agent_key": f"eq.{agent_key}"},
                payload={
                    "operational_status": "disabled",
                    "last_health_check_at": datetime.now(timezone.utc).isoformat(),
                    "last_error": None,
                },
                access_token=access_token,
            )
            return rows[0]

        card_url = agent["agent_card_url"]
        base_url = card_url.split("/.well-known")[0].rstrip("/")
        health_url = f"{base_url}/health"

        start = time.perf_counter()
        new_status = "offline"
        last_error: Optional[str] = None
        discovered_caps = agent.get("capabilities") or []
        discovered_version = agent.get("version")

        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                h_resp = await client.get(health_url)
                if h_resp.status_code == 200:
                    c_resp = await client.get(card_url)
                    if c_resp.status_code == 200:
                        card = c_resp.json()
                        discovered_caps = card.get("capabilities") or discovered_caps
                        discovered_version = card.get("version") or discovered_version
                        new_status = "operational"
                    else:
                        new_status = "degraded"
                        last_error = f"Agent card returned HTTP {c_resp.status_code}"
                else:
                    new_status = "degraded"
                    last_error = f"Health check returned HTTP {h_resp.status_code}"
        except Exception as exc:
            new_status = "offline"
            last_error = f"Health probe failed: {exc}"

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        rows = await self.db.update(
            "agents",
            filters={"agent_key": f"eq.{agent_key}"},
            payload={
                "operational_status": new_status,
                "capabilities": discovered_caps,
                "version": discovered_version,
                "avg_response_time_ms": elapsed_ms if new_status == "operational" else agent.get("avg_response_time_ms", 0),
                "last_health_check_at": datetime.now(timezone.utc).isoformat(),
                "last_error": last_error,
            },
            access_token=access_token,
        )
        return rows[0]

    async def probe_all_agents(self, *, access_token: str) -> List[Dict[str, Any]]:
        agents = await self.list_agents(access_token=access_token)
        results: List[Dict[str, Any]] = []
        for ag in agents:
            results.append(await self.probe_agent_health(ag["agent_key"], access_token=access_token))
        return results


def get_agent_registry_service() -> AgentRegistryService:
    return AgentRegistryService()
