<p align="center">
  <img src="instagram_bridge/logo.png" alt="Instagram Bridge Studio Logo" width="140" />
</p>

<h1 align="center">Instagram Bridge Studio para Home Assistant</h1>

<p align="center">
  <a href="https://github.com/dariogemi/instagram-bridge-studio/releases"><img src="https://img.shields.io/github/v/release/dariogemi/instagram-bridge-studio?style=flat-square" alt="Release" /></a>
  <a href="https://github.com/dariogemi/instagram-bridge-studio/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/dariogemi/instagram-bridge-studio/ci.yml?label=CI&style=flat-square" alt="CI" /></a>
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=flat-square" alt="HACS Custom" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square" alt="License: MIT" /></a>
</p>

<p align="center">
  <strong>App (Add-on) + Integración HACS autohospedada</strong> para conectar tu cuenta <strong>Profesional de Instagram (Creador o Empresa)</strong> a Home Assistant usando la API oficial de Meta — diseñada para trabajar con <strong>agentes de IA y aprobación humana (Human-in-the-Loop)</strong>.
</p>

<p align="center">
  🇺🇸 <strong>English:</strong> See <a href="README.md">README.md</a> · 📖 <strong>Guía completa Meta + NGINX:</strong> <a href="instagram_bridge/DOCS.md">DOCS.md</a>
</p>

---

## ¿Qué incluye?

| Función | Detalle |
| --- | --- |
| **API Oficial de Meta (`v22.0`)** | Sin scrapers ni riesgo de bloqueo. Soporta **tokens de Meta Unified Login (`EAA...`, no caducan nunca)** vía `graph.facebook.com` y tokens **Instagram Login (`IGAA...`)** con auto-renovación cada 60 días. |
| **Webhooks en tiempo real + Resolución de `@usuario`** | Recibe **DMs**, **comentarios** y **menciones** validando firma `X-Hub-Signature-256`, resuelve automáticamente los IDs numéricos de Instagram (IGSID) a **Nombre y `@usuario` reales** (con caché en SQLite y backfill de DMs previos) y dispara eventos nativos en HA. |
| **Cola de Aprobación (Human-in-the-Loop)** | Tus LLMs (`OpenAI`, `Gemini`, `DeepSeek`, `OpenRouter`, `FreeLLMAPI`, `OpenCode`) generan borradores y **nada se envía ni publica sin tu OK** desde **Telegram**, **WhatsApp Bridge Studio** o la **UI de Ingress**. |
| **Media Staging local y conversión PNG→JPEG** | Subí fotos/videos o pasá rutas directas de `/config/www/...` o `/share/...` al publicar **Posts (`IMAGE`)**, **Reels (`REELS`)** o **Historias (`STORIES`)** — convierte automáticamente PNG/WebP a JPEG al 95% y los sirve por HTTPS temporal. |
| **Generador de placas 9:16 integrado** | Renderiza tarjetas verticales 1080×1920 (`cosmic`, `sunset`, `emerald`, `obsidian`) desde texto vía API REST, servicio HACS (`publish_story_card`) o herramienta MCP (`instagram_publish_story_card`). |
| **Servidor MCP integrado (`/mcp`)** | Endpoint JSON-RPC 2.0 Streamable HTTP con 10 herramientas listas para la integración nativa **Model Context Protocol Client** de Home Assistant u OpenCode. |
| **UI Web en Ingress** | Panel oscuro en la barra lateral de HA: asistente de conexión, Inbox, Cola de Aprobación, Publicador y Logs/MCP. |
| **Integración HACS + Blueprint** | Sensores de seguidores/DMs/borradores, 12 servicios para Assist/LLMs y Blueprint de aprobación con botones `[✅ Aprobar]` / `[❌ Rechazar]` en Telegram. |

---

## Instalación rápida

### 1. Instalar la App (Add-on) en Home Assistant
1. Andá a **Ajustes → Apps → Tienda de Apps → ⋮ Repositorios**.
2. Agregá `https://github.com/dariogemi/instagram-bridge-studio`.
3. Instalá **Instagram Bridge Studio**, activá **Mostrar en la barra lateral** e inicialo.
4. Anotá el **Hostname** interno que aparece en su pestaña **Info** (ej. `5d8787e7-instagram-bridge`).

### 2. Instalar la integración en HACS
1. En **HACS → ⋮ Repositorios personalizados**, agregá `https://github.com/dariogemi/instagram-bridge-studio` (Categoría: **Integración**).
2. Descargá **Instagram Bridge Studio** y reiniciá Home Assistant.
3. En **Ajustes → Dispositivos y servicios → Añadir integración → Instagram Bridge Studio**, ingresá `http://<HOSTNAME_ADDON>:8785`.

### 3. Conectar tu Meta App y NGINX
Seguí la guía paso a paso probada en [instagram_bridge/DOCS.md](instagram_bridge/DOCS.md):
- Crear la app gratuita en Meta Developers (*Administrar mensajes y contenido en Instagram*).
- Activar los 4 permisos (`instagram_business_basic`, `instagram_business_manage_messages`, `instagram_business_manage_comments`, `instagram_business_content_publish`).
- Aceptar la invitación de Evaluador desde **`https://www.instagram.com/accounts/manage_access/`** *(en la app móvil de Instagram suele estar oculta la pestaña Invitaciones de prueba)*.
- Crear la configuración de **Unified Login** (token de usuario del sistema que **no caduca nunca**).
- Rutear solo `/webhook/instagram`, `/api/oauth/callback` y `/public/media/` por tu **NGINX Home Assistant SSL proxy** sin abrir puertos nuevos en el router.

---

## Blueprint de aprobación con IA por Telegram

Importalo directo en Home Assistant (**Ajustes → Automatizaciones y escenas → Blueprints → Importar Blueprint**):
```text
https://raw.githubusercontent.com/dariogemi/instagram-bridge-studio/main/blueprints/automation/instagram_studio/ai_draft_approval.yaml
```

---

## Licencia

MIT © [Dario Gemi](https://github.com/dariogemi)
