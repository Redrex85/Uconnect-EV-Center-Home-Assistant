"""Switch Uconnect EV Center: abilita notifiche e automazioni di ricarica."""
from __future__ import annotations

import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_LOW_SOC_ENABLED,
    CONF_NOTIFY_CHARGE_END,
    CONF_NOTIFY_CHARGE_START,
    DOMAIN,
)
from .coordinator import UconnectMateCoordinator
from .restore import OptionRestoreEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: UconnectMateCoordinator = hass.data[DOMAIN][entry.entry_id]
    name = str(entry.data.get("name") or entry.title or "Uconnect")
    base = {**entry.data, **entry.options}

    def opzione(key: str) -> bool:
        return bool(base.get(key, True))

    async_add_entities([
        MateSwitch(coordinator, "notify_start", f"{name} Notifica Avvio Ricarica",
                   opzione(CONF_NOTIFY_CHARGE_START), "mdi:battery-charging"),
        MateSwitch(coordinator, "notify_end", f"{name} Notifica Fine Ricarica",
                   opzione(CONF_NOTIFY_CHARGE_END), "mdi:battery-charging-complete"),
        MateSwitch(coordinator, "low_soc", f"{name} Promemoria Batteria Bassa",
                   opzione(CONF_LOW_SOC_ENABLED), "mdi:battery-alert"),
        MateSwitch(coordinator, "charge_sched", f"{name} Carica Programmata",
                   False, "mdi:calendar-clock"),
        MateSwitch(coordinator, "balance", f"{name} Bilanciamento Solare",
                   False, "mdi:solar-power"),
        MateSwitch(coordinator, "gse", f"{name} Sperimentazione GSE",
                   False, "mdi:transmission-tower"),
        MateSwitch(coordinator, "home_balance", f"{name} Bilanciamento Casa",
                   False, "mdi:home-lightning-bolt"),
        MateSwitch(coordinator, "battery_night_only", f"{name} Batteria Solo Senza Sole",
                   False, "mdi:weather-night"),
        MateSwitch(coordinator, "notify_ready", f"{name} Notifica auto pronta",
                   True, "mdi:car-clock"),
        # nome dal translation_key (entity.switch.notify_daily): non tocca gli entity_id esistenti
        MateSwitch(coordinator, "notify_scadenze", f"{name} Notifica Scadenze",
                   True, "mdi:calendar-alert"),
        MateSwitch(coordinator, "notify_daily", f"{name} Riepilogo Giornaliero",
                   True, "mdi:calendar-today", translation_key="notify_daily"),
    ])


class MateSwitch(CoordinatorEntity[UconnectMateCoordinator], OptionRestoreEntity, SwitchEntity):
    _attr_has_entity_name = False

    def __init__(self, coordinator, key, label, default, icon, translation_key=None) -> None:
        super().__init__(coordinator)
        self._key = key
        self._default = default
        self._option_value = default
        # le uniche tre con un'opzione in «Configura»
        self._option_off_wins = key in ("notify_start", "notify_end", "low_soc")
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = f"{coordinator.entry.entry_id}_sw_{key}"
        if translation_key:
            self._attr_translation_key = translation_key
            self._attr_has_entity_name = True
        else:
            self._attr_name = label
        self._attr_icon = icon
        self._attr_is_on = default

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_restored_state()
        if last is not None and last.state in ("on", "off"):
            self._attr_is_on = last.state == "on"
        self.coordinator.register_setting("switch", self._key, self.entity_id)

    @property
    def is_on(self) -> bool:
        return bool(self._attr_is_on)

    @property
    def extra_state_attributes(self):
        if self._key == "low_soc":
            # usati dalla vista Automazioni per mostrare soglia/orari/giorni correnti
            return {"giorni": list(getattr(self.coordinator, "low_soc_days", [])),
                    "soglia": getattr(self.coordinator, "low_soc_threshold", None),
                    "dalle": getattr(self.coordinator, "low_soc_start", None),
                    "alle": getattr(self.coordinator, "low_soc_end", None)}
        return {}

    async def async_turn_on(self, **kwargs) -> None:
        self._attr_is_on = True
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()
        await self.coordinator.async_request_refresh()
