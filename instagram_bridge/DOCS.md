# Instagram Bridge Studio — Setup Guide

## Requirements

- An Instagram **Professional** account (**Creator** or **Business**).
- A public HTTPS URL pointing to this Add-on (e.g., DuckDNS + NGINX Proxy Manager / NGINX SSL Proxy) so Meta can deliver webhooks and complete OAuth.

## 1. Create a Free Meta Developer App (5 minutes)

1. Go to [developers.facebook.com](https://developers.facebook.com) and click **My Apps → Create App**.
2. Choose **Other → Business** (or the **Instagram** use case directly).
3. Add the **Instagram** product (**Instagram API with Instagram Login** — no Facebook Page required).
4. Under **App Roles → Roles**, add your Instagram account as an **Instagram Tester** (and accept the invite in Instagram Settings → Website Permissions → Apps and Websites → Tester Invites).
   - *Tip:* In Development Mode, your own tester account works 100% with DMs, comments, mentions, and publishing without needing Meta App Review.

## 2. Configure Instagram Bridge Studio

1. Open **Instagram Studio** in the Home Assistant sidebar (Ingress).
2. In **Resumen y Conexión**, fill in:
   - **Public HTTPS URL** (e.g., `https://your-domain.duckdns.org:8785` or your NGINX proxy path)
   - **Meta App ID** and **Meta App Secret** (from *Instagram → API setup with Instagram login*)
3. Copy the **OAuth Redirect URI** and paste it into Meta Dashboard → *Business login settings → Valid OAuth Redirect URIs*.
4. Click **Guardar configuración**, then **Conectar con Instagram (OAuth)**.

## 3. Enable Real-Time Webhooks (DMs, Comments & Mentions)

### Routing through NGINX Home Assistant SSL Proxy (No extra router port!)

If you already use the official **NGINX Home Assistant SSL Proxy** add-on with DuckDNS, enable `customize.active: true` in NGINX options and create `/share/nginx_proxy_default_ig_bridge.conf`:

```nginx
location = /webhook/instagram {
    proxy_pass http://<ADDON_HOSTNAME>:8785/webhook/instagram;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location = /api/oauth/callback {
    proxy_pass http://<ADDON_HOSTNAME>:8785/api/oauth/callback;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location /public/media/ {
    proxy_pass http://<ADDON_HOSTNAME>:8785/public/media/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Replace `<ADDON_HOSTNAME>` with the Add-on's hostname shown on its Info page in Home Assistant (e.g. `<repo_hash>-instagram-bridge`), then restart NGINX.

1. In Meta Dashboard → *Instagram → Webhooks*, paste:
   - **Callback URL**: the Webhook URL shown in Instagram Studio (`https://.../webhook/instagram`)
   - **Verify Token**: the Webhook Verify Token shown in Instagram Studio
2. Subscribe to fields: `messages`, `comments`, `mentions`.

## 4. Connect AI Agents & HACS Integration

- **HACS Integration**: Add this repository in HACS → install **Instagram Bridge Studio** → add the integration pointing to `http://local-instagram-bridge:8785`.
- **MCP Endpoint**: Point Home Assistant's native **MCP** integration or **OpenCode** to `http://local-instagram-bridge:8785/mcp`.
- **Telegram Approval Blueprint**: Import `blueprints/automation/instagram_studio/ai_draft_approval.yaml` to get AI-drafted replies with `[✅ Aprobar]` / `[❌ Rechazar]` buttons on Telegram.
