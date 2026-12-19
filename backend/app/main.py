import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config.settings import get_settings
from app.database.supabase_client import get_supabase_client
from app.middleware.request_logging import RequestLoggingMiddleware
from app.services.llm_service import get_llm_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI-to-AI Protocol Generator (AIPG) for Intelligent Banking Transactions",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestLoggingMiddleware)
app.include_router(api_router)


@app.get("/health")
async def root_health():
    db = get_supabase_client()
    llm = get_llm_service()
    db_health = await db.health_check()
    return {
        "status": "ok" if db_health.get("connected") else "degraded",
        "service": "aipg-backend",
        "database": db_health,
        "llm": llm.status_summary(),
    }
