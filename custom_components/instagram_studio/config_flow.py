"""Config flow for Instagram Bridge Studio."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import InstagramStudioAPIError, InstagramStudioClient
from .const import CONF_API_KEY, CONF_BASE_URL, DEFAULT_BASE_URL, DOMAIN


class InstagramStudioConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Instagram Bridge Studio."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            base_url = str(user_input[CONF_BASE_URL]).strip().rstrip("/")
            api_key = str(user_input.get(CONF_API_KEY, "")).strip()
            session = async_get_clientsession(self.hass)
            client = InstagramStudioClient(session, base_url, api_key)
            try:
                status = await client.get_status()
            except InstagramStudioAPIError as err:
                errors["base"] = "invalid_auth" if "401" in str(err) else "cannot_connect"
            except Exception:
                errors["base"] = "cannot_connect"
            else:
                username = status.get("ig_username") or "Instagram Bridge Studio"
                title = f"Instagram Studio (@{username})" if status.get("ig_username") else username
                await self.async_set_unique_id(base_url)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=title,
                    data={CONF_BASE_URL: base_url, CONF_API_KEY: api_key},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_BASE_URL, default=DEFAULT_BASE_URL): str,
                vol.Optional(CONF_API_KEY, default=""): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
