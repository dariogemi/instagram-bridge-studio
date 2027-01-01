# Instagram Bridge Studio para Home Assistant

> **English:** See [README.md](README.md)

**App (Add-on) + Integración HACS** autohospedada para conectar tu cuenta **Profesional de Instagram (Creador o Empresa)** a Home Assistant usando la **Instagram API with Instagram Login** oficial de Meta — pensada para trabajar con **agentes de IA y aprobación humana (Human-in-the-Loop)**.

## Qué incluye

- **API Oficial de Meta (`graph.instagram.com`)**: sin scrapers ni riesgo de baneo, con renovación automática del token de 60 días.
- **Webhooks en tiempo real**: recibe **DMs**, **comentarios** y **menciones** en SQLite y dispara eventos nativos en Home Assistant (`instagram_studio_dm_received`, `instagram_studio_comment_received`, `instagram_studio_mention_received`).
- **Cola de Aprobación (Human-in-the-Loop)**: tus agentes de IA redactan borradores de respuestas o publicaciones y **nada se envía sin tu aprobación** desde **Telegram**, **WhatsApp** o la **UI de Ingress**.
- **Media Staging**: subí fotos o videos locales para servirlos temporalmente por HTTPS y publicarlos como `IMAGE` o `REELS`.
- **Servidor MCP integrado (`/mcp`)**: listo para conectar con la integración MCP de Home Assistant u OpenCode.
- **Integración HACS + Blueprint**: sensores de seguidores/pendientes/token, servicios listos para Assist/LLMs y Blueprint de aprobación por Telegram (`blueprints/automation/instagram_studio/ai_draft_approval.yaml`).

## Instalación

1. **App (Add-on)**: Agregá `https://github.com/dariogemi/instagram-bridge-studio` como repositorio en la tienda de Apps de Home Assistant e instalá **Instagram Bridge Studio**.
2. **HACS**: Agregá el mismo repositorio en HACS como **Integración**, instalá **Instagram Bridge Studio**, reiniciá HA y agregá la integración apuntando a `http://local-instagram-bridge:8785`.
3. Seguí la guía de 5 minutos en [instagram_bridge/DOCS.md](instagram_bridge/DOCS.md) para vincular tu Meta App.
