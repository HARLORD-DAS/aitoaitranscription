from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.audit.service import AuditService, get_audit_service
from app.database.supabase_client import SupabaseClient, get_supabase_client
from app.middleware.auth import AuthenticatedUser, get_current_user, require_roles

router = APIRouter(prefix="/auth", tags=["Authentication"])


class UpdateRoleRequest(BaseModel):
    role_name: str


@router.get("/me")
async def get_me(
    user: AuthenticatedUser = Depends(get_current_user),
    db: SupabaseClient = Depends(get_supabase_client),
):
    role_row = await db.select_one("roles", filters={"name": f"eq.{user.role}"}, access_token=user.access_token)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "permissions": (role_row or {}).get("permissions", []),
    }


@router.get("/users")
async def list_users(
    user: AuthenticatedUser = Depends(require_roles("admin")),
    db: SupabaseClient = Depends(get_supabase_client),
):
    rows, _ = await db.select("aipg_profiles", order="created_at.desc", access_token=user.access_token)
    return {"users": rows}


@router.patch("/users/{target_user_id}/role")
async def update_user_role(
    target_user_id: str,
    body: UpdateRoleRequest,
    user: AuthenticatedUser = Depends(require_roles("admin")),
    db: SupabaseClient = Depends(get_supabase_client),
    audit: AuditService = Depends(get_audit_service),
):
    role_row = await db.select_one("roles", filters={"name": f"eq.{body.role_name}"}, access_token=user.access_token)
    if not role_row:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role name")
    rows = await db.update(
        "aipg_profiles",
        filters={"id": f"eq.{target_user_id}"},
        payload={"role_id": role_row["id"], "role_name": role_row["name"]},
        access_token=user.access_token,
    )
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found")
    await audit.record(
        action="user.role_updated",
        entity_type="aipg_profile",
        entity_id=target_user_id,
        actor_id=user.id,
        actor_email=user.email,
        actor_role=user.role,
        details={"new_role": role_row["name"]},
        access_token=user.access_token,
    )
    return {"user": rows[0]}
