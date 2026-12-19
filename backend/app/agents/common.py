import time
from typing import Awaitable, Callable, Dict, Optional
from fastapi import FastAPI, Header, HTTPException, Request, status

from app.communication.a2a_models import A2ATaskRequest, A2ATaskResponse, AgentCard
from app.communication.security import verify_a2a_signature
from app.config.settings import get_settings

AgentHandler = Callable[[A2ATaskRequest, Optional[str]], Awaitable[A2ATaskResponse]]


def create_agent_service_app(
    *,
    card: AgentCard,
    handler: AgentHandler,
) -> FastAPI:
    """Factory creating an independently executable A2A-compatible FastAPI microservice."""

    agent_app = FastAPI(title=card.name, version=card.version, description=card.description)
    idempotency_cache: Dict[str, A2ATaskResponse] = {}
    task_store: Dict[str, A2ATaskResponse] = {}

    @agent_app.get("/.well-known/agent.json", response_model=AgentCard)
    async def get_agent_card() -> AgentCard:
        return card

    @agent_app.get("/health")
    async def health() -> Dict[str, str]:
        return {
            "status": "operational",
            "agent_key": card.agent_key,
            "version": card.version,
        }

    @agent_app.post("/a2a/tasks/send", response_model=A2ATaskResponse)
    async def receive_a2a_task(
        task_req: A2ATaskRequest,
        request: Request,
        x_aipg_agent_token: Optional[str] = Header(default=None),
        x_supabase_user_token: Optional[str] = Header(default=None),
    ) -> A2ATaskResponse:
        settings = get_settings()
        if not verify_a2a_signature(
            settings.a2a_shared_secret,
            x_aipg_agent_token or "",
            task_req.timestamp,
            task_req.message_id,
            task_req.correlation_id,
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing A2A HMAC signature (X-AIPG-Agent-Token).",
            )

        if task_req.idempotency_key in idempotency_cache:
            return idempotency_cache[task_req.idempotency_key]

        start = time.perf_counter()
        try:
            response = await handler(task_req, x_supabase_user_token)
            if response.duration_ms <= 0:
                response.duration_ms = max(1, int((time.perf_counter() - start) * 1000))
            idempotency_cache[task_req.idempotency_key] = response
            task_store[task_req.task_id] = response
            return response
        except Exception as exc:
            duration_ms = max(1, int((time.perf_counter() - start) * 1000))
            failed = A2ATaskResponse(
                task_id=task_req.task_id,
                message_id=task_req.message_id,
                correlation_id=task_req.correlation_id,
                agent_key=card.agent_key,
                status="failed",
                analysis_mode="error",
                duration_ms=duration_ms,
                output={},
                error=str(exc),
            )
            task_store[task_req.task_id] = failed
            return failed

    @agent_app.get("/a2a/tasks/{task_id}", response_model=A2ATaskResponse)
    async def get_task_result(task_id: str) -> A2ATaskResponse:
        if task_id not in task_store:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found on agent service")
        return task_store[task_id]

    return agent_app
