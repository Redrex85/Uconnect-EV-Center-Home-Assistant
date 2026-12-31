"""Pulsanti Uconnect EV Center."""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import Unauthorized, UnknownUser
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import UconnectMateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: UconnectMateCoordinator = hass.data[DOMAIN][entry.entry_id]
    name = str(entry.data.get("name") or entry.title or "Uconnect")
    entry_id = entry.entry_id
    async_add_entities([
        MateButton(coordinator, name, f"{entry_id}_btn_close_trip",
                   f"{name} Chiudi Viaggio Ora", "mdi:flag-checkered",
                   lambda c: c.service_close_trip()),
        MateButton(coordinator, name, f"{entry_id}_btn_export",
                   f"{name} Esporta Viaggi CSV", "mdi:file-delimited",
                   lambda c: None, coro=lambda c: c.service_export_csv(),
                   admin=True),
        MateButton(coordinator, name, f"{entry_id}_btn_reset_km",
                   f"{name} Reset Contatori Km", "mdi:restart",
                   lambda c: c.service_reset_counters("km"), admin=True),
        MateButton(coordinator, name, f"{entry_id}_btn_reset_energia",
                   f"{name} Reset Contatori Energia", "mdi:restart",
                   lambda c: c.service_reset_counters("energia"), admin=True),
        MateButton(coordinator, name, f"{entry_id}_btn_reset_costi",
                   f"{name} Reset Contatori Costi", "mdi:restart",
                   lambda c: c.service_reset_counters("costi"), admin=True),
    ])


class MateButton(CoordinatorEntity[UconnectMateCoordinator], ButtonEntity):
    _attr_has_entity_name = False

    def __init__(self, coordinator, name, unique_id, label, icon,
                 sync_action=None, coro=None, admin=False) -> None:
        super().__init__(coordinator)
        self._attr_device_info = coordinator.device_info
        self._attr_unique_id = unique_id
        self._attr_name = label
        self._attr_icon = icon
        self._sync_action = sync_action
        self._coro = coro
        self._admin = admin

    async def _require_admin(self) -> None:
        """Come i servizi admin: un utente non amministratore è rifiutato.

        Senza utente (automazioni) si passa.
        """
        context = self._context
        if context is None or not context.user_id:
            return
        user = await self.hass.auth.async_get_user(context.user_id)
        if user is None:
            raise UnknownUser(context=context)
        if not user.is_admin:
            raise Unauthorized(context=context)

    async def async_press(self) -> None:
        if self._admin:
            await self._require_admin()
        if self._coro is not None:
            await self._coro(self.coordinator)
        elif self._sync_action is not None:
            self._sync_action(self.coordinator)
        await self.coordinator.async_request_refresh()
