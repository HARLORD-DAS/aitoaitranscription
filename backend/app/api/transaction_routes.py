from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles
from app.orchestration.workflow import TransactionOrchestrator, get_orchestrator
from app.schemas.transactions import TransactionCreate, TransactionUpdate
from app.services.transaction_service import TransactionService, get_transaction_service

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("")
async def list_transactions(
    search: Optional[str] = Query(default=None),
    transaction_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
    service: TransactionService = Depends(get_transaction_service),
):
    rows = await service.list_transactions(
        access_token=user.access_token,
        search=search,
        tx_type=transaction_type,
        tx_status=status_filter,
        date_from=date_from,
        date_to=date_to,
    )
    return {"transactions": rows}


@router.post("")
async def create_transaction(
    body: TransactionCreate,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    service: TransactionService = Depends(get_transaction_service),
):
    tx = await service.create_transaction(
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"transaction": tx}


@router.get("/{transaction_id}")
async def get_transaction_detail(
    transaction_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    service: TransactionService = Depends(get_transaction_service),
):
    return await service.get_transaction_full_details(transaction_id, access_token=user.access_token)


@router.patch("/{transaction_id}")
async def update_transaction(
    transaction_id: str,
    body: TransactionUpdate,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    service: TransactionService = Depends(get_transaction_service),
):
    tx = await service.update_transaction(
        transaction_id,
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"transaction": tx}


@router.post("/{transaction_id}/submit")
async def submit_transaction_for_ai(
    transaction_id: str,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    orchestrator: TransactionOrchestrator = Depends(get_orchestrator),
):
    return await orchestrator.process_transaction(
        transaction_id,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
