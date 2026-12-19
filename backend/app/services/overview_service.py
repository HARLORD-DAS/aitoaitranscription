from typing import Any, Dict, Optional

from app.database.supabase_client import SupabaseClient, get_supabase_client


class OverviewService:
    """Concise operational overview metrics sourced directly from Supabase."""

    def __init__(self, db: Optional[SupabaseClient] = None):
        self.db = db or get_supabase_client()

    async def get_summary(self, *, access_token: str) -> Dict[str, Any]:
        transactions, _ = await self.db.select("transactions", order="created_at.desc", limit=500, access_token=access_token)
        agents, _ = await self.db.select("agents", order="agent_key.asc", access_token=access_token)
        events, _ = await self.db.select("system_events", order="created_at.desc", limit=12, access_token=access_token)

        total_tx = len(transactions)
        processed_tx = sum(1 for t in transactions if t.get("status") == "processed")
        pending_tx = sum(1 for t in transactions if t.get("status") in ("draft", "pending", "validated", "processing"))
        review_tx = sum(1 for t in transactions if t.get("status") == "requires_review")

        active_agents = sum(1 for a in agents if a.get("operational_status") == "operational" and a.get("is_enabled"))
        total_agents = len(agents)
        db_health = await self.db.health_check()

        if db_health.get("connected") and active_agents == total_agents and total_agents > 0:
            system_health = "healthy"
        elif db_health.get("connected") and active_agents > 0:
            system_health = "degraded"
        elif db_health.get("connected"):
            system_health = "agents_offline"
        else:
            system_health = "unavailable"

        return {
            "total_transactions": total_tx,
            "processed_transactions": processed_tx,
            "pending_transactions": pending_tx,
            "requires_review_transactions": review_tx,
            "active_agents": active_agents,
            "total_agents": total_agents,
            "system_health": system_health,
            "database_connected": bool(db_health.get("connected")),
            "recent_transactions": transactions[:8],
            "recent_events": events[:8],
        }


def get_overview_service() -> OverviewService:
    return OverviewService()
