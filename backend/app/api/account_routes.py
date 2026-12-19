from fastapi import APIRouter, Depends

from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles
from app.schemas.transactions import SimulatedAccountCreate
from app.services.account_service import AccountService, get_account_service

router = APIRouter(prefix="/accounts", tags=["Simulated Accounts"])


@router.get("")
async def list_accounts(
    user: AuthenticatedUser = Depends(get_current_user),
    service: AccountService = Depends(get_account_service),
):
    accounts = await service.list_accounts(access_token=user.access_token)
    return {"accounts": accounts}


@router.post("")
async def create_account(
    body: SimulatedAccountCreate,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    service: AccountService = Depends(get_account_service),
):
    account = await service.create_account(
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"account": account}
