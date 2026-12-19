from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode
import httpx

from app.config.settings import Settings, get_settings


class SupabaseError(Exception):
    """Raised when a Supabase REST or Auth call fails."""

    def __init__(self, message: str, status_code: int = 500, detail: Any = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail


class SupabaseClient:
    """Async Supabase PostgREST and Auth client using user JWT or service role."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.base_url = self.settings.supabase_url.rstrip("/")

    def _headers(
        self,
        access_token: Optional[str] = None,
        use_service_role: bool = False,
        prefer: Optional[str] = None,
    ) -> Dict[str, str]:
        api_key = self.settings.supabase_anon_key
        bearer = access_token
        if use_service_role and self.settings.has_service_role:
            api_key = self.settings.supabase_service_role_key
            bearer = self.settings.supabase_service_role_key
        elif not bearer and self.settings.has_service_role:
            api_key = self.settings.supabase_service_role_key
            bearer = self.settings.supabase_service_role_key

        headers = {
            "apikey": api_key,
            "Content-Type": "application/json",
        }
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        if prefer:
            headers["Prefer"] = prefer
        return headers

    async def get_auth_user(self, access_token: str) -> Dict[str, Any]:
        """Verify a Supabase JWT via /auth/v1/user and return the user payload."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.base_url}/auth/v1/user",
                headers={
                    "apikey": self.settings.supabase_anon_key,
                    "Authorization": f"Bearer {access_token}",
                },
            )
        if resp.status_code != 200:
            raise SupabaseError("Invalid or expired authentication token", status_code=401, detail=resp.text)
        return resp.json()

    async def select(
        self,
        table: str,
        *,
        columns: str = "*",
        filters: Optional[Dict[str, str]] = None,
        order: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        access_token: Optional[str] = None,
        use_service_role: bool = False,
        count: bool = False,
    ) -> Tuple[List[Dict[str, Any]], Optional[int]]:
        params: List[Tuple[str, str]] = [("select", columns)]
        if filters:
            for key, val in filters.items():
                params.append((key, val))
        if order:
            params.append(("order", order))
        if limit is not None:
            params.append(("limit", str(limit)))
        if offset is not None:
            params.append(("offset", str(offset)))

        prefer = "count=exact" if count else None
        url = f"{self.base_url}/rest/v1/{table}?{urlencode(params)}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                url,
                headers=self._headers(access_token=access_token, use_service_role=use_service_role, prefer=prefer),
            )
        if resp.status_code >= 400:
            raise SupabaseError(f"Supabase SELECT failed on {table}: {resp.text}", status_code=resp.status_code, detail=resp.text)

        total_count: Optional[int] = None
        if count:
            content_range = resp.headers.get("content-range", "")
            if "/" in content_range:
                raw_total = content_range.split("/")[-1]
                if raw_total.isdigit():
                    total_count = int(raw_total)

        return resp.json(), total_count

    async def select_one(
        self,
        table: str,
        *,
        columns: str = "*",
        filters: Optional[Dict[str, str]] = None,
        access_token: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Optional[Dict[str, Any]]:
        rows, _ = await self.select(
            table,
            columns=columns,
            filters=filters,
            limit=1,
            access_token=access_token,
            use_service_role=use_service_role,
        )
        return rows[0] if rows else None

    async def insert(
        self,
        table: str,
        payload: Dict[str, Any] | List[Dict[str, Any]],
        *,
        access_token: Optional[str] = None,
        use_service_role: bool = False,
    ) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/rest/v1/{table}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                url,
                json=payload,
                headers=self._headers(
                    access_token=access_token,
                    use_service_role=use_service_role,
                    prefer="return=representation",
                ),
            )
        if resp.status_code >= 400:
            raise SupabaseError(f"Supabase INSERT failed on {table}: {resp.text}", status_code=resp.status_code, detail=resp.text)
        data = resp.json()
        return data if isinstance(data, list) else [data]

    async def update(
        self,
        table: str,
        filters: Dict[str, str],
        payload: Dict[str, Any],
        *,
        access_token: Optional[str] = None,
        use_service_role: bool = False,
    ) -> List[Dict[str, Any]]:
        params = urlencode(list(filters.items()))
        url = f"{self.base_url}/rest/v1/{table}?{params}"
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.patch(
                url,
                json=payload,
                headers=self._headers(
                    access_token=access_token,
                    use_service_role=use_service_role,
                    prefer="return=representation",
                ),
            )
        if resp.status_code >= 400:
            raise SupabaseError(f"Supabase UPDATE failed on {table}: {resp.text}", status_code=resp.status_code, detail=resp.text)
        data = resp.json()
        return data if isinstance(data, list) else [data]

    async def health_check(self) -> Dict[str, Any]:
        """Verify Supabase REST endpoint connectivity."""
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    f"{self.base_url}/rest/v1/",
                    headers={"apikey": self.settings.supabase_anon_key},
                )
            return {
                "connected": resp.status_code < 500,
                "status_code": resp.status_code,
                "url": self.base_url,
            }
        except Exception as exc:
            return {"connected": False, "error": str(exc), "url": self.base_url}


def get_supabase_client() -> SupabaseClient:
    return SupabaseClient()
