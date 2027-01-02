"""FastAPI application for Instagram Bridge Studio Home Assistant Add-on."""

from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .config import AppConfig, load_config
from .db import Database
from .ha_events import HAEventEmitter
from .mcp_router import create_mcp_router
from .meta_client import (
    MetaAPIError,
    MetaInstagramClient,
    build_oauth_authorize_url,
    is_fb_unified_token,
    verify_webhook_signature,
)
from .story_card import render_story_card

logger = logging.getLogger("instagram_studio")


class SettingsUpdate(BaseModel):
    meta_app_id: str | None = None
    meta_app_secret: str | None = None
    webhook_verify_token: str | None = None
    public_base_url: str | None = None
    access_token: str | None = None
    ig_user_id: str | None = None
    ig_username: str | None = None


class DraftCreate(BaseModel):
    kind: str = Field(..., pattern="^(dm|comment_reply|post)$")
    target_id: str = ""
    target_label: str = ""
    text: str = ""
    media_url: str = ""
    media_type: str = Field("IMAGE", pattern="^(IMAGE|REELS|STORIES)$")
    source: str = "ai"
    metadata: dict[str, Any] = Field(default_factory=dict)


class DraftPatch(BaseModel):
    text: str | None = None
    media_url: str | None = None
    media_type: str | None = Field(default=None, pattern="^(IMAGE|REELS|STORIES)$")


class DirectDMRequest(BaseModel):
    recipient_id: str
    text: str
    recipient_label: str = ""


class DirectCommentReplyRequest(BaseModel):
    comment_id: str
    text: str


class DirectPublishRequest(BaseModel):
    media_url: str
    caption: str = ""
    media_type: str = Field("IMAGE", pattern="^(IMAGE|REELS|STORIES)$")


class StoryCardRequest(BaseModel):
    title: str
    body: str
    subtitle: str = ""
    footer: str = ""
    theme: str = Field("cosmic", pattern="^(cosmic|sunset|emerald|obsidian)$")
    publish_now: bool = False


class StatusPatch(BaseModel):
    status: str = Field(..., pattern="^(unread|read|replied)$")


def create_app(
    config: AppConfig | None = None,
    meta_client: MetaInstagramClient | None = None,
) -> FastAPI:
    cfg = config or load_config()
    db = Database(cfg.db_path)
    meta = meta_client or MetaInstagramClient()
    ha_events = HAEventEmitter(cfg.ha_core_url, cfg.supervisor_token)

    def _public_base_url() -> str:
        return (db.get_setting("public_base_url") or cfg.public_base_url).strip().rstrip("/")

    def _token_days_remaining() -> int | None:
        exp_str = db.get_setting("token_expires_at")
        if not exp_str:
            return None
        try:
            exp = datetime.fromisoformat(exp_str)
            delta = exp - datetime.now(timezone.utc)
            return max(0, int(delta.total_seconds() // 86400))
        except Exception:
            return None

    async def _maybe_refresh_token(force: bool = False) -> dict[str, Any]:
        token = db.get_setting("access_token")
        if not token:
            return {"refreshed": False, "reason": "no_token"}
        if is_fb_unified_token(token):
            return {"refreshed": False, "reason": "system_user_token_never_expires"}
        days = _token_days_remaining()
        if not force and days is not None and days > cfg.auto_refresh_days_threshold:
            return {"refreshed": False, "days_remaining": days}
        try:
            refreshed = await meta.refresh_long_lived_token(token)
            new_token = refreshed["access_token"]
            expires_in = int(refreshed.get("expires_in", 5184000))
            expires_at = (
                datetime.now(timezone.utc) + timedelta(seconds=expires_in)
            ).isoformat()
            db.set_setting("access_token", new_token)
            db.set_setting("token_expires_at", expires_at)
            db.log_activity("oauth", "Long-lived Instagram access token refreshed automatically.")
            return {"refreshed": True, "token_expires_at": expires_at}
        except Exception as exc:
            db.log_activity("oauth", f"Token refresh failed: {exc}", level="error")
            return {"refreshed": False, "error": str(exc)}

    async def _token_refresh_loop() -> None:
        while True:
            await asyncio.sleep(6 * 3600)
            await _maybe_refresh_token(force=False)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task = asyncio.create_task(_token_refresh_loop())
        try:
            yield
        finally:
            task.cancel()
            db.close()

    app = FastAPI(
        title="Instagram Bridge Studio",
        version=__version__,
        lifespan=lifespan,
    )

    # -- Auth middleware for API/MCP when api_key is configured --
    @app.middleware("http")
    async def api_key_guard(request: Request, call_next):
        path = request.url.path
        if (
            cfg.api_key
            and (path.startswith("/api/") or path == "/mcp")
            and path not in ("/api/health", "/api/oauth/callback")
        ):
            is_ingress = bool(request.headers.get("X-Ingress-Path"))
            if not is_ingress:
                provided = request.headers.get("X-API-Key", "")
                if not provided:
                    auth = request.headers.get("Authorization", "")
                    if auth.lower().startswith("bearer "):
                        provided = auth[7:].strip()
                if not secrets.compare_digest(provided, cfg.api_key):
                    return JSONResponse({"detail": "Invalid or missing API key"}, status_code=401)
        return await call_next(request)

    async def _resolve_ig_user(user_id: str) -> dict[str, str]:
        """Resolve an Instagram-scoped ID to {username, name, label} with SQLite caching."""
        if not user_id:
            return {"username": "", "name": "", "label": ""}
        cached = db.get_cached_user(user_id)
        if cached and (cached.get("username") or cached.get("name")):
            u = cached.get("username", "")
            n = cached.get("name", "")
            label = f"{n} (@{u})" if (n and u) else (f"@{u}" if u else n)
            return {"username": u, "name": n, "label": label}
        token = db.get_setting("access_token")
        if not token:
            return {"username": "", "name": "", "label": user_id}
        try:
            prof = await meta.get_user_profile(token, user_id)
            u = str(prof.get("username", "")).strip()
            n = str(prof.get("name", "")).strip()
            pic = str(prof.get("profile_pic", "")).strip()
            db.upsert_cached_user(user_id=user_id, username=u, name=n, profile_pic=pic)
            label = f"{n} (@{u})" if (n and u) else (f"@{u}" if u else (n or user_id))
            return {"username": u, "name": n, "label": label}
        except Exception as exc:
            logger.debug("Could not resolve IG user %s: %s", user_id, exc)
            return {"username": "", "name": "", "label": user_id}

    def _build_status() -> dict[str, Any]:
        counts = db.get_counts()
        token = db.get_setting("access_token")
        public_url = _public_base_url()
        profile_raw = db.get_setting("profile_json")
        profile = json.loads(profile_raw) if profile_raw else {}
        return {
            "version": __version__,
            "connected": bool(token and db.get_setting("ig_user_id")),
            "ig_user_id": db.get_setting("ig_user_id"),
            "ig_username": db.get_setting("ig_username") or profile.get("username", ""),
            "account_type": profile.get("account_type", ""),
            "followers_count": profile.get("followers_count"),
            "follows_count": profile.get("follows_count"),
            "media_count": profile.get("media_count"),
            "profile_picture_url": profile.get("profile_picture_url", ""),
            "token_expires_at": db.get_setting("token_expires_at"),
            "token_days_remaining": _token_days_remaining(),
            "public_base_url": public_url,
            "webhook_url": f"{public_url}/webhook/instagram" if public_url else "",
            "oauth_redirect_uri": f"{public_url}/api/oauth/callback" if public_url else "",
            "ha_events_enabled": ha_events.enabled,
            "counts": counts,
        }

    def _stage_local_media_if_needed(media_url: str) -> str:
        """If media_url is a local /config or /share path, convert PNG->JPEG and stage it via /public/media/."""
        raw = media_url.strip()
        if not (raw.startswith("/config/") or raw.startswith("/share/")):
            return raw
        src = Path(raw)
        if not src.is_file():
            raise HTTPException(status_code=404, detail=f"Local media file not found: {raw}")
        token = secrets.token_urlsafe(18)
        if src.suffix.lower() in (".png", ".webp", ".bmp"):
            from PIL import Image

            safe_name = f"{src.stem}.jpg"
            dest = cfg.media_dir / f"{token}_{safe_name}"
            with Image.open(src) as im:
                im.convert("RGB").save(dest, format="JPEG", quality=95, optimize=True)
            content_type = "image/jpeg"
        else:
            safe_name = src.name.replace(" ", "_")
            dest = cfg.media_dir / f"{token}_{safe_name}"
            dest.write_bytes(src.read_bytes())
            content_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"

        db.add_staged_media(
            token=token,
            filename=safe_name,
            content_type=content_type,
            file_path=str(dest),
        )
        public_url = _public_base_url()
        rel_path = f"/public/media/{token}/{safe_name}"
        return f"{public_url}{rel_path}" if public_url else rel_path

    async def _execute_draft(draft: dict[str, Any]) -> dict[str, Any]:
        token = db.get_setting("access_token")
        ig_user_id = db.get_setting("ig_user_id")
        if not token or not ig_user_id:
            raise HTTPException(
                status_code=400,
                detail="Instagram account is not connected (missing access_token or ig_user_id).",
            )
        kind = draft["kind"]
        try:
            if kind == "dm":
                res = await meta.send_dm(
                    access_token=token,
                    ig_user_id=ig_user_id,
                    recipient_id=draft["target_id"],
                    text=draft["text"],
                )
                result_id = str(res.get("message_id") or res.get("id") or "")
                db.add_dm(
                    external_id=result_id or None,
                    sender_id=ig_user_id,
                    sender_username=db.get_setting("ig_username"),
                    recipient_id=draft["target_id"],
                    direction="outbound",
                    text=draft["text"],
                    status="replied",
                    raw_payload=res,
                )
            elif kind == "comment_reply":
                res = await meta.reply_comment(
                    access_token=token,
                    comment_id=draft["target_id"],
                    text=draft["text"],
                )
                result_id = str(res.get("id") or "")
            elif kind == "post":
                if not draft["media_url"]:
                    raise HTTPException(status_code=400, detail="Post draft requires media_url.")
                final_media_url = _stage_local_media_if_needed(draft["media_url"])
                res = await meta.publish_media(
                    access_token=token,
                    ig_user_id=ig_user_id,
                    media_url=final_media_url,
                    caption=draft["text"],
                    media_type=draft["media_type"] or "IMAGE",
                )
                result_id = str(res.get("id") or "")
            else:
                raise HTTPException(status_code=400, detail=f"Unsupported draft kind: {kind}")

            updated = db.update_draft(
                draft["id"], status="sent", external_result_id=result_id, error_message=""
            )
            db.log_activity("draft", f"Draft #{draft['id']} ({kind}) approved and sent.", details={"result_id": result_id})
            await ha_events.fire(
                "instagram_studio_draft_updated",
                {"draft_id": draft["id"], "kind": kind, "status": "sent", "result_id": result_id},
            )
            return updated or draft
        except MetaAPIError as exc:
            db.update_draft(draft["id"], status="failed", error_message=str(exc))
            db.log_activity("draft", f"Draft #{draft['id']} failed: {exc}", level="error")
            raise HTTPException(status_code=502, detail=f"Meta API error: {exc}") from exc

    # -- Health & Status --

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/status")
    async def status() -> dict[str, Any]:
        return _build_status()

    # -- Settings & OAuth --

    @app.get("/api/settings")
    async def get_settings() -> dict[str, Any]:
        all_s = db.get_all_settings()
        return {
            "meta_app_id": all_s.get("meta_app_id", ""),
            "meta_app_secret_configured": bool(all_s.get("meta_app_secret")),
            "webhook_verify_token": all_s.get("webhook_verify_token", ""),
            "public_base_url": _public_base_url(),
            "access_token_configured": bool(all_s.get("access_token")),
            "ig_user_id": all_s.get("ig_user_id", ""),
            "ig_username": all_s.get("ig_username", ""),
            "token_expires_at": all_s.get("token_expires_at", ""),
        }

    @app.put("/api/settings")
    async def update_settings(payload: SettingsUpdate) -> dict[str, Any]:
        updates = payload.model_dump(exclude_none=True)
        for key, val in updates.items():
            cleaned = val.strip()
            if key == "public_base_url":
                cleaned = cleaned.rstrip("/")
            if key in ("meta_app_secret", "access_token") and cleaned == "":
                continue
            db.set_setting(key, cleaned)
        db.log_activity("settings", "Configuration updated.", details={"keys": list(updates.keys())})
        return await get_settings()

    @app.get("/api/oauth/url")
    async def oauth_url() -> dict[str, str]:
        app_id = db.get_setting("meta_app_id")
        public_url = _public_base_url()
        if not app_id:
            raise HTTPException(status_code=400, detail="Configure meta_app_id first.")
        if not public_url:
            raise HTTPException(
                status_code=400,
                detail="Configure public_base_url (your HTTPS DuckDNS/reverse proxy URL) first.",
            )
        state = secrets.token_urlsafe(24)
        db.set_setting("oauth_state", state)
        redirect_uri = f"{public_url}/api/oauth/callback"
        url = build_oauth_authorize_url(app_id=app_id, redirect_uri=redirect_uri, state=state)
        return {"url": url, "redirect_uri": redirect_uri}

    @app.get("/api/oauth/callback")
    async def oauth_callback(
        code: str = Query(default=""),
        state: str = Query(default=""),
        error: str = Query(default=""),
        error_description: str = Query(default=""),
    ) -> HTMLResponse:
        if error:
            db.log_activity("oauth", f"OAuth denied: {error} - {error_description}", level="error")
            return HTMLResponse(
                f"<h2>Instagram OAuth Error</h2><p>{error}: {error_description}</p>",
                status_code=400,
            )
        expected_state = db.get_setting("oauth_state")
        if not code or not expected_state or not secrets.compare_digest(state, expected_state):
            return HTMLResponse("<h2>Invalid OAuth state or missing code.</h2>", status_code=400)

        app_id = db.get_setting("meta_app_id")
        app_secret = db.get_setting("meta_app_secret")
        redirect_uri = f"{_public_base_url()}/api/oauth/callback"
        try:
            token_info = await meta.exchange_code_for_long_lived_token(
                app_id=app_id, app_secret=app_secret, redirect_uri=redirect_uri, code=code
            )
            access_token = token_info["access_token"]
            expires_at = (
                datetime.now(timezone.utc) + timedelta(seconds=token_info["expires_in"])
            ).isoformat()
            db.set_setting("access_token", access_token)
            db.set_setting("token_expires_at", expires_at)
            db.set_setting("oauth_state", "")

            profile = await meta.get_profile(access_token)
            ig_user_id = str(profile.get("user_id") or profile.get("id") or token_info.get("user_id") or "")
            db.set_setting("ig_user_id", ig_user_id)
            db.set_setting("ig_username", str(profile.get("username", "")))
            db.set_setting("profile_json", json.dumps(profile, ensure_ascii=False))
            db.log_activity(
                "oauth",
                f"Connected Instagram account @{profile.get('username', ig_user_id)}.",
            )
            return HTMLResponse(
                f"<h2>Instagram Bridge Studio Connected!</h2>"
                f"<p>Account <strong>@{profile.get('username', '')}</strong> linked successfully. "
                f"You can close this tab and return to Home Assistant.</p>"
            )
        except Exception as exc:
            db.log_activity("oauth", f"OAuth exchange failed: {exc}", level="error")
            return HTMLResponse(f"<h2>OAuth Exchange Failed</h2><p>{exc}</p>", status_code=500)

    @app.post("/api/oauth/refresh")
    async def refresh_token_endpoint() -> dict[str, Any]:
        return await _maybe_refresh_token(force=True)

    @app.post("/api/profile/sync")
    async def sync_profile() -> dict[str, Any]:
        token = db.get_setting("access_token")
        if not token:
            raise HTTPException(status_code=400, detail="Not connected to Instagram.")
        ig_user_id_saved = db.get_setting("ig_user_id")
        try:
            profile = await meta.get_profile(token, ig_user_id=ig_user_id_saved)
        except MetaAPIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        ig_user_id = str(profile.get("user_id") or profile.get("id") or ig_user_id_saved or "")
        if ig_user_id:
            db.set_setting("ig_user_id", ig_user_id)
        if profile.get("username"):
            db.set_setting("ig_username", str(profile["username"]))
        db.set_setting("profile_json", json.dumps(profile, ensure_ascii=False))
        db.log_activity("profile", f"Synced profile @{profile.get('username', '')}.")
        return profile

    @app.get("/api/media")
    async def list_ig_media(limit: int = Query(default=12, ge=1, le=50)) -> dict[str, Any]:
        token = db.get_setting("access_token")
        if not token:
            return {"items": []}
        try:
            items = await meta.list_media(
                token, limit=limit, ig_user_id=db.get_setting("ig_user_id")
            )
            return {"items": items}
        except MetaAPIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    # -- Meta Webhooks --

    @app.get("/webhook/instagram")
    async def webhook_verify(
        hub_mode: str = Query(default="", alias="hub.mode"),
        hub_verify_token: str = Query(default="", alias="hub.verify_token"),
        hub_challenge: str = Query(default="", alias="hub.challenge"),
    ) -> PlainTextResponse:
        expected = db.get_setting("webhook_verify_token")
        if hub_mode == "subscribe" and expected and secrets.compare_digest(hub_verify_token, expected):
            db.log_activity("webhook", "Meta webhook verified successfully.")
            return PlainTextResponse(hub_challenge, status_code=200)
        raise HTTPException(status_code=403, detail="Webhook verification failed")

    @app.post("/webhook/instagram")
    async def webhook_receive(request: Request) -> dict[str, Any]:
        raw_body = await request.body()
        app_secret = db.get_setting("meta_app_secret")
        sig = request.headers.get("X-Hub-Signature-256", "")
        if app_secret and not verify_webhook_signature(app_secret, raw_body, sig):
            db.log_activity("webhook", "Rejected webhook with invalid signature.", level="warning")
            raise HTTPException(status_code=403, detail="Invalid webhook signature")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid JSON payload") from exc

        processed = {"dms": 0, "comments": 0, "mentions": 0}
        ig_self_id = db.get_setting("ig_user_id")

        for entry in payload.get("entry", []):
            # 1) Direct Messages (entry[].messaging[])
            for msg_event in entry.get("messaging", []):
                sender_id = str((msg_event.get("sender") or {}).get("id", ""))
                recipient_id = str((msg_event.get("recipient") or {}).get("id", ""))
                message = msg_event.get("message") or {}
                if not message or message.get("is_echo"):
                    continue
                if ig_self_id and sender_id == ig_self_id:
                    continue
                text = str(message.get("text", ""))
                attachments = message.get("attachments") or []
                media_url = ""
                if attachments and isinstance(attachments[0], dict):
                    media_url = str((attachments[0].get("payload") or {}).get("url", ""))
                resolved = await _resolve_ig_user(sender_id)
                sender_label = resolved["label"] if resolved["label"] != sender_id else ""
                saved = db.add_dm(
                    external_id=str(message.get("mid", "")) or None,
                    sender_id=sender_id,
                    sender_username=sender_label,
                    recipient_id=recipient_id,
                    direction="inbound",
                    text=text,
                    media_url=media_url,
                    status="unread",
                    raw_payload=msg_event,
                )
                processed["dms"] += 1
                await ha_events.fire(
                    "instagram_studio_dm_received",
                    {
                        "dm_id": saved["id"],
                        "external_id": saved["external_id"],
                        "sender_id": sender_id,
                        "sender_username": sender_label or sender_id,
                        "sender_name": resolved["name"],
                        "text": text,
                        "media_url": media_url,
                    },
                )

            # 2) Comments & Mentions (entry[].changes[])
            for change in entry.get("changes", []):
                field = str(change.get("field", ""))
                value = change.get("value") or {}
                if field == "comments":
                    from_info = value.get("from") or {}
                    saved = db.add_comment(
                        external_id=str(value.get("id", "")) or None,
                        media_id=str((value.get("media") or {}).get("id", "")),
                        parent_id=str(value.get("parent_id", "")),
                        author_id=str(from_info.get("id", "")),
                        author_username=str(from_info.get("username", "")),
                        kind="comment",
                        text=str(value.get("text", "")),
                        status="unread",
                        raw_payload=change,
                    )
                    processed["comments"] += 1
                    await ha_events.fire(
                        "instagram_studio_comment_received",
                        {
                            "comment_id": saved["id"],
                            "external_id": saved["external_id"],
                            "media_id": saved["media_id"],
                            "author_username": saved["author_username"],
                            "text": saved["text"],
                        },
                    )
                elif field == "mentions":
                    saved = db.add_comment(
                        external_id=str(value.get("comment_id") or value.get("media_id") or "") or None,
                        media_id=str(value.get("media_id", "")),
                        kind="mention",
                        text=str(value.get("text", "Mentioned your account")),
                        status="unread",
                        raw_payload=change,
                    )
                    processed["mentions"] += 1
                    await ha_events.fire(
                        "instagram_studio_mention_received",
                        {
                            "comment_id": saved["id"],
                            "external_id": saved["external_id"],
                            "media_id": saved["media_id"],
                            "text": saved["text"],
                        },
                    )

        db.log_activity("webhook", f"Processed Meta webhook: {processed}", details=processed)
        return {"ok": True, "processed": processed}

    # -- DMs & Comments API --

    @app.get("/api/dms")
    async def list_dms(
        limit: int = Query(default=50, ge=1, le=200),
        status_filter: str | None = Query(default=None, alias="status"),
    ) -> dict[str, Any]:
        items = db.list_dms(limit=limit, status=status_filter)
        # Backfill missing usernames for older DMs that only stored numeric IGSIDs
        unresolved_ids: list[str] = []
        for item in items:
            sid = str(item.get("sender_id", ""))
            uname = str(item.get("sender_username", ""))
            if sid and (not uname or uname == sid) and sid not in unresolved_ids:
                unresolved_ids.append(sid)
        for sid in unresolved_ids[:10]:
            await _resolve_ig_user(sid)
        if unresolved_ids:
            items = db.list_dms(limit=limit, status=status_filter)
        return {"items": items}

    @app.patch("/api/dms/{dm_id}")
    async def patch_dm(dm_id: int, body: StatusPatch) -> dict[str, Any]:
        updated = db.mark_dm_status(dm_id, body.status)
        if not updated:
            raise HTTPException(status_code=404, detail="DM not found")
        return updated

    @app.post("/api/dms/send")
    async def send_dm_direct(body: DirectDMRequest) -> dict[str, Any]:
        draft = db.create_draft(
            kind="dm",
            target_id=body.recipient_id,
            target_label=body.recipient_label or body.recipient_id,
            text=body.text,
            source="direct",
        )
        return await _execute_draft(draft)

    @app.get("/api/comments")
    async def list_comments(
        limit: int = Query(default=50, ge=1, le=200),
        status_filter: str | None = Query(default=None, alias="status"),
        kind: str | None = Query(default=None),
    ) -> dict[str, Any]:
        return {"items": db.list_comments(limit=limit, status=status_filter, kind=kind)}

    @app.patch("/api/comments/{comment_id}")
    async def patch_comment(comment_id: int, body: StatusPatch) -> dict[str, Any]:
        updated = db.mark_comment_status(comment_id, body.status)
        if not updated:
            raise HTTPException(status_code=404, detail="Comment not found")
        return updated

    @app.post("/api/comments/reply")
    async def reply_comment_direct(body: DirectCommentReplyRequest) -> dict[str, Any]:
        draft = db.create_draft(
            kind="comment_reply",
            target_id=body.comment_id,
            target_label=body.comment_id,
            text=body.text,
            source="direct",
        )
        return await _execute_draft(draft)

    @app.post("/api/publish")
    async def publish_direct(body: DirectPublishRequest) -> dict[str, Any]:
        draft = db.create_draft(
            kind="post",
            text=body.caption,
            media_url=body.media_url,
            media_type=body.media_type,
            source="direct",
        )
        return await _execute_draft(draft)

    # -- Drafts (Human-in-the-Loop Approval Queue) --

    @app.get("/api/drafts")
    async def list_drafts(
        status_filter: str | None = Query(default=None, alias="status"),
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        return {"items": db.list_drafts(status=status_filter, limit=limit)}

    @app.post("/api/drafts")
    async def create_draft(body: DraftCreate) -> dict[str, Any]:
        draft = db.create_draft(
            kind=body.kind,
            target_id=body.target_id,
            target_label=body.target_label,
            text=body.text,
            media_url=body.media_url,
            media_type=body.media_type,
            source=body.source,
            metadata=body.metadata,
        )
        db.log_activity("draft", f"Created pending draft #{draft['id']} ({body.kind}).")
        await ha_events.fire(
            "instagram_studio_draft_created",
            {
                "draft_id": draft["id"],
                "kind": draft["kind"],
                "target_id": draft["target_id"],
                "target_label": draft["target_label"],
                "text": draft["text"],
                "media_url": draft["media_url"],
                "source": draft["source"],
            },
        )
        return draft

    @app.patch("/api/drafts/{draft_id}")
    async def patch_draft(draft_id: int, body: DraftPatch) -> dict[str, Any]:
        updated = db.update_draft(
            draft_id, text=body.text, media_url=body.media_url, media_type=body.media_type
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Draft not found")
        return updated

    @app.post("/api/drafts/{draft_id}/approve")
    async def approve_draft(draft_id: int) -> dict[str, Any]:
        draft = db.get_draft(draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        if draft["status"] == "sent":
            return draft
        return await _execute_draft(draft)

    @app.post("/api/drafts/{draft_id}/reject")
    async def reject_draft(draft_id: int) -> dict[str, Any]:
        draft = db.get_draft(draft_id)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        updated = db.update_draft(draft_id, status="rejected")
        db.log_activity("draft", f"Draft #{draft_id} rejected.")
        await ha_events.fire(
            "instagram_studio_draft_updated",
            {"draft_id": draft_id, "kind": draft["kind"], "status": "rejected"},
        )
        return updated or draft

    @app.delete("/api/drafts/{draft_id}")
    async def delete_draft(draft_id: int) -> dict[str, bool]:
        if not db.delete_draft(draft_id):
            raise HTTPException(status_code=404, detail="Draft not found")
        return {"deleted": True}

    # -- Media Staging for Local Uploads --

    @app.post("/api/media/upload")
    async def upload_media(file: UploadFile = File(...)) -> dict[str, Any]:
        token = secrets.token_urlsafe(18)
        safe_name = Path(file.filename or "upload.jpg").name.replace(" ", "_")
        dest = cfg.media_dir / f"{token}_{safe_name}"
        content = await file.read()
        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File exceeds 50 MB limit")
        dest.write_bytes(content)
        content_type = file.content_type or mimetypes.guess_type(safe_name)[0] or "application/octet-stream"
        record = db.add_staged_media(
            token=token,
            filename=safe_name,
            content_type=content_type,
            file_path=str(dest),
        )
        public_url = _public_base_url()
        rel_path = f"/public/media/{token}/{safe_name}"
        return {
            "token": token,
            "filename": safe_name,
            "content_type": content_type,
            "relative_url": rel_path,
            "public_url": f"{public_url}{rel_path}" if public_url else rel_path,
            "expires_at": record["expires_at"],
        }

    @app.post("/api/media/render-card")
    async def render_card_endpoint(body: StoryCardRequest) -> dict[str, Any]:
        token = secrets.token_urlsafe(18)
        filename = f"story_{token[:8]}.jpg"
        dest = cfg.media_dir / f"{token}_{filename}"
        footer = body.footer.strip()
        if not footer:
            uname = db.get_setting("ig_username")
            footer = f"@{uname}" if uname else ""
        render_story_card(
            title=body.title,
            body=body.body,
            subtitle=body.subtitle,
            footer=footer,
            theme=body.theme,
            output_path=dest,
        )
        record = db.add_staged_media(
            token=token,
            filename=filename,
            content_type="image/jpeg",
            file_path=str(dest),
        )
        public_url = _public_base_url()
        rel_path = f"/public/media/{token}/{filename}"
        full_url = f"{public_url}{rel_path}" if public_url else rel_path

        result: dict[str, Any] = {
            "token": token,
            "filename": filename,
            "relative_url": rel_path,
            "public_url": full_url,
            "expires_at": record["expires_at"],
        }
        if body.publish_now:
            draft = db.create_draft(
                kind="post",
                text=f"{body.title}\n{body.body}".strip(),
                media_url=full_url,
                media_type="STORIES",
                source="story_card",
            )
            published = await _execute_draft(draft)
            result["published"] = published
        return result

    @app.get("/public/media/{token}/{filename}")
    async def serve_staged_media(token: str, filename: str) -> FileResponse:
        rec = db.get_staged_media(token)
        if not rec or rec["filename"] != filename:
            raise HTTPException(status_code=404, detail="Media not found")
        if datetime.now(timezone.utc) > datetime.fromisoformat(rec["expires_at"]):
            raise HTTPException(status_code=410, detail="Staged media expired")
        path = Path(rec["file_path"])
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Media file missing")
        return FileResponse(path, media_type=rec["content_type"], filename=filename)

    # -- Activity Logs --

    @app.get("/api/logs")
    async def get_logs(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        return {"items": db.list_logs(limit=limit)}

    # -- Built-in MCP Server (/mcp) --

    async def _mcp_call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "instagram_get_status":
            return _build_status()
        if name == "instagram_list_dms":
            return {
                "items": db.list_dms(
                    limit=int(args.get("limit", 20)), status=args.get("status")
                )
            }
        if name == "instagram_list_comments":
            return {
                "items": db.list_comments(
                    limit=int(args.get("limit", 20)), status=args.get("status")
                )
            }
        if name == "instagram_list_drafts":
            return {
                "items": db.list_drafts(
                    status=args.get("status"), limit=int(args.get("limit", 20))
                )
            }
        if name == "instagram_create_dm_draft":
            return await create_draft(
                DraftCreate(
                    kind="dm",
                    target_id=str(args["recipient_id"]),
                    target_label=str(args.get("recipient_label") or args["recipient_id"]),
                    text=str(args["text"]),
                    source="mcp",
                )
            )
        if name == "instagram_create_comment_reply_draft":
            return await create_draft(
                DraftCreate(
                    kind="comment_reply",
                    target_id=str(args["comment_id"]),
                    target_label=str(args.get("author_label") or args["comment_id"]),
                    text=str(args["text"]),
                    source="mcp",
                )
            )
        if name == "instagram_create_post_draft":
            return await create_draft(
                DraftCreate(
                    kind="post",
                    text=str(args.get("caption", "")),
                    media_url=str(args["media_url"]),
                    media_type=str(args.get("media_type", "IMAGE")).upper(),
                    source="mcp",
                )
            )
        if name == "instagram_publish_story_card":
            publish_now = bool(args.get("publish_now", False))
            card = await render_card_endpoint(
                StoryCardRequest(
                    title=str(args["title"]),
                    body=str(args["body"]),
                    subtitle=str(args.get("subtitle", "")),
                    footer=str(args.get("footer", "")),
                    theme=str(args.get("theme", "cosmic")).lower(),
                    publish_now=publish_now,
                )
            )
            if not publish_now:
                draft = await create_draft(
                    DraftCreate(
                        kind="post",
                        text=f"{args['title']}\n{args['body']}".strip(),
                        media_url=card["public_url"],
                        media_type="STORIES",
                        source="mcp",
                    )
                )
                card["draft"] = draft
            return card
        if name == "instagram_approve_draft":
            return await approve_draft(int(args["draft_id"]))
        if name == "instagram_reject_draft":
            return await reject_draft(int(args["draft_id"]))
        raise ValueError(f"Unknown MCP tool: {name}")

    app.include_router(create_mcp_router(_mcp_call_tool))

    # -- Static Ingress SPA --

    if cfg.static_dir.is_dir():
        assets_dir = cfg.static_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            candidate = cfg.static_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            index_file = cfg.static_dir / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)
            return HTMLResponse("<h1>Instagram Bridge Studio</h1><p>UI not built yet.</p>")

    return app


app = create_app()
