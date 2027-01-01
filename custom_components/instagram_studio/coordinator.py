"""DataUpdateCoordinator for Instagram Bridge Studio."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import InstagramStudioAPIError, InstagramStudioClient
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class InstagramStudioCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls /api/status from Instagram Bridge Studio Add-on."""

    def __init__(self, hass: HomeAssistant, client: InstagramStudioClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.get_status()
        except InstagramStudioAPIError as err:
            raise UpdateFailed(str(err)) from err
        except Exception as err:
            raise UpdateFailed(f"Connection failed: {err}") from err
