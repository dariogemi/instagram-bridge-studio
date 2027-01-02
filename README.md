<p align="center">
  <img src="instagram_bridge/logo.png" alt="Instagram Bridge Studio Logo" width="140" />
</p>

<h1 align="center">Instagram Bridge Studio for Home Assistant</h1>

<p align="center">
  <a href="https://github.com/dariogemi/instagram-bridge-studio/releases"><img src="https://img.shields.io/github/v/release/dariogemi/instagram-bridge-studio?style=flat-square" alt="Release" /></a>
  <a href="https://github.com/dariogemi/instagram-bridge-studio/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/dariogemi/instagram-bridge-studio/ci.yml?label=CI&style=flat-square" alt="CI" /></a>
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=flat-square" alt="HACS Custom" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square" alt="License: MIT" /></a>
</p>

<p align="center">
  <strong>Self-hosted Home Assistant App (Add-on) + HACS Custom Integration</strong> that connects your <strong>Instagram Professional (Creator/Business)</strong> account via Meta's official API — built for <strong>AI assistants with Human-in-the-Loop approval</strong>.
</p>

<p align="center">
  🇪🇸 <strong>Español:</strong> Ver <a href="README.es.md">README.es.md</a> · 📖 <strong>Full Meta + NGINX Setup:</strong> <a href="instagram_bridge/DOCS.md">DOCS.md</a>
</p>

---

## Why Instagram Bridge Studio?

Until now, Home Assistant only had basic follower-counter scrapers for Instagram. **Instagram Bridge Studio** gives you a complete, lightweight, official-API bridge (zero unofficial scraping, zero ban risk) running directly on your Home Assistant instance:

| Capability | Details |
| --- | --- |
| **Official Meta API (`v22.0`)** | Supports both **Meta Unified Login System User tokens (`EAA...`, never expire)** via `graph.facebook.com` and **Instagram Login tokens (`IGAA...`)** via `graph.instagram.com` with automatic 60-day refresh. |
| **Real-Time Webhooks + `@username` Resolution** | Receives **DMs**, **Comments**, and **Mentions** with `X-Hub-Signature-256` verification, automatically resolves numeric Instagram sender IDs (IGSIDs) to real display names & `@usernames` (cached in SQLite with automatic backfill), and fires native Home Assistant events. |
| **Human-in-the-Loop Approval Queue** | Your LLMs (`OpenAI`, `Gemini`, `DeepSeek`, `OpenRouter`, `FreeLLMAPI`, `OpenCode`) create pending drafts — **nothing is sent or published** until you approve via **Telegram**, **WhatsApp Bridge Studio**, or the **Ingress Studio UI**. |
| **Local Media Staging & PNG→JPEG Conversion** | Upload local files or pass `/config/www/...` / `/share/...` paths directly when publishing **Posts (`IMAGE`)**, **Reels (`REELS`)**, or **Stories (`STORIES`)** — PNG/WebP graphics are automatically converted to high-quality 95% JPEG and served over temporary signed HTTPS URLs. |
| **Built-in 9:16 Story Card Renderer** | Render 1080×1920 vertical Story cards (`cosmic`, `sunset`, `emerald`, `obsidian` themes) from text via REST API, HACS service (`publish_story_card`), or MCP tool (`instagram_publish_story_card`). |
| **Built-in MCP Server (`/mcp`)** | Streamable HTTP JSON-RPC 2.0 endpoint exposing 10 Instagram tools directly to AI agents (compatible with Home Assistant's native **Model Context Protocol Client** integration). |
| **Ingress Web UI** | Dark glassmorphic studio right inside your Home Assistant sidebar: Setup wizard, Inbox, Approval Queue, Publisher, and Activity/MCP logs. |
| **HACS Integration + Blueprint** | Native HA sensors, connectivity binary sensor, 12 Assist-ready services, and a ready-to-import Telegram `[✅ Approve]` / `[❌ Reject]` Blueprint. |

---

## Quick Start

### 1. Install the Home Assistant App (Add-on)
1. Go to **Settings → Apps → App Store → ⋮ Repositories**.
2. Add `https://github.com/dariogemi/instagram-bridge-studio`.
3. Install **Instagram Bridge Studio**, enable **Show in sidebar**, and click **Start**.
4. Note the Add-on's internal **Hostname** on its Info tab (e.g. `5d8787e7-instagram-bridge`).

### 2. Install the HACS Custom Integration
1. Open **HACS → ⋮ Custom repositories**.
2. Add `https://github.com/dariogemi/instagram-bridge-studio` (Category: **Integration**).
3. Download **Instagram Bridge Studio** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration → Instagram Bridge Studio**.
5. Enter `http://<ADDON_HOSTNAME>:8785` (e.g. `http://5d8787e7-instagram-bridge:8785`).

### 3. Connect Your Meta App & NGINX Webhooks
Follow the tested 5-minute walkthrough in [instagram_bridge/DOCS.md](instagram_bridge/DOCS.md) covering:
- Creating your free Meta Developer App (*Manage messaging & content on Instagram*)
- Adding the 4 permissions (`instagram_business_basic`, `instagram_business_manage_messages`, `instagram_business_manage_comments`, `instagram_business_content_publish`)
- Accepting the Instagram Tester invite at `https://www.instagram.com/accounts/manage_access/` *(tip: Instagram's mobile app often hides the Tester Invites tab — use the web URL!)*
- Generating a non-expiring System User token (`EAA...`) via **Unified Login**
- Routing only `/webhook/instagram`, `/api/oauth/callback`, and `/public/media/` through **NGINX Home Assistant SSL Proxy** without opening any new router ports.

---

## Home Assistant Entities, Events & Services

### Entities (HACS Integration)
- `binary_sensor.*_connected` — Instagram API connection state
- `sensor.*_followers` — Current follower count
- `sensor.*_posts` — Published media count
- `sensor.*_unread_dms` — Unread inbound DMs
- `sensor.*_unread_comments` — Unread comments & mentions
- `sensor.*_pending_ai_drafts` — Drafts awaiting your approval
- `sensor.*_token_days_remaining` — Remaining days on expiring tokens

### Native HA Events (Real-Time Triggers)
- `instagram_studio_dm_received` (`dm_id`, `external_id`, `sender_id`, `text`, `media_url`)
- `instagram_studio_comment_received` (`comment_id`, `external_id`, `media_id`, `author_username`, `text`)
- `instagram_studio_mention_received` (`comment_id`, `external_id`, `media_id`, `text`)
- `instagram_studio_draft_created` / `instagram_studio_draft_updated`

### Services (Assist & Automation Ready)
- **Human-in-the-Loop:** `create_dm_draft`, `create_comment_reply_draft`, `create_post_draft`, `approve_draft`, `reject_draft`
- **Read Context (`SupportsResponse.ONLY`):** `list_recent_dms`, `list_recent_comments`, `list_drafts`
- **Direct Actions:** `send_dm`, `reply_comment`, `publish_post` (supports `IMAGE`, `REELS`, `STORIES`, plus direct `/config/www/...` paths with PNG→JPEG auto-conversion), `publish_story_card`, `sync_profile`

### Built-in MCP Server (`/mcp`)
Point Home Assistant's **Model Context Protocol Client (`mcp`)** integration or OpenCode to `http://<ADDON_HOSTNAME>:8785/mcp` to expose:
`instagram_get_status`, `instagram_list_dms`, `instagram_list_comments`, `instagram_list_drafts`, `instagram_create_dm_draft`, `instagram_create_comment_reply_draft`, `instagram_create_post_draft`, `instagram_publish_story_card`, `instagram_approve_draft`, `instagram_reject_draft`.

### Telegram AI Approval Blueprint
Import directly in Home Assistant (**Settings → Automations & Scenes → Blueprints → Import Blueprint**):
```text
https://raw.githubusercontent.com/dariogemi/instagram-bridge-studio/main/blueprints/automation/instagram_studio/ai_draft_approval.yaml
```

---

## License

MIT © [Dario Gemi](https://github.com/dariogemi)
