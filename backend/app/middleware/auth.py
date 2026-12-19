from typing import Callable, Iterable, Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.database.supabase_client import SupabaseClient, SupabaseError, get_supabase_client

bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    id: str
    email: str
    full_name: str = ""
    role: str = "operator"
    access_token: str


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: SupabaseClient = Depends(get_supabase_client),
) -> AuthenticatedUser:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authentication token",
        )
    token = credentials.credentials
    try:
        user_data = await db.get_auth_user(token)
    except SupabaseError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=exc.message)

    user_id = user_data.get("id", "")
    email = user_data.get("email", "")
    profile = await db.select_one(
        "aipg_profiles",
        filters={"id": f"eq.{user_id}"},
        access_token=token,
    )
    if not profile:
        # Ensure profile row exists if user existed prior to AIPG schema setup
        role_row = await db.select_one("roles", filters={"name": "eq.operator"}, access_token=token)
        created_profiles = await db.insert(
            "aipg_profiles",
            {
                "id": user_id,
                "email": email,
                "full_name": (user_data.get("user_metadata") or {}).get("full_name", ""),
                "role_id": role_row["id"] if role_row else None,
                "role_name": "operator",
            },
            access_token=token,
        )
        profile = created_profiles[0] if created_profiles else {"role_name": "operator"}

    if not profile.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated")

    request.state.user_id = user_id
    request.state.user_email = email
    return AuthenticatedUser(
        id=user_id,
        email=email,
        full_name=profile.get("full_name") or "",
        role=profile.get("role_name") or "operator",
        access_token=token,
    )


def require_roles(*allowed_roles: str) -> Callable:
    allowed = set(allowed_roles)

    async def dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized for this action",
            )
        return user

    return dependency
