from fastapi import APIRouter, Depends

from app.middleware.auth import AuthenticatedUser, get_current_user
from app.services.overview_service import OverviewService, get_overview_service

router = APIRouter(prefix="/overview", tags=["Overview"])


@router.get("")
async def get_overview(
    user: AuthenticatedUser = Depends(get_current_user),
    service: OverviewService = Depends(get_overview_service),
):
    return await service.get_summary(access_token=user.access_token)
