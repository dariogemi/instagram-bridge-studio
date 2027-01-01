"""Sensors for Instagram Bridge Studio."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import InstagramStudioCoordinator


@dataclass(frozen=True, kw_only=True)
class IGStudioSensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]


SENSORS: tuple[IGStudioSensorDescription, ...] = (
    IGStudioSensorDescription(
        key="followers_count",
        name="Followers",
        icon="mdi:account-group",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("followers_count"),
    ),
    IGStudioSensorDescription(
        key="media_count",
        name="Posts",
        icon="mdi:image-multiple",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("media_count"),
    ),
    IGStudioSensorDescription(
        key="unread_dms",
        name="Unread DMs",
        icon="mdi:message-badge",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (d.get("counts") or {}).get("unread_dms", 0),
    ),
    IGStudioSensorDescription(
        key="unread_comments",
        name="Unread Comments",
        icon="mdi:comment-alert",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (d.get("counts") or {}).get("unread_comments", 0),
    ),
    IGStudioSensorDescription(
        key="pending_drafts",
        name="Pending AI Drafts",
        icon="mdi:file-document-edit",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: (d.get("counts") or {}).get("pending_drafts", 0),
    ),
    IGStudioSensorDescription(
        key="token_days_remaining",
        name="Token Days Remaining",
        icon="mdi:key-chain",
        native_unit_of_measurement="d",
        value_fn=lambda d: d.get("token_days_remaining"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: InstagramStudioCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        InstagramStudioSensor(coordinator, entry, desc) for desc in SENSORS
    )


class InstagramStudioSensor(CoordinatorEntity[InstagramStudioCoordinator], SensorEntity):
    """Sensor entity for Instagram Bridge Studio."""

    entity_description: IGStudioSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: InstagramStudioCoordinator,
        entry: ConfigEntry,
        description: IGStudioSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Instagram Bridge Studio",
            model="Meta Instagram API Bridge",
        )

    @property
    def native_value(self) -> Any:
        if not self.coordinator.data:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
