"""Unit & integration tests for Instagram Bridge Studio backend."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.config import AppConfig
from app.main import create_app
from app.meta_client import MetaInstagramClient


class FakeMetaClient(MetaInstagramClient):
    """In-memory mock of MetaInstagramClient for deterministic tests."""

    def __init__(self) -> None:
        super().__init__()
        self.sent_dms: list[dict[str, Any]] = []
        self.comment_replies: list[dict[str, Any]] = []
        self.published: list[dict[str, Any]] = []

    async def get_profile(self, access_token: str, ig_user_id: str = "") -> dict[str, Any]:
        return {
            "id": "17841400000000001",
            "user_id": "17841400000000001",
            "username": "dariogemioficial",
            "account_type": "BUSINESS",
            "followers_count": 250,
            "follows_count": 120,
            "media_count": 42,
        }

    async def get_user_profile(
        self, access_token: str, user_id: str
    ) -> dict[str, Any]:
        return {"id": user_id, "name": "Laura Perez", "username": "lauraperez"}

    async def send_dm(
        self,
        *,
        access_token: str,
        ig_user_id: str,
        recipient_id: str,
        text: str,
    ) -> dict[str, Any]:
        self.sent_dms.append({"recipient_id": recipient_id, "text": text})
        return {"message_id": "m_sent_123"}

    async def reply_comment(
        self,
        *,
        access_token: str,
        comment_id: str,
        text: str,
    ) -> dict[str, Any]:
        self.comment_replies.append({"comment_id": comment_id, "text": text})
        return {"id": "c_reply_456"}

    async def publish_media(
        self,
        *,
        access_token: str,
        ig_user_id: str,
        media_url: str,
        caption: str = "",
        media_type: str = "IMAGE",
    ) -> dict[str, Any]:
        self.published.append(
            {"media_url": media_url, "caption": caption, "media_type": media_type}
        )
        return {"creation_id": "cr_789", "id": "ig_post_999"}


def _make_client(tmp_path: Path, api_key: str = "") -> tuple[TestClient, FakeMetaClient]:
    cfg = AppConfig(
        data_dir=tmp_path,
        media_dir=tmp_path / "media",
        db_path=tmp_path / "test.db",
        static_dir=tmp_path / "static_missing",
        port=8785,
        log_level="info",
        public_base_url="https://example.duckdns.org:8785",
        api_key=api_key,
        auto_refresh_days_threshold=15,
        retention_days=30,
        supervisor_token="",
        ha_core_url="",
    )
    cfg.media_dir.mkdir(parents=True, exist_ok=True)
    fake_meta = FakeMetaClient()
    app = create_app(config=cfg, meta_client=fake_meta)
    return TestClient(app), fake_meta


def test_health_settings_and_profile_sync(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        assert client.get("/api/health").json()["status"] == "ok"
        res = client.put(
            "/api/settings",
            json={
                "meta_app_id": "999999",
                "meta_app_secret": "supersecret",
                "access_token": "IGAA_TEST_TOKEN",
                "webhook_verify_token": "verify_123",
            },
        )
        assert res.status_code == 200
        assert res.json()["meta_app_secret_configured"] is True

        prof = client.post("/api/profile/sync")
        assert prof.status_code == 200
        assert prof.json()["username"] == "dariogemioficial"

        st = client.get("/api/status").json()
        assert st["connected"] is True
        assert st["followers_count"] == 250


def test_webhook_verification_and_signed_events(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path)
    with client:
        client.put(
            "/api/settings",
            json={
                "meta_app_secret": "secret_key",
                "webhook_verify_token": "tok_abc",
                "access_token": "EAA_TEST",
            },
        )
        # Challenge OK
        r = client.get(
            "/webhook/instagram",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "tok_abc",
                "hub.challenge": "CHALLENGE_OK",
            },
        )
        assert r.status_code == 200
        assert r.text == "CHALLENGE_OK"

        # Signed DM + comment event
        payload = {
            "object": "instagram",
            "entry": [
                {
                    "messaging": [
                        {
                            "sender": {"id": "user_42"},
                            "recipient": {"id": "17841400000000001"},
                            "message": {"mid": "mid_1", "text": "Hola Dario!"},
                        }
                    ],
                    "changes": [
                        {
                            "field": "comments",
                            "value": {
                                "id": "cmt_1",
                                "text": "Excelente post!",
                                "from": {"id": "u_9", "username": "fan_ig"},
                                "media": {"id": "media_1"},
                            },
                        }
                    ],
                }
            ],
        }
        raw = json.dumps(payload).encode("utf-8")
        sig = "sha256=" + hmac.new(b"secret_key", raw, hashlib.sha256).hexdigest()

        # Bad signature rejected
        bad = client.post(
            "/webhook/instagram",
            content=raw,
            headers={"X-Hub-Signature-256": "sha256=deadbeef"},
        )
        assert bad.status_code == 403

        # Valid signature accepted
        ok = client.post(
            "/webhook/instagram",
            content=raw,
            headers={"X-Hub-Signature-256": sig},
        )
        assert ok.status_code == 200
        assert ok.json()["processed"] == {"dms": 1, "comments": 1, "mentions": 0}
        dms = client.get("/api/dms").json()["items"]
        assert len(dms) == 1
        assert dms[0]["sender_username"] == "Laura Perez (@lauraperez)"
        assert len(client.get("/api/comments").json()["items"]) == 1


def test_draft_approval_and_mcp_tools(tmp_path: Path) -> None:
    client, fake_meta = _make_client(tmp_path)
    with client:
        client.put("/api/settings", json={"access_token": "TOK", "ig_user_id": "17841400000000001"})

        # MCP initialize & tools/list
        init = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        assert init.status_code == 200
        tools = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).json()
        tool_names = [t["name"] for t in tools["result"]["tools"]]
        assert "instagram_create_dm_draft" in tool_names

        # Create DM draft via MCP
        created = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "instagram_create_dm_draft",
                    "arguments": {
                        "recipient_id": "user_42",
                        "recipient_label": "@fan",
                        "text": "¡Gracias por escribir!",
                    },
                },
            },
        )
        assert created.status_code == 200
        draft_data = json.loads(created.json()["result"]["content"][0]["text"])
        draft_id = draft_data["id"]
        assert draft_data["status"] == "pending"

        # Approve draft -> calls FakeMetaClient.send_dm
        approved = client.post(f"/api/drafts/{draft_id}/approve")
        assert approved.status_code == 200
        assert approved.json()["status"] == "sent"
        assert len(fake_meta.sent_dms) == 1
        assert fake_meta.sent_dms[0]["text"] == "¡Gracias por escribir!"


def test_media_upload_and_api_key_guard(tmp_path: Path) -> None:
    client, _ = _make_client(tmp_path, api_key="my_secret_key")
    with client:
        assert client.get("/api/status").status_code == 401
        assert client.get("/api/status", headers={"X-API-Key": "my_secret_key"}).status_code == 200
        assert client.get("/api/status", headers={"X-Ingress-Path": "/api/hassio_ingress/xyz"}).status_code == 200

        up = client.post(
            "/api/media/upload",
            headers={"X-API-Key": "my_secret_key"},
            files={"file": ("photo.jpg", b"\xff\xd8\xff\xe0test", "image/jpeg")},
        )
        assert up.status_code == 200
        rel_url = up.json()["relative_url"]
        fetched = client.get(rel_url)
        assert fetched.status_code == 200
        assert fetched.content == b"\xff\xd8\xff\xe0test"


def test_render_story_card_and_publish(tmp_path: Path) -> None:
    client, fake_meta = _make_client(tmp_path)
    with client:
        client.put("/api/settings", json={"access_token": "EAA_TEST", "ig_user_id": "17841400373860721"})
        res = client.post(
            "/api/media/render-card",
            json={
                "title": "Horoscopo de Tauro",
                "body": "Dia ideal para avanzar con proyectos creativos.",
                "subtitle": "HOROSCOPO DEL DIA",
                "theme": "cosmic",
                "publish_now": True,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["published"]["status"] == "sent"
        assert len(fake_meta.published) == 1
        assert fake_meta.published[0]["media_type"] == "STORIES"
        img_resp = client.get(data["relative_url"])
        assert img_resp.status_code == 200
        assert img_resp.content[:2] == b"\xff\xd8"
