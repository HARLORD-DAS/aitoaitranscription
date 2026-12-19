from fastapi import APIRouter, Depends, HTTPException, status

from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles
from app.orchestration.workflow import TransactionOrchestrator, get_orchestrator
from app.protocol.generator import ProtocolService, get_protocol_service
from app.protocol.templates import PROTOCOL_TEMPLATES
from app.protocol.validator import validate_protocol_payload
from app.schemas.protocols import ProtocolGenerateRequest, ProtocolUpdateRequest, ProtocolValidateRequest

router = APIRouter(prefix="/protocols", tags=["Protocol Studio"])


@router.get("")
async def list_protocols(
    user: AuthenticatedUser = Depends(get_current_user),
    service: ProtocolService = Depends(get_protocol_service),
):
    protocols = await service.list_protocols(access_token=user.access_token)
    return {"protocols": protocols}


@router.get("/templates")
async def get_templates(user: AuthenticatedUser = Depends(get_current_user)):
    return {"templates": PROTOCOL_TEMPLATES}


@router.post("/generate")
async def generate_protocol(
    body: ProtocolGenerateRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    service: ProtocolService = Depends(get_protocol_service),
):
    protocol = await service.generate_protocol(
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"protocol": protocol}


@router.post("/validate")
async def validate_protocol(
    body: ProtocolValidateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    is_valid, errors = validate_protocol_payload(body.payload_json)
    return {"valid": is_valid, "errors": errors}


@router.get("/{protocol_id}")
async def get_protocol(
    protocol_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
    service: ProtocolService = Depends(get_protocol_service),
):
    return await service.get_protocol(protocol_id, access_token=user.access_token)


@router.put("/{protocol_id}")
async def update_protocol(
    protocol_id: str,
    body: ProtocolUpdateRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    service: ProtocolService = Depends(get_protocol_service),
):
    protocol = await service.update_protocol(
        protocol_id,
        body,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        access_token=user.access_token,
    )
    return {"protocol": protocol}


@router.post("/{protocol_id}/test")
async def test_protocol_execution(
    protocol_id: str,
    user: AuthenticatedUser = Depends(require_roles("admin", "operator", "analyst")),
    service: ProtocolService = Depends(get_protocol_service),
    orchestrator: TransactionOrchestrator = Depends(get_orchestrator),
):
    proto = await service.get_protocol(protocol_id, access_token=user.access_token)
    is_valid, errors = validate_protocol_payload(proto["payload_json"])
    if not is_valid:
        return {"tested": False, "valid": False, "errors": errors}
    if proto.get("transaction_id"):
        res = await orchestrator.process_transaction(
            proto["transaction_id"],
            user_id=user.id,
            user_email=user.email,
            user_role=user.role,
            access_token=user.access_token,
        )
        return {"tested": True, "valid": True, "execution_result": res}
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Protocol schema is valid. Link this protocol to a transaction to execute live A2A agent processing.",
    )
