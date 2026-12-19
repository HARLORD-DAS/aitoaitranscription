from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse

from app.middleware.auth import AuthenticatedUser, get_current_user
from app.reporting.service import ReportingService, get_reporting_service

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])


@router.get("")
async def get_reports(
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    agent_key: Optional[str] = Query(default=None),
    transaction_id: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    service: ReportingService = Depends(get_reporting_service),
):
    return await service.generate_reports(
        access_token=user.access_token,
        date_from=date_from,
        date_to=date_to,
        agent_key=agent_key,
        transaction_id=transaction_id,
    )


@router.get("/export")
async def export_reports_csv(
    section: str = Query(default="transactions"),
    user: AuthenticatedUser = Depends(get_current_user),
    service: ReportingService = Depends(get_reporting_service),
):
    csv_text = await service.export_csv(section=section, access_token=user.access_token)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=aipg_{section}_report.csv"},
    )
