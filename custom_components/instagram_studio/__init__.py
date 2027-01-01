"""Instagram Bridge Studio custom integration for Home Assistant."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import InstagramStudioAPIError, InstagramStudioClient
from .const import CONF_API_KEY, CONF_BASE_URL, DOMAIN
from .coordinator import InstagramStudioCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _get_coordinator(hass: HomeAssistant) -> InstagramStudioCoordinator:
    entries = hass.data.get(DOMAIN, {})
    if not entries:
        raise HomeAssistantError("Instagram Bridge Studio is not configured.")
    return next(iter(entries.values()))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    client = InstagramStudioClient(
        session,
        entry.data[CONF_BASE_URL],
        entry.data.get(CONF_API_KEY, ""),
    )
    coordinator = InstagramStudioCoordinator(hass, client)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_register_services(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


def _async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, "create_dm_draft"):
        return

    async def handle_create_dm_draft(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.create_draft(
                {
                    "kind": "dm",
                    "target_id": call.data["recipient_id"],
                    "target_label": call.data.get("recipient_label", call.data["recipient_id"]),
                    "text": call.data["text"],
                    "source": call.data.get("source", "ha_ai"),
                }
            )
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_create_comment_reply_draft(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.create_draft(
                {
                    "kind": "comment_reply",
                    "target_id": call.data["comment_id"],
                    "target_label": call.data.get("author_label", call.data["comment_id"]),
                    "text": call.data["text"],
                    "source": call.data.get("source", "ha_ai"),
                }
            )
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_create_post_draft(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.create_draft(
                {
                    "kind": "post",
                    "text": call.data.get("caption", ""),
                    "media_url": call.data["media_url"],
                    "media_type": call.data.get("media_type", "IMAGE"),
                    "source": call.data.get("source", "ha_ai"),
                }
            )
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_approve_draft(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.approve_draft(int(call.data["draft_id"]))
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_reject_draft(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.reject_draft(int(call.data["draft_id"]))
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_send_dm(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.send_dm(
                call.data["recipient_id"],
                call.data["text"],
                call.data.get("recipient_label", ""),
            )
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_reply_comment(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.reply_comment(call.data["comment_id"], call.data["text"])
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_publish_post(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.publish_post(
                call.data["media_url"],
                call.data.get("caption", ""),
                call.data.get("media_type", "IMAGE"),
            )
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_list_dms(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        return await coord.client.list_dms(
            limit=int(call.data.get("limit", 20)),
            status=call.data.get("status"),
        )

    async def handle_list_comments(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        return await coord.client.list_comments(
            limit=int(call.data.get("limit", 20)),
            status=call.data.get("status"),
        )

    async def handle_list_drafts(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        return await coord.client.list_drafts(
            limit=int(call.data.get("limit", 20)),
            status=call.data.get("status"),
        )

    async def handle_publish_story_card(call: ServiceCall) -> ServiceResponse:
        coord = _get_coordinator(hass)
        try:
            res = await coord.client.render_story_card(
                title=call.data["title"],
                body=call.data["body"],
                subtitle=call.data.get("subtitle", ""),
                footer=call.data.get("footer", ""),
                theme=call.data.get("theme", "cosmic"),
                publish_now=bool(call.data.get("publish_now", True)),
            )
        except InstagramStudioAPIError as err:
            raise HomeAssistantError(str(err)) from err
        await coord.async_request_refresh()
        return res

    async def handle_sync_profile(_call: ServiceCall) -> None:
        coord = _get_coordinator(hass)
        await coord.client.sync_profile()
        await coord.async_request_refresh()

    hass.services.async_register(
        DOMAIN,
        "create_dm_draft",
        handle_create_dm_draft,
        schema=vol.Schema(
            {
                vol.Required("recipient_id"): cv.string,
                vol.Required("text"): cv.string,
                vol.Optional("recipient_label", default=""): cv.string,
                vol.Optional("source", default="ha_ai"): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "create_comment_reply_draft",
        handle_create_comment_reply_draft,
        schema=vol.Schema(
            {
                vol.Required("comment_id"): cv.string,
                vol.Required("text"): cv.string,
                vol.Optional("author_label", default=""): cv.string,
                vol.Optional("source", default="ha_ai"): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "create_post_draft",
        handle_create_post_draft,
        schema=vol.Schema(
            {
                vol.Required("media_url"): cv.string,
                vol.Optional("caption", default=""): cv.string,
                vol.Optional("media_type", default="IMAGE"): vol.In(["IMAGE", "REELS", "STORIES"]),
                vol.Optional("source", default="ha_ai"): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "approve_draft",
        handle_approve_draft,
        schema=vol.Schema({vol.Required("draft_id"): cv.positive_int}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "reject_draft",
        handle_reject_draft,
        schema=vol.Schema({vol.Required("draft_id"): cv.positive_int}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "send_dm",
        handle_send_dm,
        schema=vol.Schema(
            {
                vol.Required("recipient_id"): cv.string,
                vol.Required("text"): cv.string,
                vol.Optional("recipient_label", default=""): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "reply_comment",
        handle_reply_comment,
        schema=vol.Schema(
            {
                vol.Required("comment_id"): cv.string,
                vol.Required("text"): cv.string,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "publish_post",
        handle_publish_post,
        schema=vol.Schema(
            {
                vol.Required("media_url"): cv.string,
                vol.Optional("caption", default=""): cv.string,
                vol.Optional("media_type", default="IMAGE"): vol.In(["IMAGE", "REELS", "STORIES"]),
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "list_recent_dms",
        handle_list_dms,
        schema=vol.Schema(
            {
                vol.Optional("limit", default=20): cv.positive_int,
                vol.Optional("status"): vol.In(["unread", "read", "replied"]),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "list_recent_comments",
        handle_list_comments,
        schema=vol.Schema(
            {
                vol.Optional("limit", default=20): cv.positive_int,
                vol.Optional("status"): vol.In(["unread", "read", "replied"]),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "list_drafts",
        handle_list_drafts,
        schema=vol.Schema(
            {
                vol.Optional("limit", default=20): cv.positive_int,
                vol.Optional("status"): vol.In(["pending", "sent", "rejected", "failed"]),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "publish_story_card",
        handle_publish_story_card,
        schema=vol.Schema(
            {
                vol.Required("title"): cv.string,
                vol.Required("body"): cv.string,
                vol.Optional("subtitle", default=""): cv.string,
                vol.Optional("footer", default=""): cv.string,
                vol.Optional("theme", default="cosmic"): vol.In(["cosmic", "sunset", "emerald", "obsidian"]),
                vol.Optional("publish_now", default=True): cv.boolean,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(DOMAIN, "sync_profile", handle_sync_profile)
