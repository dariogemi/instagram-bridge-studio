"""SQLite persistence layer for Instagram Bridge Studio."""

from __future__ import annotations

import json
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite repository with WAL mode."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA foreign_keys=ON;")
            self._init_schema()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS dm_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                sender_id TEXT NOT NULL,
                sender_username TEXT DEFAULT '',
                recipient_id TEXT DEFAULT '',
                direction TEXT NOT NULL DEFAULT 'inbound',
                text TEXT NOT NULL DEFAULT '',
                media_url TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'unread',
                raw_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                media_id TEXT DEFAULT '',
                parent_id TEXT DEFAULT '',
                author_id TEXT DEFAULT '',
                author_username TEXT DEFAULT '',
                kind TEXT NOT NULL DEFAULT 'comment',
                text TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'unread',
                raw_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                target_id TEXT DEFAULT '',
                target_label TEXT DEFAULT '',
                text TEXT NOT NULL DEFAULT '',
                media_url TEXT DEFAULT '',
                media_type TEXT DEFAULT 'IMAGE',
                source TEXT NOT NULL DEFAULT 'ai',
                status TEXT NOT NULL DEFAULT 'pending',
                external_result_id TEXT DEFAULT '',
                error_message TEXT DEFAULT '',
                metadata_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS staged_media (
                token TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                content_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL DEFAULT 'info',
                category TEXT NOT NULL DEFAULT 'system',
                message TEXT NOT NULL,
                details_json TEXT DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ig_users (
                user_id TEXT PRIMARY KEY,
                username TEXT DEFAULT '',
                name TEXT DEFAULT '',
                profile_pic TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );
            """
        )
        self._conn.commit()
        if not self.get_setting("webhook_verify_token"):
            self.set_setting("webhook_verify_token", f"igstudio_{secrets.token_hex(12)}")

    # -- Settings --

    def get_setting(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self._conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, now),
            )
            self._conn.commit()

    def get_all_settings(self) -> dict[str, str]:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
            return {str(r["key"]): str(r["value"]) for r in rows}

    # -- Cached Instagram User Profiles (IGSID -> @username / name) --

    def get_cached_user(self, user_id: str) -> dict[str, str] | None:
        if not user_id:
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT user_id, username, name, profile_pic FROM ig_users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    def upsert_cached_user(
        self,
        *,
        user_id: str,
        username: str = "",
        name: str = "",
        profile_pic: str = "",
    ) -> dict[str, str]:
        now = utc_now_iso()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO ig_users (user_id, username, name, profile_pic, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = COALESCE(NULLIF(excluded.username, ''), ig_users.username),
                    name = COALESCE(NULLIF(excluded.name, ''), ig_users.name),
                    profile_pic = COALESCE(NULLIF(excluded.profile_pic, ''), ig_users.profile_pic),
                    updated_at = excluded.updated_at
                """,
                (user_id, username, name, profile_pic, now),
            )
            if username or name:
                label = f"{name} (@{username})" if (name and username) else (f"@{username}" if username else name)
                self._conn.execute(
                    "UPDATE dm_messages SET sender_username = ? WHERE sender_id = ? AND (sender_username = '' OR sender_username = sender_id)",
                    (label, user_id),
                )
                self._conn.execute(
                    "UPDATE comments SET author_username = ? WHERE author_id = ? AND (author_username = '' OR author_username = author_id)",
                    (username or name, user_id),
                )
            self._conn.commit()
            return self.get_cached_user(user_id) or {"user_id": user_id, "username": username, "name": name, "profile_pic": profile_pic}

    # -- DMs --

    def add_dm(
        self,
        *,
        external_id: str | None,
        sender_id: str,
        sender_username: str = "",
        recipient_id: str = "",
        direction: str = "inbound",
        text: str = "",
        media_url: str = "",
        status: str = "unread",
        raw_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        ext_id = external_id or f"local_dm_{secrets.token_hex(8)}"
        with self._lock:
            existing = self._conn.execute(
                "SELECT * FROM dm_messages WHERE external_id = ?", (ext_id,)
            ).fetchone()
            if existing:
                return dict(existing)
            cur = self._conn.execute(
                """
                INSERT INTO dm_messages
                (external_id, sender_id, sender_username, recipient_id, direction, text, media_url, status, raw_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ext_id,
                    sender_id,
                    sender_username,
                    recipient_id,
                    direction,
                    text,
                    media_url,
                    status,
                    json.dumps(raw_payload or {}, ensure_ascii=False),
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM dm_messages WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def list_dms(self, limit: int = 50, status: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            if status:
                rows = self._conn.execute(
                    "SELECT * FROM dm_messages WHERE status = ? ORDER BY id DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM dm_messages ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    def mark_dm_status(self, dm_id: int, status: str) -> dict[str, Any] | None:
        with self._lock:
            self._conn.execute(
                "UPDATE dm_messages SET status = ? WHERE id = ?", (status, dm_id)
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM dm_messages WHERE id = ?", (dm_id,)
            ).fetchone()
            return dict(row) if row else None

    # -- Comments & Mentions --

    def add_comment(
        self,
        *,
        external_id: str | None,
        media_id: str = "",
        parent_id: str = "",
        author_id: str = "",
        author_username: str = "",
        kind: str = "comment",
        text: str = "",
        status: str = "unread",
        raw_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        ext_id = external_id or f"local_cmt_{secrets.token_hex(8)}"
        with self._lock:
            existing = self._conn.execute(
                "SELECT * FROM comments WHERE external_id = ?", (ext_id,)
            ).fetchone()
            if existing:
                return dict(existing)
            cur = self._conn.execute(
                """
                INSERT INTO comments
                (external_id, media_id, parent_id, author_id, author_username, kind, text, status, raw_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ext_id,
                    media_id,
                    parent_id,
                    author_id,
                    author_username,
                    kind,
                    text,
                    status,
                    json.dumps(raw_payload or {}, ensure_ascii=False),
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def list_comments(
        self, limit: int = 50, status: str | None = None, kind: str | None = None
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status:
            clauses.append("status = ?")
            params.append(status)
        if kind:
            clauses.append("kind = ?")
            params.append(kind)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT * FROM comments {where} ORDER BY id DESC LIMIT ?",
                tuple(params),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_comment_status(self, comment_id: int, status: str) -> dict[str, Any] | None:
        with self._lock:
            self._conn.execute(
                "UPDATE comments SET status = ? WHERE id = ?", (status, comment_id)
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM comments WHERE id = ?", (comment_id,)
            ).fetchone()
            return dict(row) if row else None

    # -- Drafts (Human-in-the-Loop Approval Queue) --

    def create_draft(
        self,
        *,
        kind: str,
        target_id: str = "",
        target_label: str = "",
        text: str = "",
        media_url: str = "",
        media_type: str = "IMAGE",
        source: str = "ai",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock:
            cur = self._conn.execute(
                """
                INSERT INTO drafts
                (kind, target_id, target_label, text, media_url, media_type, source, status, metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?)
                """,
                (
                    kind,
                    target_id,
                    target_label,
                    text,
                    media_url,
                    media_type,
                    source,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM drafts WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_draft(self, draft_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM drafts WHERE id = ?", (draft_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_drafts(self, status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            if status:
                rows = self._conn.execute(
                    "SELECT * FROM drafts WHERE status = ? ORDER BY id DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM drafts ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]

    def update_draft(
        self,
        draft_id: int,
        *,
        text: str | None = None,
        media_url: str | None = None,
        media_type: str | None = None,
        status: str | None = None,
        external_result_id: str | None = None,
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        fields: list[str] = []
        values: list[Any] = []
        if text is not None:
            fields.append("text = ?")
            values.append(text)
        if media_url is not None:
            fields.append("media_url = ?")
            values.append(media_url)
        if media_type is not None:
            fields.append("media_type = ?")
            values.append(media_type)
        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if external_result_id is not None:
            fields.append("external_result_id = ?")
            values.append(external_result_id)
        if error_message is not None:
            fields.append("error_message = ?")
            values.append(error_message)
        if not fields:
            return self.get_draft(draft_id)
        fields.append("updated_at = ?")
        values.append(utc_now_iso())
        values.append(draft_id)
        with self._lock:
            self._conn.execute(
                f"UPDATE drafts SET {', '.join(fields)} WHERE id = ?",
                tuple(values),
            )
            self._conn.commit()
            return self.get_draft(draft_id)

    def delete_draft(self, draft_id: int) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM drafts WHERE id = ?", (draft_id,))
            self._conn.commit()
            return cur.rowcount > 0

    # -- Media Staging --

    def add_staged_media(
        self,
        *,
        token: str,
        filename: str,
        content_type: str,
        file_path: str,
        ttl_hours: int = 24,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=ttl_hours)
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO staged_media (token, filename, content_type, file_path, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (token, filename, content_type, file_path, expires.isoformat(), now.isoformat()),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM staged_media WHERE token = ?", (token,)
            ).fetchone()
            return dict(row)

    def get_staged_media(self, token: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM staged_media WHERE token = ?", (token,)
            ).fetchone()
            return dict(row) if row else None

    # -- Activity Logs --

    def log_activity(
        self,
        category: str,
        message: str,
        *,
        level: str = "info",
        details: dict[str, Any] | None = None,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO activity_logs (level, category, message, details_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    level,
                    category,
                    message,
                    json.dumps(details or {}, ensure_ascii=False),
                    utc_now_iso(),
                ),
            )
            self._conn.commit()

    def list_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # -- Counters / Summary --

    def get_counts(self) -> dict[str, int]:
        with self._lock:
            unread_dms = self._conn.execute(
                "SELECT COUNT(*) FROM dm_messages WHERE status = 'unread' AND direction = 'inbound'"
            ).fetchone()[0]
            unread_comments = self._conn.execute(
                "SELECT COUNT(*) FROM comments WHERE status = 'unread'"
            ).fetchone()[0]
            pending_drafts = self._conn.execute(
                "SELECT COUNT(*) FROM drafts WHERE status = 'pending'"
            ).fetchone()[0]
            total_dms = self._conn.execute("SELECT COUNT(*) FROM dm_messages").fetchone()[0]
            total_comments = self._conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0]
            return {
                "unread_dms": int(unread_dms),
                "unread_comments": int(unread_comments),
                "pending_drafts": int(pending_drafts),
                "total_dms": int(total_dms),
                "total_comments": int(total_comments),
            }
