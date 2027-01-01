"""Binary sensor for Instagram Bridge Studio connection status."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import InstagramStudioCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: InstagramStudioCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([InstagramConnectedBinarySensor(coordinator, entry)])


class InstagramConnectedBinarySensor(
    CoordinatorEntity[InstagramStudioCoordinator], BinarySensorEntity
):
    """Indicates whether Instagram OAuth account is connected."""

    _attr_has_entity_name = True
    _attr_name = "Connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_icon = "mdi:instagram"

    def __init__(
        self, coordinator: InstagramStudioCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_connected"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Instagram Bridge Studio",
            model="Meta Instagram API Bridge",
        )

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("connected", False))
