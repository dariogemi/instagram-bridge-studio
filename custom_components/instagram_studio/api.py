"""Async API client for Instagram Bridge Studio Add-on."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientSession, ClientTimeout


class InstagramStudioAPIError(Exception):
    """Raised when the Instagram Bridge Studio Add-on returns an error."""


class InstagramStudioClient:
    """HTTP client for the local Instagram Bridge Studio Add-on."""

    def __init__(
        self,
        session: ClientSession,
        base_url: str,
        api_key: str = "",
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key.strip()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-API-Key"] = self._api_key
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        timeout = ClientTimeout(total=30)
        async with self._session.request(
            method,
            url,
            headers=self._headers(),
            params=params,
            json=json_body,
            timeout=timeout,
        ) as resp:
            try:
                data = await resp.json()
            except Exception:
                data = {"detail": await resp.text()}
            if resp.status >= 400:
                detail = data.get("detail") if isinstance(data, dict) else str(data)
                raise InstagramStudioAPIError(f"HTTP {resp.status}: {detail}")
            return data if isinstance(data, dict) else {"data": data}

    async def health(self) -> dict[str, Any]:
        return await self._request("GET", "/api/health")

    async def get_status(self) -> dict[str, Any]:
        return await self._request("GET", "/api/status")

    async def sync_profile(self) -> dict[str, Any]:
        return await self._request("POST", "/api/profile/sync")

    async def list_dms(self, limit: int = 20, status: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if status:
            params["status"] = status
        return await self._request("GET", "/api/dms", params=params)

    async def list_comments(self, limit: int = 20, status: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if status:
            params["status"] = status
        return await self._request("GET", "/api/comments", params=params)

    async def list_drafts(self, limit: int = 20, status: str | None = None) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if status:
            params["status"] = status
        return await self._request("GET", "/api/drafts", params=params)

    async def create_draft(self, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._request("POST", "/api/drafts", json_body=payload)

    async def approve_draft(self, draft_id: int) -> dict[str, Any]:
        return await self._request("POST", f"/api/drafts/{draft_id}/approve")

    async def reject_draft(self, draft_id: int) -> dict[str, Any]:
        return await self._request("POST", f"/api/drafts/{draft_id}/reject")

    async def send_dm(self, recipient_id: str, text: str, recipient_label: str = "") -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/dms/send",
            json_body={
                "recipient_id": recipient_id,
                "text": text,
                "recipient_label": recipient_label,
            },
        )

    async def reply_comment(self, comment_id: str, text: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/comments/reply",
            json_body={"comment_id": comment_id, "text": text},
        )

    async def publish_post(
        self, media_url: str, caption: str = "", media_type: str = "IMAGE"
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/publish",
            json_body={
                "media_url": media_url,
                "caption": caption,
                "media_type": media_type,
            },
        )

    async def render_story_card(
        self,
        *,
        title: str,
        body: str,
        subtitle: str = "",
        footer: str = "",
        theme: str = "cosmic",
        publish_now: bool = False,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/media/render-card",
            json_body={
                "title": title,
                "body": body,
                "subtitle": subtitle,
                "footer": footer,
                "theme": theme,
                "publish_now": publish_now,
            },
        )
