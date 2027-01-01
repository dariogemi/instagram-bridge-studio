"""Home Assistant Supervisor Core event bus emitter."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class HAEventEmitter:
    """Emits events to Home Assistant Core via Supervisor API when available."""

    def __init__(self, core_url: str, supervisor_token: str) -> None:
        self._core_url = core_url.rstrip("/")
        self._token = supervisor_token

    @property
    def enabled(self) -> bool:
        return bool(self._token and self._core_url)

    async def fire(self, event_type: str, data: dict[str, Any]) -> bool:
        if not self.enabled:
            logger.debug("HA event emitter disabled (no SUPERVISOR_TOKEN); skipping %s", event_type)
            return False
        url = f"{self._core_url}/api/events/{event_type}"
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, headers=headers, json=data)
            if resp.status_code >= 400:
                logger.warning("HA event %s failed (%s): %s", event_type, resp.status_code, resp.text)
                return False
            return True
        except Exception as exc:
            logger.warning("HA event %s error: %s", event_type, exc)
            return False
