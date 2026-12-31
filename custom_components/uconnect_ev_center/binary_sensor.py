"""Binary sensor Uconnect EV Center."""
from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_WALLBOX_ENABLED, WALLBOX_CHARGING_STATES, DOMAIN
from .coordinator import UconnectMateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: UconnectMateCoordinator = hass.data[DOMAIN][entry.entry_id]
    name = str(entry.data.get("name") or entry.title or "Uconnect")
    wb = bool(
        entry.options.get(
            CONF_WALLBOX_ENABLED, entry.data.get(CONF_WALLBOX_ENABLED, False)
        )
    )

    entities: list[BinarySensorEntity] = [
        InCaricaSensor(coordinator, name, f"{coordinator.entry.entry_id}_in_carica",
                       f"{name} In Carica", lambda d: d["charging"]),
    ]
    if wb:
        entities.append(
            InCaricaSensor(coordinator, name, f"{coordinator.entry.entry_id}_wb_in_carica",
                           f"{name} Wallbox in Carica",
                           lambda d: d["wb_state"] in WALLBOX_CHARGING_STATES,
                           icon="mdi:ev-station"),
        )
    entities.append(ProblemaSensor(coordinator))
    async_add_entities(entities)


class InCaricaSensor(CoordinatorEntity[UconnectMateCoordinator], BinarySensorEntity):
    _attr_has_entity_name = False

    def __init__(self, coordinator, name, unique_id, label, extractor,
                 device_class=BinarySensorDeviceClass.BATTERY_CHARGING, icon=None) -> None:
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = unique_id
        self._attr_name = label
        self._attr_device_class = device_class
        if icon:
            self._attr_icon = icon
        self._extractor = extractor

    @property
    def is_on(self) -> bool | None:
        return bool(self._extractor(self.coordinator.data))


class ProblemaSensor(CoordinatorEntity[UconnectMateCoordinator], BinarySensorEntity):
    """Acceso se l'ultimo ciclo di aggiornamento ha avuto un errore."""

    _attr_has_entity_name = True
    _attr_translation_key = "problema_aggiornamento"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    # testo libero e orari: non servono nel database del recorder
    _unrecorded_attributes = frozenset({"message", "when"})

    def __init__(self, coordinator: UconnectMateCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = f"{coordinator.entry.entry_id}_problema_aggiornamento"

    @property
    def available(self) -> bool:
        return True  # deve restare leggibile proprio quando il ciclo fallisce

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_error is not None

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self.coordinator.last_error or {})
