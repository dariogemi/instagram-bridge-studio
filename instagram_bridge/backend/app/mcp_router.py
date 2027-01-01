"""Built-in Streamable HTTP JSON-RPC 2.0 MCP server endpoint (/mcp) for AI agents."""

from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "instagram_get_status",
        "description": "Get Instagram Bridge Studio connection status, profile metrics (username, followers, posts), token expiration, and unread/pending counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "instagram_list_dms",
        "description": "List recent Instagram Direct Messages (DMs) received or sent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 20},
                "status": {"type": "string", "enum": ["unread", "read", "replied"]},
            },
        },
    },
    {
        "name": "instagram_list_comments",
        "description": "List recent Instagram comments and mentions received on your posts/reels.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 20},
                "status": {"type": "string", "enum": ["unread", "read", "replied"]},
            },
        },
    },
    {
        "name": "instagram_list_drafts",
        "description": "List AI/user drafts awaiting human approval or already processed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["pending", "sent", "rejected", "failed"],
                },
                "limit": {"type": "integer", "default": 20},
            },
        },
    },
    {
        "name": "instagram_create_dm_draft",
        "description": "Create a DM reply draft in the approval queue (does NOT send until the user approves).",
        "inputSchema": {
            "type": "object",
            "required": ["recipient_id", "text"],
            "properties": {
                "recipient_id": {"type": "string", "description": "Instagram sender/recipient scoped ID"},
                "recipient_label": {"type": "string", "description": "Username or display name for the human approver"},
                "text": {"type": "string", "description": "Proposed DM reply text"},
            },
        },
    },
    {
        "name": "instagram_create_comment_reply_draft",
        "description": "Create a comment reply draft in the approval queue (does NOT post until approved).",
        "inputSchema": {
            "type": "object",
            "required": ["comment_id", "text"],
            "properties": {
                "comment_id": {"type": "string", "description": "Instagram comment external ID"},
                "author_label": {"type": "string", "description": "Comment author username"},
                "text": {"type": "string", "description": "Proposed comment reply text"},
            },
        },
    },
    {
        "name": "instagram_create_post_draft",
        "description": "Create a new Instagram post, reel, or story draft with caption and public media URL in the approval queue.",
        "inputSchema": {
            "type": "object",
            "required": ["media_url"],
            "properties": {
                "caption": {"type": "string", "description": "Post caption and hashtags (ignored for STORIES)"},
                "media_url": {"type": "string", "description": "Public HTTPS URL of image or video"},
                "media_type": {"type": "string", "enum": ["IMAGE", "REELS", "STORIES"], "default": "IMAGE"},
            },
        },
    },
    {
        "name": "instagram_publish_story_card",
        "description": "Render a 1080x1920 vertical Story card image from title and body text and either publish it immediately as an Instagram Story (publish_now=true) or create a pending Story draft (publish_now=false).",
        "inputSchema": {
            "type": "object",
            "required": ["title", "body"],
            "properties": {
                "title": {"type": "string", "description": "Headline on the Story card"},
                "body": {"type": "string", "description": "Main body text on the Story card"},
                "subtitle": {"type": "string", "description": "Small uppercase label above the title (defaults to today's date)"},
                "footer": {"type": "string", "description": "Bottom signature (defaults to @username)"},
                "theme": {"type": "string", "enum": ["cosmic", "sunset", "emerald", "obsidian"], "default": "cosmic"},
                "publish_now": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "instagram_approve_draft",
        "description": "Approve and execute a pending draft by ID (only call when the user explicitly approved it).",
        "inputSchema": {
            "type": "object",
            "required": ["draft_id"],
            "properties": {"draft_id": {"type": "integer"}},
        },
    },
    {
        "name": "instagram_reject_draft",
        "description": "Reject/cancel a pending draft by ID.",
        "inputSchema": {
            "type": "object",
            "required": ["draft_id"],
            "properties": {"draft_id": {"type": "integer"}},
        },
    },
]


def create_mcp_router(
    call_tool_fn: Callable[[str, dict[str, Any]], Awaitable[dict[str, Any]]],
) -> APIRouter:
    router = APIRouter()

    @router.post("/mcp")
    async def mcp_endpoint(request: Request) -> JSONResponse:
        try:
            body = await request.json()
        except Exception:
            return JSONResponse(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
                status_code=400,
            )

        req_id = body.get("id")
        method = body.get("method", "")
        params = body.get("params") or {}

        if method == "initialize":
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": MCP_PROTOCOL_VERSION,
                        "capabilities": {"tools": {}},
                        "serverInfo": {
                            "name": "instagram-bridge-studio",
                            "version": "0.1.0",
                        },
                    },
                }
            )

        if method == "notifications/initialized":
            return JSONResponse({"jsonrpc": "2.0", "id": req_id, "result": {}})

        if method == "tools/list":
            return JSONResponse(
                {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}
            )

        if method == "tools/call":
            tool_name = str(params.get("name", ""))
            arguments = params.get("arguments") or {}
            try:
                result = await call_tool_fn(tool_name, arguments)
                return JSONResponse(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [
                                {
                                    "type": "text",
                                    "text": json.dumps(result, ensure_ascii=False, indent=2),
                                }
                            ]
                        },
                    }
                )
            except Exception as exc:
                return JSONResponse(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "isError": True,
                            "content": [{"type": "text", "text": f"Error: {exc}"}],
                        },
                    }
                )

        return JSONResponse(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        )

    return router
