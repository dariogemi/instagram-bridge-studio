# Instagram Bridge Studio for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Español:** Ver [README.es.md](README.es.md)

A self-hosted **Home Assistant App (Add-on) + HACS Custom Integration** that connects your **Instagram Professional (Creator/Business)** account via Meta's official **Instagram API with Instagram Login** — built specifically for **AI-assisted workflows with Human-in-the-Loop approval**.

## Features

- **Official Meta API (`graph.instagram.com`)**: No unofficial scraping or ban risk. Supports automatic 60-day token refresh.
- **Real-Time Webhooks**: Receives **DMs**, **Comments**, and **Mentions** directly into SQLite and emits native Home Assistant events (`instagram_studio_dm_received`, `instagram_studio_comment_received`, `instagram_studio_mention_received`).
- **Human-in-the-Loop Approval Queue**: Your AI (`FreeLLMAPI`, `OpenRouter`, `DeepSeek`, `OpenAI`, `Gemini`, `OpenCode`) drafts replies or posts into a pending queue; nothing is sent or published until you approve via **Telegram**, **WhatsApp**, or the **Ingress Studio UI**.
- **Media Staging**: Upload local photos/videos or camera snapshots and get temporary signed HTTPS URLs ready for Meta's publishing API (`IMAGE` & `REELS`).
- **Built-in MCP Server (`/mcp`)**: Streamable HTTP JSON-RPC MCP endpoint ready for Home Assistant's MCP integration or OpenCode.
- **Ingress Web UI**: Manage OAuth setup, inbox, approval queue, publishing, and logs right inside the Home Assistant sidebar.
- **HACS Integration + Blueprint**: Exposes sensors (`followers`, `unread_dms`, `unread_comments`, `pending_drafts`, `token_days_remaining`), `connected` binary sensor, Assist-ready services, and a ready-to-use Telegram approval Blueprint.

## Installation

### 1. Install the Home Assistant App (Add-on)
1. In Home Assistant, go to **Settings → Apps → App Store → Repositories**.
2. Add `https://github.com/dariogemi/instagram-bridge-studio`.
3. Install and start **Instagram Bridge Studio**, then open **Instagram Studio** in the sidebar.

### 2. Install the HACS Custom Integration
1. In **HACS → Integrations → Custom repositories**, add `https://github.com/dariogemi/instagram-bridge-studio` (Category: **Integration**).
2. Download **Instagram Bridge Studio** and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → Instagram Bridge Studio** (default URL: `http://local-instagram-bridge:8785`).

See [instagram_bridge/DOCS.md](instagram_bridge/DOCS.md) for the 5-minute Meta Developer App setup.
