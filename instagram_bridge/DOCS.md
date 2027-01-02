# Instagram Bridge Studio — Setup Guide

## Requirements

- An Instagram **Professional** account (**Creator** or **Business**, public profile).
- A public HTTPS URL pointing to your Home Assistant (e.g., **DuckDNS + NGINX Home Assistant SSL Proxy**) so Meta can verify webhooks and fetch staged media.

---

## 1. Create a Free Meta Developer App (5 minutes)

1. Go to [developers.facebook.com/apps](https://developers.facebook.com/apps/) and click **Create App**.
2. Choose the use case **Manage messaging & content on Instagram** (*Administrar mensajes y contenido en Instagram*).
3. Open **Use cases → Customize → Instagram API**:
   - Under **Permissions and features**, add:
     - `instagram_business_basic`
     - `instagram_business_manage_messages`
     - `instagram_business_manage_comments`
     - `instagram_business_content_publish`
   - Under **Add more to this use case**, add **Webhooks**.
4. Under **API setup with Unified login**, link any of your **Business Portfolios** (it does *not* need business verification for Development Mode).
5. In **App roles → Roles**, add your Instagram username as an **Instagram Tester**.
6. **Accept the Tester Invite via Web** *(important: the mobile Instagram app often hides Tester Invites)*:
   - Open [https://www.instagram.com/accounts/manage_access/](https://www.instagram.com/accounts/manage_access/) logged into your Instagram account.
   - Click the **Tester Invites** (*Invitaciones de prueba*) tab and click **Accept**.
7. Back in **API setup with Unified login**:
   - **Step 1 (`Configure your app`)**: click **Create new configuration** (*API de Instagram — inicio de sesión unificado*, which generates a **non-expiring System User Access Token**) and save your Redirect URI: `https://<YOUR_DOMAIN>/api/oauth/callback`.
   - **Step 2 (`Generate access tokens`)**: reload the page; your Instagram account and **Instagram Account ID** (e.g. `17841400...`) will appear. Click **Generate token** and copy the `EAA...` token.

---

## 2. Configure Instagram Bridge Studio

1. Open **Instagram Studio** from the Home Assistant sidebar (Ingress).
2. In **Resumen y Conexión**, fill in:
   - **Public HTTPS URL**: `https://<YOUR_DOMAIN>` (e.g. `https://my-ha.duckdns.org:1443`)
   - **Meta App ID** (and optionally **Meta App Secret** from *App Settings → Basic*)
   - **Instagram Account ID**: the numeric ID shown next to your account in Meta Step 2
   - **Manual Token**: paste your `EAA...` (or `IGAA...`) token
3. Click **Save configuration**, then **Sync profile** — you should see your username, follower count, and **API Oficial Activa**.

---

## 3. Route Webhooks via NGINX Home Assistant SSL Proxy (No Extra Router Ports!)

If you use the official **NGINX Home Assistant SSL Proxy** add-on with DuckDNS:

1. Ensure `customize.active: true` is enabled in the NGINX add-on configuration.
2. Create `/share/nginx_proxy_default/ig_bridge.conf` (or `/share/nginx_proxy_default_ig_bridge.conf`, depending on your `customize.default` path):

```nginx
location = /webhook/instagram {
    resolver 127.0.0.11 valid=30s ipv6=off;
    set $ig_bridge http://<ADDON_HOSTNAME>:8785;
    proxy_pass $ig_bridge$request_uri;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location = /api/oauth/callback {
    resolver 127.0.0.11 valid=30s ipv6=off;
    set $ig_bridge http://<ADDON_HOSTNAME>:8785;
    proxy_pass $ig_bridge$request_uri;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location ^~ /public/media/ {
    resolver 127.0.0.11 valid=30s ipv6=off;
    set $ig_bridge http://<ADDON_HOSTNAME>:8785;
    proxy_pass $ig_bridge$request_uri;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Replace `<ADDON_HOSTNAME>` with the Hostname shown on the Instagram Bridge Studio **Info** page (e.g. `5d8787e7-instagram-bridge`), then restart NGINX.

3. In Meta Dashboard → **Step 3 (`Configure webhooks`)**:
   - **Callback URL**: `https://<YOUR_DOMAIN>/webhook/instagram`
   - **Verify Token**: copy the `igstudio_...` token from Instagram Studio
   - Click **Verify and save**, then subscribe to **`messages`**, **`comments`**, and **`mentions`**.

---

## 4. Connect HACS, AI Agents (MCP) & Notifications

- **HACS Integration**: Add `https://github.com/dariogemi/instagram-bridge-studio` in HACS → download **Instagram Bridge Studio** → restart HA → add the integration with `http://<ADDON_HOSTNAME>:8785`.
- **MCP Endpoint**: Add Home Assistant's **Model Context Protocol Client (`mcp`)** integration pointing to `http://<ADDON_HOSTNAME>:8785/mcp` (exposes 10 tools including `instagram_publish_story_card` and `instagram_create_post_draft`).
- **Publishing Stories & Local `/config/www/...` Graphics**: Call `instagram_studio.publish_post` with `media_type: "STORIES"` and either a public HTTPS URL or a local `/config/www/...` path (PNG/WebP images are automatically converted to 95% JPEG and served over `/public/media/`).
- **Telegram AI Approval Blueprint**: Import `https://raw.githubusercontent.com/dariogemi/instagram-bridge-studio/main/blueprints/automation/instagram_studio/ai_draft_approval.yaml` (or forward `instagram_studio_dm_received`, `instagram_studio_comment_received`, and `instagram_studio_mention_received` events to **WhatsApp Bridge Studio**).
