"""Official Meta Instagram API with Instagram Login client (graph.instagram.com)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
from typing import Any
from urllib.parse import urlencode

import httpx

GRAPH_API_VERSION = "v22.0"
GRAPH_BASE = f"https://graph.instagram.com/{GRAPH_API_VERSION}"
OAUTH_AUTHORIZE_URL = "https://www.instagram.com/oauth/authorize"
OAUTH_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
LONG_LIVED_TOKEN_URL = "https://graph.instagram.com/access_token"
REFRESH_TOKEN_URL = "https://graph.instagram.com/refresh_access_token"

DEFAULT_SCOPES = [
    "instagram_business_basic",
    "instagram_business_manage_messages",
    "instagram_business_manage_comments",
    "instagram_business_content_publish",
]


class MetaAPIError(RuntimeError):
    """Raised when Meta Graph API returns an error."""

    def __init__(self, message: str, status_code: int = 400, payload: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


def verify_webhook_signature(app_secret: str, raw_body: bytes, signature_header: str) -> bool:
    """Verify Meta X-Hub-Signature-256 header."""
    if not app_secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


def build_oauth_authorize_url(
    *,
    app_id: str,
    redirect_uri: str,
    state: str,
    scopes: list[str] | None = None,
) -> str:
    params = {
        "enable_fb_login": "0",
        "force_authentication": "1",
        "client_id": app_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": ",".join(scopes or DEFAULT_SCOPES),
        "state": state,
    }
    return f"{OAUTH_AUTHORIZE_URL}?{urlencode(params)}"


class MetaInstagramClient:
    """Async HTTP client for Instagram API with Instagram Login."""

    def __init__(self, timeout: float = 30.0) -> None:
        self._timeout = timeout

    async def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.request(
                method, url, params=params, data=data, json=json_body
            )
        try:
            body = resp.json()
        except Exception:
            body = {"raw": resp.text}
        if resp.status_code >= 400 or (isinstance(body, dict) and "error" in body):
            err = body.get("error", {}) if isinstance(body, dict) else {}
            msg = (
                err.get("message")
                if isinstance(err, dict)
                else str(err or resp.text or f"HTTP {resp.status_code}")
            )
            raise MetaAPIError(msg or f"Meta API error ({resp.status_code})", resp.status_code, body)
        return body if isinstance(body, dict) else {"data": body}

    async def exchange_code_for_long_lived_token(
        self,
        *,
        app_id: str,
        app_secret: str,
        redirect_uri: str,
        code: str,
    ) -> dict[str, Any]:
        short_resp = await self._request(
            "POST",
            OAUTH_TOKEN_URL,
            data={
                "client_id": app_id,
                "client_secret": app_secret,
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code": code,
            },
        )
        short_token = short_resp.get("access_token")
        if not short_token:
            raise MetaAPIError("Short-lived access_token missing in OAuth response", 400, short_resp)

        long_resp = await self._request(
            "GET",
            LONG_LIVED_TOKEN_URL,
            params={
                "grant_type": "ig_exchange_token",
                "client_secret": app_secret,
                "access_token": short_token,
            },
        )
        return {
            "access_token": long_resp.get("access_token", short_token),
            "expires_in": int(long_resp.get("expires_in", 5184000)),
            "user_id": str(short_resp.get("user_id", "")),
        }

    async def refresh_long_lived_token(self, access_token: str) -> dict[str, Any]:
        resp = await self._request(
            "GET",
            REFRESH_TOKEN_URL,
            params={
                "grant_type": "ig_refresh_token",
                "access_token": access_token,
            },
        )
        return {
            "access_token": resp["access_token"],
            "expires_in": int(resp.get("expires_in", 5184000)),
        }

    async def get_profile(self, access_token: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"{GRAPH_BASE}/me",
            params={
                "fields": "id,user_id,username,name,account_type,profile_picture_url,followers_count,follows_count,media_count",
                "access_token": access_token,
            },
        )

    async def list_media(self, access_token: str, limit: int = 12) -> list[dict[str, Any]]:
        resp = await self._request(
            "GET",
            f"{GRAPH_BASE}/me/media",
            params={
                "fields": "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp,like_count,comments_count",
                "limit": limit,
                "access_token": access_token,
            },
        )
        return list(resp.get("data", []))

    async def send_dm(
        self,
        *,
        access_token: str,
        ig_user_id: str,
        recipient_id: str,
        text: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{GRAPH_BASE}/{ig_user_id}/messages",
            params={"access_token": access_token},
            json_body={
                "recipient": {"id": recipient_id},
                "message": {"text": text},
            },
        )

    async def reply_comment(
        self,
        *,
        access_token: str,
        comment_id: str,
        text: str,
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            f"{GRAPH_BASE}/{comment_id}/replies",
            params={"access_token": access_token},
            json_body={"message": text},
        )

    async def publish_media(
        self,
        *,
        access_token: str,
        ig_user_id: str,
        media_url: str,
        caption: str = "",
        media_type: str = "IMAGE",
    ) -> dict[str, Any]:
        kind = media_type.upper()
        payload: dict[str, Any] = {"caption": caption}
        if kind == "REELS":
            payload["media_type"] = "REELS"
            payload["video_url"] = media_url
        else:
            payload["image_url"] = media_url

        container = await self._request(
            "POST",
            f"{GRAPH_BASE}/{ig_user_id}/media",
            params={"access_token": access_token},
            json_body=payload,
        )
        creation_id = container.get("id")
        if not creation_id:
            raise MetaAPIError("Container creation_id missing", 400, container)

        # Reels/videos need processing before publish
        if kind == "REELS":
            for _ in range(15):
                status_resp = await self._request(
                    "GET",
                    f"{GRAPH_BASE}/{creation_id}",
                    params={"fields": "status_code,status", "access_token": access_token},
                )
                code = str(status_resp.get("status_code", "")).upper()
                if code == "FINISHED":
                    break
                if code in ("ERROR", "EXPIRED"):
                    raise MetaAPIError(
                        f"Reel container failed: {status_resp}", 400, status_resp
                    )
                await asyncio.sleep(2)

        published = await self._request(
            "POST",
            f"{GRAPH_BASE}/{ig_user_id}/media_publish",
            params={"access_token": access_token},
            json_body={"creation_id": creation_id},
        )
        return {"creation_id": creation_id, "id": published.get("id", "")}
