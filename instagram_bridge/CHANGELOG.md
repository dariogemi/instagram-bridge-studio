# Changelog

## 0.1.0

- Initial release of **Instagram Bridge Studio** (Home Assistant App/Add-on + HACS Custom Integration).
- Official **Instagram API with Instagram Login** (`graph.instagram.com/v22.0`) OAuth & automatic 60-day token refresh.
- Real-time Meta Webhook receiver (`messages`, `comments`, `mentions`) with `X-Hub-Signature-256` verification and Home Assistant event bus emission.
- Human-in-the-Loop AI Draft Approval Queue (`dm`, `comment_reply`, `post`).
- Local media staging endpoint (`/api/media/upload` -> `/public/media/{token}/{filename}`) for publishing images & reels.
- Built-in Streamable HTTP JSON-RPC MCP server (`/mcp`).
- React + Tailwind Ingress Studio UI and Telegram AI approval Blueprint.
