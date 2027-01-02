# Changelog

## 0.1.4

- Added automatic local `/config/` and `/share/` media staging with transparent PNG/WebP-to-JPEG (95% quality) conversion when publishing Instagram Stories, Posts, or Reels — enabling direct publishing of high-res graphics (e.g. Astralis Studio 9:16 editorial Stories) straight from `/config/www/...`.

## 0.1.3

- Automatically resolve numeric Instagram sender IDs (IGSIDs) to real display name & `@username` via Meta Graph API with local SQLite caching (`ig_users`), including automatic backfill for existing DMs in Inbox and `sender_username` in HA `instagram_studio_dm_received` events.

## 0.1.2

- Added native **Instagram Stories (`STORIES`)** publishing support across Meta client, Ingress UI, HACS services, and MCP tools.
- Added built-in **1080x1920 (9:16) Story Card Renderer** (`POST /api/media/render-card`, `instagram_studio.publish_story_card`, and MCP `instagram_publish_story_card`) with 4 visual themes (`cosmic`, `sunset`, `emerald`, `obsidian`).

## 0.1.1

- Added full support for Meta's **Unified Login System User Access Tokens (`EAA...`)** via `graph.facebook.com/v22.0` alongside `IGAA...` tokens (`graph.instagram.com/v22.0`).
- Added **Instagram Account ID (`ig_user_id`)** field in Ingress Studio settings UI and auto-discovery fallback via `/me/accounts`.
- Skipped unnecessary refresh attempts on non-expiring System User tokens.

## 0.1.0

- Initial release of **Instagram Bridge Studio** (Home Assistant App/Add-on + HACS Custom Integration).
- Official **Instagram API with Instagram Login** (`graph.instagram.com/v22.0`) OAuth & automatic 60-day token refresh.
- Real-time Meta Webhook receiver (`messages`, `comments`, `mentions`) with `X-Hub-Signature-256` verification and Home Assistant event bus emission.
- Human-in-the-Loop AI Draft Approval Queue (`dm`, `comment_reply`, `post`).
- Local media staging endpoint (`/api/media/upload` -> `/public/media/{token}/{filename}`) for publishing images & reels.
- Built-in Streamable HTTP JSON-RPC MCP server (`/mcp`).
- React + Tailwind Ingress Studio UI and Telegram AI approval Blueprint.
