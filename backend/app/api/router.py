from fastapi import APIRouter

from app.api import (
    account_routes,
    agent_routes,
    audit_routes,
    auth_routes,
    communication_routes,
    decision_routes,
    overview_routes,
    protocol_routes,
    report_routes,
    settings_routes,
    transaction_routes,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_routes.router)
api_router.include_router(overview_routes.router)
api_router.include_router(account_routes.router)
api_router.include_router(transaction_routes.router)
api_router.include_router(protocol_routes.router)
api_router.include_router(agent_routes.router)
api_router.include_router(communication_routes.router)
api_router.include_router(decision_routes.router)
api_router.include_router(report_routes.router)
api_router.include_router(audit_routes.router)
api_router.include_router(settings_routes.router)
