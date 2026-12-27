"""Coordinator Uconnect EV Center: legge le entità sorgente e gestisce motori e contatori."""
from __future__ import annotations

import asyncio
import copy
import csv
import json
import logging
import os
import time
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import zones as zones_mod
from .const import (
    CHARGE_STATE_ON_VALUES,
    PLUG_CONNECTED_VALUES,
    MESI_FILTRO,
    CONF_BATTERY_LEVEL,
    CONF_BOLLO_EV,
    CONF_BOLLO_TERMICO,
    CONF_CAPACITY,
    CONF_POWERTRAIN,
    CONF_CHARGING_EFFICIENCY,
    CONF_CHARGING_ENTITY,
    CONF_CO2_ENABLED,
    CONF_GEOCODE_ENABLED,
    CONF_MERGE_CHARGES,
    CONF_AVG_KMH,
    CONF_CO2_GRID_GKWH,
    CONF_CO2_THERMAL_GKM,
    CONF_DIESEL_PRICE_ENTITY,
    CONF_FUEL_CONSUMPTION,
    CONF_FUEL_ENABLED,
    CONF_FUEL_LABEL,
    CONF_FUEL_PRICE,
    CONF_LOCATION_ENTITY,
    CONF_MAINT_ENABLED,
    CONF_NAME,
    CONF_NOTIFY_DAYS,
    CONF_NOTIFY_SERVICE,
    CONF_NOTIFY_READY_TIME,
    CONF_RESERVE_KM,
    CONF_ODOMETER,
    CONF_NOTIFY_CHARGE_START,
    CONF_NOTIFY_CHARGE_END,
    CONF_LOW_SOC_THRESHOLD,
    CONF_LOW_SOC_START,
    CONF_LOW_SOC_END,
    CONF_LOW_SOC_DAYS,
    DEFAULT_LOW_SOC_DAYS,
    WEEKDAYS,
    CONF_GSE_WPA,
    CONF_GSE_KW_MAX,
    CONF_GSE_KW_RIDOTTA,
    CONF_GSE_START,
    CONF_GSE_END,
    CONF_GSE_DOMENICA,
    CONF_GSE_HOLIDAY,
    CONF_GSE_ENABLED,
    GSE_TOLERANCE,
    DEFAULT_GSE_WPA,
    CONF_HOME_POWER_SENSOR,
    CONF_HOME_METER_KW,
    CONF_HOME_MAX_AMPS,
    CONF_HOME_REDUCE_AMPS,
    DEFAULT_HOME_METER_KW,
    DEFAULT_HOME_MAX_AMPS,
    DEFAULT_HOME_REDUCE_AMPS,
    DEFAULT_GSE_KW_MAX,
    DEFAULT_GSE_KW_RIDOTTA,
    DEFAULT_GSE_START,
    DEFAULT_GSE_END,
    CONF_CHARGE_SCHED_MODE,
    CONF_CHARGE_START_TIME,
    CONF_CHARGE_STOP_TIME,
    CONF_CHARGE_START_SOC,
    CONF_CHARGE_STOP_SOC,
    CONF_CHARGE_START_BUTTON,
    CONF_AC_BUTTON,
    CONF_CHARGE_TARGET_NUMBER,
    CONF_WB_CHARGE_SWITCH,
    CONF_WB_STOP_SWITCH,
    CONF_BALANCE_GRID_SENSOR,
    CONF_BALANCE_BATTERY_SENSOR,
    CONF_BALANCE_INVERT_GRID,
    CONF_BALANCE_INCLUDE_BATTERY,
    CONF_BALANCE_BATTERY_SOC_SENSOR,
    CONF_BATTERY_PRIORITY_MIN,
    CONF_BALANCE_WPA,
DEFAULT_MAX_AMPS,
DEFAULT_MIN_AMPS,
DEFAULT_WB_START_W,
    DEFAULT_BATTERY_PRIORITY,
    CONF_PLUG_ENTITY,
    CONF_POLL_INTERVAL,
    CONF_PRICE_HOME,
    CONF_PRICE_HOME_ENTITY,
    ZONE_TIPI,
    TIPI_RICARICA,
    ZONE_FUORI,
    CONF_PRICE_PUBLIC,
    CONF_PRICE_SOLAR,
    CONF_PRE_KWH,
    CONF_PRE_EUR,
    CONF_INSTALL_ODO,
    CONF_RANGE,
    CONF_SCAD_ASSICURAZIONE,
    CONF_SCAD_BOLLO,
    CONF_SCAD_REVISIONE,
    CONF_SCADENZE_ENABLED,
    CONF_SOLAR_ZONE,
    CONF_TAG_EV,
    CONF_TAG_TERMICO,
    CONF_TAGLIANDO_DATA,
    CONF_TAGLIANDO_INTERVALLO,
    CONF_TYRE_INTERVAL,
    CONF_PURCHASE_DATE,
    CONF_TAGLIANDO_MODE,
    CONF_TARGET_SOC,
    CONF_ASSICURAZIONE_DATA,
    CONF_ASSICURAZIONE_COSTO,
    CONF_TEMP_ENTITY,
    CONF_TRIP_TIMEOUT,
    CONF_WALLBOX_ENABLED,
    CONF_WB_MAX_CURRENT,
    CONF_WB_POWER,
    CONF_WB_SESSION_ENERGY,
    CONF_WB_SESSION_TIME,
    CONF_WB_STATE,
    CONF_WB_TOTAL_ENERGY,
    DEFAULT_BOLLO_EV,
    DEFAULT_BOLLO_TERMICO,
    DEFAULT_CO2_GRID_GKWH,
    DEFAULT_CO2_THERMAL_GKM,
    DEFAULT_EFFICIENCY,
    DEFAULT_TAG_EV,
    DEFAULT_TAG_TERMICO,
    DEFAULT_TAGLIANDO_INTERVALLO,
    DEFAULT_ASSICURAZIONE_COSTO,
    DEFAULT_NOTIFY_DAYS,
    DEFAULT_NOTIFY_READY_TIME,
    DEFAULT_NOTIFY_SCADENZE_TIME,
    DEFAULT_NOTIFY_SUMMARY_TIME,
    DEFAULT_RESERVE_KM,
    DOMAIN,
    MANUFACTURER,
    TRIP_MIN_KM,
    TRIP_MIN_MINUTES,
    WALLBOX_CHARGING_STATES,
    WALLBOX_FINISHED_TOKENS,
    CHARGE_STOP_CLOSE_S,
    CHARGE_MERGE_WINDOW_S,
    VAMP_RATE_MAX,
    EXPORT_DIR,
)
from .costing import final as cost_final, sample as cost_sample
from .departures import (
    MIN_SAMPLES,
    DayStat,
    need_for,
    next_departure,
    weekday_stats,
)
from .meters import DeltaMeter, PeriodMeter, period_keys
from .shadow import ShadowLog, decide
from .store import MateStore
from .trip_engine import TripEngine, aggregate, group_by_day

_LOGGER = logging.getLogger(__name__)

PERIODS = ("daily", "weekly", "monthly", "yearly")


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _norm_tipo(value: Any) -> str:
    """Normalizza il tipo di ricarica: 'fotovoltaico ' -> 'Fotovoltaico'.

    I tipi arrivano anche dall'esterno (servizi, form del pannello): senza
    normalizzazione un valore con maiuscole/spazi diversi non entra nel filtro.
    """
    v = str(value or "").strip()
    for t in TIPI_RICARICA:
        if v.lower() == t.lower():
            return t
    return v


def _merge_history(history: list[dict], days_grouped: list[dict]) -> list[dict]:
    """Unisce giornate da metri (kwh/pct) e da viaggi (km/eff) per lo storico."""
    hist_map: dict[str, dict] = {}
    for d in history:
        key = d.get("data")
        if key:
            hist_map.setdefault(key, {}).update(d)
    for dg in days_grouped:
        key = dg.get("data")
        if not key:
            continue
        row = hist_map.setdefault(key, {"data": key})
        row["km"] = dg.get("km", row.get("km", 0.0))
        row["kwh"] = dg.get("kwh", row.get("kwh", 0.0))
        if dg.get("kwh_per_100km") is not None:
            row["kwh_per_100km"] = dg["kwh_per_100km"]
        row["n_trip"] = dg.get("n_trip", 0)
    return sorted(hist_map.values(), key=lambda r: r.get("data") or "")[-365:]


def _in_window(hhmm: str, start: str, stop: str) -> bool:
    if start <= stop:
        return start <= hhmm < stop
    return hhmm >= start or hhmm < stop


def _best_measured_delta(pairs):
    """Maggiore tra i delta misurati di una ricarica.

    Ogni coppia è (inizio, fine) di un contatore. I delta negativi vengono scartati:
    il contatore azzerato a metà sessione (es. reset di mezzanotte) non è una misura valida.
    """
    vals = [fine - inizio for inizio, fine in pairs
            if inizio is not None and fine is not None and fine >= inizio]
    return max(vals) if vals else 0.0


def _ac_dc_from_power(power_max_kw, power_avg_kw=0.0):
    """AC o DC dalla potenza: oltre 22 kW (3 fasi 32 A) è DC/fast. None se non nota."""
    p = _f(power_max_kw) or _f(power_avg_kw) or 0.0
    if p <= 0:
        return None
    return "DC" if p > 22.0 else "AC"


def _charge_energy(measured: float, accum: float, tipo: str, soc_start, battery, capacity):
    """Energia di una ricarica, in ordine di affidabilità.

    1. delta dei contatori wallbox (misura vera, kWh);
    2. integrale della potenza istantanea wallbox accumulato durante la sessione;
    3. stima dal SoC — solo fuori casa (per le colonnine pubbliche è la via normale).

    Ritorna (kWh, origine): origine None se misurata, altrimenti
    "potenza_istantanea", "fuori_casa" o "casa_senza_misura" (ripiego da segnalare).
    """
    if measured > 0:
        return measured, None
    if _f(accum) > 0.05:
        return _f(accum), "potenza_istantanea"
    delta = max(_f(battery) - _f(soc_start), 0.0)
    kwh = delta * _f(capacity, 60.0) / 100.0
    return kwh, "fuori_casa" if tipo != "Casa" else "casa_senza_misura"


def _charge_split(c: dict[str, Any]) -> tuple[float, float, float, float]:
    """kWh di una ricarica per sorgente: (FV, batteria casa, rete, pubblica).

    Fotovoltaico (seconda casa) e Pubblica sono per tipo; Casa usa la
    ripartizione misurata (src_fv/src_bat/src_rete) quando presente, altrimenti
    tutto a rete (comportamento storico).
    """
    kwh = _f(c.get("kwh"))
    t = str(c.get("tipo", ""))
    if t == "Pubblica":
        return 0.0, 0.0, 0.0, kwh
    if t == "Fotovoltaico":
        return kwh, 0.0, 0.0, 0.0
    if "src_rete" in c or "src_fv" in c:
        return _f(c.get("src_fv")), _f(c.get("src_bat")), _f(c.get("src_rete")), 0.0
    return 0.0, 0.0, kwh, 0.0


# --- nomi di entita', stati e scadenze nella lingua di HA -----------------------
# Questi testi finiscono in NOMI di entita' e VALORI di stato: HA non li traduce
# da solo, quindi vanno scelti qui.
_UI_L10N: dict[str, dict[str, str]] = {
    "it": {
        "model": "Uconnect E-Tech elettrica",

        "risp_totale": "Risparmio Totale vs", "risp_mese": "Risparmio Mese vs",
        "risp_anno": "Risparmio Anno vs", "risp_tagliandi": "Risparmio Tagliandi vs",
        "risp_bollo": "Risparmio Bollo vs", "risp_netto": "Risparmio Netto vs",
        "tipo_nessuna": "Non in Carica", "tipo_casa": "Ricarica a Casa",
        "tipo_fv": "Ricarica Fotovoltaico", "tipo_pubblica": "Ricarica Pubblica",
        "scad_assicurazione": "Assicurazione", "scad_bollo": "Bollo",
        "scad_revisione": "Revisione", "scad_tagliando": "Tagliando",
        "scad_gomme": "Cambio gomme", "scad_tagliando_annuale": "Tagliando annuale (consegna)",
    },
    "en": {
        "model": "Uconnect E-Tech electric",

        "risp_totale": "Total savings vs", "risp_mese": "Monthly savings vs",
        "risp_anno": "Yearly savings vs", "risp_tagliandi": "Service savings vs",
        "risp_bollo": "Road tax savings vs", "risp_netto": "Net savings vs",
        "tipo_nessuna": "Not charging", "tipo_casa": "Home charging",
        "tipo_fv": "Solar charging", "tipo_pubblica": "Public charging",
        "scad_assicurazione": "Insurance", "scad_bollo": "Road tax",
        "scad_revisione": "Inspection", "scad_tagliando": "Service",
        "scad_gomme": "Tyre change", "scad_tagliando_annuale": "Yearly service (delivery)",
    },
    "fr": {
        "model": "Uconnect E-Tech électrique",

        "risp_totale": "Économies totales vs", "risp_mese": "Économies du mois vs",
        "risp_anno": "Économies de l'année vs", "risp_tagliandi": "Économies entretien vs",
        "risp_bollo": "Économies taxe vs", "risp_netto": "Économies nettes vs",
        "tipo_nessuna": "Pas en charge", "tipo_casa": "Charge à domicile",
        "tipo_fv": "Charge solaire", "tipo_pubblica": "Charge publique",
        "scad_assicurazione": "Assurance", "scad_bollo": "Taxe",
        "scad_revisione": "Contrôle technique", "scad_tagliando": "Entretien",
        "scad_gomme": "Changement de pneus", "scad_tagliando_annuale": "Entretien annuel (livraison)",
    },
    "es": {
        "model": "Uconnect E-Tech eléctrico",

        "risp_totale": "Ahorro total vs", "risp_mese": "Ahorro mensual vs",
        "risp_anno": "Ahorro anual vs", "risp_tagliandi": "Ahorro mantenimiento vs",
        "risp_bollo": "Ahorro impuesto vs", "risp_netto": "Ahorro neto vs",
        "tipo_nessuna": "Sin cargar", "tipo_casa": "Carga en casa",
        "tipo_fv": "Carga solar", "tipo_pubblica": "Carga pública",
        "scad_assicurazione": "Seguro", "scad_bollo": "Impuesto",
        "scad_revisione": "ITV", "scad_tagliando": "Mantenimiento",
        "scad_gomme": "Cambio de neumáticos", "scad_tagliando_annuale": "Mantenimiento anual (entrega)",
    },
    "de": {
        "model": "Uconnect E-Tech elektrisch",

        "risp_totale": "Ersparnis gesamt vs", "risp_mese": "Ersparnis Monat vs",
        "risp_anno": "Ersparnis Jahr vs", "risp_tagliandi": "Ersparnis Service vs",
        "risp_bollo": "Ersparnis Steuer vs", "risp_netto": "Ersparnis netto vs",
        "tipo_nessuna": "Nicht laden", "tipo_casa": "Laden zu Hause",
        "tipo_fv": "Solar laden", "tipo_pubblica": "Öffentlich laden",
        "scad_assicurazione": "Versicherung", "scad_bollo": "Kfz-Steuer",
        "scad_revisione": "Hauptuntersuchung", "scad_tagliando": "Service",
        "scad_gomme": "Reifenwechsel", "scad_tagliando_annuale": "Jahresservice (Übergabe)",
    },
}


def _num(hass: HomeAssistant, entity_id: str | None, default: float = 0.0) -> float:
    if not entity_id:
        return default
    st = hass.states.get(entity_id)
    if st is None or st.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return default
    return _f(st.state, default)


def _num_kwh(hass: HomeAssistant, entity_id: str | None) -> float | None:
    """Contatore di energia normalizzato in kWh.
    Alcune wallbox espongono i contatori in Wh: si guarda l'unita' del sensore
    invece di fidarsi del numero (altrimenti i kWh risultano 1000x)."""
    if not entity_id:
        return None
    st = hass.states.get(str(entity_id))
    if st is None or st.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    val = _f(st.state)
    if _unit(hass, entity_id).strip().lower() == "wh":
        val /= 1000.0
    return val


def _txt(hass: HomeAssistant, entity_id: str | None) -> str:
    if not entity_id:
        return ""
    st = hass.states.get(entity_id)
    if st is None:
        return ""
    return str(st.state)


def _unit(hass: HomeAssistant, entity_id: str | None) -> str:
    if not entity_id:
        return ""
    st = hass.states.get(entity_id)
    if st is None:
        return ""
    return str(st.attributes.get("unit_of_measurement", ""))


def _new_cost_meter() -> dict[str, Any]:
    return {"key": "", "value": 0.0, "last": 0.0}


class UconnectMateCoordinator(DataUpdateCoordinator):
    """Raccoglie i dati dalle entità selezionate e calcola tutto il resto."""

    @property
    def opts(self) -> dict[str, Any]:
        """Opzioni sempre fresche: entry.data/entry.options cambiano SENZA reload.
        Prima erano copiate una volta in __init__, quindi un valore impostato in
        Configura non veniva piu' letto fino al prossimo riavvio dell'integrazione."""
        return {**self.entry.data, **self.entry.options}

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        opts = {**entry.data, **entry.options}
        self.entry = entry
        self.geocode_enabled = bool(opts.get(CONF_GEOCODE_ENABLED, True))
        self._geocode_lang_done: str | None = None
        self._geocode_busy = False  # ultima lingua geocodificata
        # --- vampire drain: riferimento del SoC da FERMO -------------------------
        # Non si aggiorna a ogni poll: la macchina comunica il livello solo alla
        # riaccensione, quindi il calo va misurato dall'ultimo SoC noto da fermo
        # (o dall'ultima variazione) fino alla lettura successiva.
        self._vamp_ref_batt: float | None = None
        self._vamp_ref_ts: float | None = None
        self._vamp_ref_odo: float | None = None
        # --- diagnostica (redatta): esito update, esito rete, contatori geocodifica ---
        self.last_update_ok: bool | None = None
        self.geocode_stats: dict[str, int] = {"ok": 0, "none": 0, "error": 0}
        self.geocode_last: str | None = None
        self.last_net_error: dict[str, Any] | None = None
        self._geo_last_ts = 0.0
        self.merge_charges = bool(opts.get(CONF_MERGE_CHARGES, True))
        self.purchase_date = str(opts.get(CONF_PURCHASE_DATE) or "")
        self.store = MateStore(hass, entry.entry_id)

        self.capacity = _f(opts.get(CONF_CAPACITY), 60.0) or 60.0
        self.powertrain = str(opts.get(CONF_POWERTRAIN) or "BEV").upper()
        self.target_soc = _f(opts.get(CONF_TARGET_SOC), 80.0)
        self.price_home = _f(opts.get(CONF_PRICE_HOME), 0.25)
        self.price_home_entity = opts.get(CONF_PRICE_HOME_ENTITY) or ""
        self.price_public = _f(opts.get(CONF_PRICE_PUBLIC), 0.45)
        self.price_solar = _f(opts.get(CONF_PRICE_SOLAR), 0.0)
        self.charging_eff = (_f(opts.get(CONF_CHARGING_EFFICIENCY), DEFAULT_EFFICIENCY) or 90) / 100.0
        self.solar_zone = str(opts.get(CONF_SOLAR_ZONE) or "").lower()
        self.fuel_enabled = bool(opts.get(CONF_FUEL_ENABLED))
        self.fuel_label = str(opts.get(CONF_FUEL_LABEL) or "Diesel")
        self.fuel_consumption = _f(opts.get(CONF_FUEL_CONSUMPTION), 6.5)
        self.fuel_price = _f(opts.get(CONF_FUEL_PRICE), 1.65)
        self.diesel_price_entity = opts.get(CONF_DIESEL_PRICE_ENTITY) or ""
        self.maint_enabled = bool(opts.get(CONF_MAINT_ENABLED))
        self.tag_termico = _f(opts.get(CONF_TAG_TERMICO), 250.0)
        self.tag_ev = _f(opts.get(CONF_TAG_EV), 80.0)
        self.bollo_termico = _f(opts.get(CONF_BOLLO_TERMICO), 350.0)
        self.bollo_ev = _f(opts.get(CONF_BOLLO_EV), DEFAULT_BOLLO_EV)
        self.tagliando_intervallo = max(_f(opts.get(CONF_TAGLIANDO_INTERVALLO), 15000), 5000)
        self.tyre_interval = max(_f(opts.get(CONF_TYRE_INTERVAL), 40000), 5000)
        self.temp_entity = opts.get(CONF_TEMP_ENTITY) or ""
        self.co2_enabled = bool(opts.get(CONF_CO2_ENABLED))
        self.co2_thermal_gkm = _f(opts.get(CONF_CO2_THERMAL_GKM), 120.0)
        self.co2_grid_gkwh = _f(opts.get(CONF_CO2_GRID_GKWH), 300.0)
        self.scadenze_enabled = bool(opts.get(CONF_SCADENZE_ENABLED))
        self.scad_bollo = str(opts.get(CONF_SCAD_BOLLO) or "")
        self.scad_revisione = str(opts.get(CONF_SCAD_REVISIONE) or "")
        self.scad_assicurazione = str(opts.get(CONF_SCAD_ASSICURAZIONE) or "")
        self.notify_service = str(opts.get(CONF_NOTIFY_SERVICE) or "")
        # versione dell'integrazione (impostata da async_setup_entry, fuori dall'event loop):
        # usata dagli attributi dei sensori per l'auto-refresh della card
        self.version = ""
        self.notify_days = int(_f(opts.get(CONF_NOTIFY_DAYS), 30))
        self.tagliando_mode = str(opts.get(CONF_TAGLIANDO_MODE) or "km")
        self.tagliando_data = str(opts.get(CONF_TAGLIANDO_DATA) or "")
        self.assicurazione_costo = _f(opts.get(CONF_ASSICURAZIONE_COSTO), 400.0)
        # ultima efficienza valida: se i dati non bastano (auto ferma, range o
        # batteria non aggiornati) il sensore NON va a 0 e la media a 7 giorni
        # non crolla nei giorni senza viaggio
        self._prev_eff_km_kwh = 0.0
        self._prev_eff_kwh_100 = 0.0

        # notifiche / automazioni ricarica
        self.notify_charge_start = bool(opts.get(CONF_NOTIFY_CHARGE_START, True))
        self.notify_charge_end = bool(opts.get(CONF_NOTIFY_CHARGE_END, True))
        self.low_soc_threshold = _f(opts.get(CONF_LOW_SOC_THRESHOLD), 25.0)
        self.low_soc_start = str(opts.get(CONF_LOW_SOC_START) or "18:00")
        self.low_soc_end = str(opts.get(CONF_LOW_SOC_END) or "22:00")
        _days = opts.get(CONF_LOW_SOC_DAYS)
        self.low_soc_days = [str(d) for d in _days] if isinstance(_days, (list, tuple)) and _days \
            else list(DEFAULT_LOW_SOC_DAYS)
        # --- partenze apprese (avviso "auto pronta") e shadow mode --------------
        self.reserve_km = _f(opts.get(CONF_RESERVE_KM), DEFAULT_RESERVE_KM)
        self._dep_stats: dict[int, DayStat] | None = None
        self._dep_ts = 0.0
        # --- sperimentazione GSE -------------------------------------------------
        self.gse_enabled = bool(opts.get(CONF_GSE_ENABLED, True))
        self.gse_wpa = max(_f(opts.get(CONF_GSE_WPA), DEFAULT_GSE_WPA), 1.0)
        self.gse_kw_max = _f(opts.get(CONF_GSE_KW_MAX), DEFAULT_GSE_KW_MAX)
        self.gse_kw_ridotta = _f(opts.get(CONF_GSE_KW_RIDOTTA), DEFAULT_GSE_KW_RIDOTTA)
        self.gse_start = str(opts.get(CONF_GSE_START) or DEFAULT_GSE_START)
        self.gse_end = str(opts.get(CONF_GSE_END) or DEFAULT_GSE_END)
        self.gse_domenica = bool(opts.get(CONF_GSE_DOMENICA, True))
        self.gse_holiday = str(opts.get(CONF_GSE_HOLIDAY) or "")
        # --- bilanciamento casalingo ---------------------------------------------
        self.home_power_sensor = str(opts.get(CONF_HOME_POWER_SENSOR) or "")
        self.home_meter_kw = _f(opts.get(CONF_HOME_METER_KW), DEFAULT_HOME_METER_KW)
        self.home_max_amps = _f(opts.get(CONF_HOME_MAX_AMPS), DEFAULT_HOME_MAX_AMPS)
        self.home_reduce_amps = _f(opts.get(CONF_HOME_REDUCE_AMPS), DEFAULT_HOME_REDUCE_AMPS)
        self._home_hi_since: float | None = None
        self._auto_restored = False
        self._last_pos_loc = ""
        self._home_lo_since: float | None = None
        self._home_last: dict[str, Any] = {}
        self.charge_sched_mode = str(opts.get(CONF_CHARGE_SCHED_MODE) or "orario")
        self.charge_start_time = str(opts.get(CONF_CHARGE_START_TIME) or "23:30")
        self.charge_stop_time = str(opts.get(CONF_CHARGE_STOP_TIME) or "07:00")
        self.charge_start_soc = _f(opts.get(CONF_CHARGE_START_SOC), 30.0)
        self.charge_stop_soc = _f(opts.get(CONF_CHARGE_STOP_SOC), 80.0)
        self.charge_start_button = opts.get(CONF_WB_CHARGE_SWITCH) or ""
        # entità di STOP dedicata (switch/button): senza, con un button si ripremeva l'avvio
        self.wb_stop_switch = opts.get(CONF_WB_STOP_SWITCH) or ""
        self.charge_target_number = opts.get(CONF_CHARGE_TARGET_NUMBER) or ""
        self.balance_grid_sensor = opts.get(CONF_BALANCE_GRID_SENSOR) or ""
        self.balance_battery_sensor = opts.get(CONF_BALANCE_BATTERY_SENSOR) or ""
        self.balance_invert_grid = bool(opts.get(CONF_BALANCE_INVERT_GRID, False))
        self.balance_include_battery = bool(opts.get(CONF_BALANCE_INCLUDE_BATTERY, False))
        self.balance_wpa = max(_f(opts.get(CONF_BALANCE_WPA), 690.0), 100.0)
        self.balance_battery_soc_sensor = opts.get(CONF_BALANCE_BATTERY_SOC_SENSOR) or ""
        self.battery_priority_min = _f(opts.get(CONF_BATTERY_PRIORITY_MIN), 80.0)
        self._balance_last_change = 0.0

        # fallback di configurazione: i number creati dall'integrazione hanno la precedenza
        self._cfg_capacity = self.capacity
        self._cfg_target_soc = self.target_soc
        self._cfg_price_home = self.price_home
        self._cfg_price_public = self.price_public
        self._cfg_price_solar = self.price_solar
        self.setting_ids: dict[str, str] = {}

        # --- contatori km -----------------------------------------------------
        self.km_meters: dict[str, PeriodMeter] = {
            p: PeriodMeter() for p in PERIODS
        }
        # --- energia caricata dalla wallbox ------------------------------------
        self.wb_meters: dict[str, DeltaMeter] = {p: DeltaMeter("up") for p in PERIODS}
        # --- costi ricarica per periodo -----------------------------------------
        self.cost_meters: dict[str, dict[str, Any]] = {p: _new_cost_meter() for p in PERIODS}
        self.cost_total = 0.0
        # --- batteria % e kWh carica/scarica ------------------------------------
        self.pct_daily = {"up": DeltaMeter("up"), "down": DeltaMeter("down")}
        self.kwh_meters: dict[str, dict[str, DeltaMeter]] = {
            p: {"up": DeltaMeter("up"), "down": DeltaMeter("down")} for p in PERIODS
        }

        # --- motore viaggi ------------------------------------------------------
        self.trip = TripEngine(
            timeout_minuti=int(_f(opts.get(CONF_TRIP_TIMEOUT), 20)),
            min_km=TRIP_MIN_KM,
            min_minutes=TRIP_MIN_MINUTES,
            capacity_kwh=self.capacity,
            tz=dt_util.DEFAULT_TIME_ZONE,
            avg_kmh=_f(opts.get(CONF_AVG_KMH), 30.0) or 30.0,
            powertrain=self.powertrain,
        )

        # --- stato sessione di ricarica ------------------------------------------
        self.charge_session: dict[str, Any] | None = None
        self._wb_sess_start: float | None = None
        self._wb_sess_time = 0.0
        self._charge_off_polls = 0
        self._charge_idle_since = 0.0
        self._charge_restored = False
        self._wb_counter_ref: float | None = None

        # --- storico giornaliero --------------------------------------------------
        self.today_rec: dict[str, Any] = {}

        self._last_save = 0.0
        self._last_inputs: tuple | None = None

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(
                seconds=int(_f(opts.get(CONF_POLL_INTERVAL), 30)) or 30
            ),
        )

    # ------------------------------------------------------------------ device
    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=str(self.opts.get("name", "Uconnect EV")),
            manufacturer=MANUFACTURER,
            model=self._ui("model"),
        )

    # ------------------------------------------------------------------- store
    def _ui(self, key: str) -> str:
        """Nomi/valori visibili in HA (entita', stati, scadenze) nella lingua di HA."""
        code = str(getattr(self.hass.config, "language", "") or "en").lower()[:2]
        d = _UI_L10N.get(code) or _UI_L10N["en"]
        return d.get(key) or _UI_L10N["en"].get(key, key)

    async def async_load_store(self) -> None:
        await self.store.async_load()
        counters = self.store.data["counters"]
        # scadenze dinamiche: inizializza dal config la prima volta
        scad = self.store.data.setdefault("scadenze", {})
        if not scad.get("assicurazione") and self.scad_assicurazione:
            scad["assicurazione"] = self.scad_assicurazione
        if not scad.get("bollo") and self.scad_bollo:
            scad["bollo"] = self.scad_bollo
        if not scad.get("revisione") and self.scad_revisione:
            scad["revisione"] = self.scad_revisione
        if not scad.get("tagliando_data") and self.tagliando_data:
            scad["tagliando_data"] = self.tagliando_data
        if not scad.get("tagliando_mode"):
            scad["tagliando_mode"] = self.tagliando_mode
        # P1-2: save atomico allo shutdown
        self.entry.async_on_unload(
            self.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, self._async_save_on_stop)
        )
        for p in PERIODS:
            self.km_meters[p] = PeriodMeter.from_dict(counters.get(f"km_{p}"))
            self.wb_meters[p] = DeltaMeter.from_dict(counters.get(f"wb_{p}"), "up")
            cm = counters.get(f"cost_{p}")
            m = _new_cost_meter()
            if isinstance(cm, dict):
                m.update({k: cm.get(k, v) for k, v in m.items()})
            self.cost_meters[p] = m
            self.kwh_meters[p] = {
                "up": DeltaMeter.from_dict(counters.get(f"kwh_{p}_up"), "up"),
                "down": DeltaMeter.from_dict(counters.get(f"kwh_{p}_down"), "down"),
            }
        self.pct_daily = {
            "up": DeltaMeter.from_dict(counters.get("pct_up"), "up"),
            "down": DeltaMeter.from_dict(counters.get("pct_down"), "down"),
        }
        # costo totale = somma delle ricariche registrate (fonte di verità).
        # Ricalcolato anche qui: i record già presenti non devono restare fuori dal totale.
        _somma_costi = round(sum(_f(c.get("costo")) for c in self.store.data["charges"]), 2)
        self.cost_total = _somma_costi or _f(counters.get("cost_total"), 0.0)
        if isinstance(counters.get("trip"), dict):
            self.trip.restore(counters["trip"])
            # un viaggio non sopravvive al riavvio: evita "in movimento" fantasma
            self.trip.active = False
        self.today_rec = counters.get("today_rec") or {}
        _vamp_ref = counters.get("vamp_ref") if isinstance(counters.get("vamp_ref"), dict) else {}
        _vb = _f(_vamp_ref.get("batt"), 0.0)
        _vts = _f(_vamp_ref.get("ts"), 0.0)
        if 0 < _vb <= 100 and _vts > 0:
            self._vamp_ref_batt = _vb
            self._vamp_ref_ts = _vts
            self._vamp_ref_odo = _f(_vamp_ref.get("odo"), None)

    async def _async_save_on_stop(self, event) -> None:  # noqa: ARG002
        # salvataggio atomico sincrono allo shutdown
        try:
            c: dict[str, Any] = {"cost_total": round(self.cost_total, 4),
                                 "trip": self.trip.dump(), "today_rec": self.today_rec,
                                 "vamp_ref": {"batt": self._vamp_ref_batt,
                                              "ts": self._vamp_ref_ts,
                                              "odo": self._vamp_ref_odo}}
            for p in PERIODS:
                c[f"km_{p}"] = self.km_meters[p].to_dict()
                c[f"wb_{p}"] = self.wb_meters[p].to_dict()
                c[f"cost_{p}"] = self.cost_meters[p]
                c[f"kwh_{p}_up"] = self.kwh_meters[p]["up"].to_dict()
                c[f"kwh_{p}_down"] = self.kwh_meters[p]["down"].to_dict()
            c["pct_up"] = self.pct_daily["up"].to_dict()
            c["pct_down"] = self.pct_daily["down"].to_dict()
            self.store.data.setdefault("counters", {}).update(c)
            # stessa forma di store.save(): annidare counters, non appiattirli
            await self.store.save_now()
        except Exception as err:  # noqa: BLE001
            # non silenziare: se il salvataggio allo shutdown fallisce il dato
            # ripristinato al riavvio e' quello vecchio, e nessuno se ne accorge
            _LOGGER.error("Salvataggio contatori allo shutdown fallito: %s", err, exc_info=True)

    def persist(self, force: bool = False) -> None:
        now = time.time()
        # salvataggio periodico ogni 15 min (i viaggi/ricariche si salvano subito con force=True)
        if not force and (now - self._last_save) < 900:
            return
        # force = un SERVIZIO ha cambiato lo store (manutenzione, scadenze, assicurazione).
        # L'early-exit confronta solo odometro/SoC/stato: con l'auto ferma nulla cambia e il
        # nuovo record restava invisibile finche' non saliva il pedale. Invalida la firma.
        if force:
            self._last_inputs = None
        self._last_save = now
        c: dict[str, Any] = {"cost_total": round(self.cost_total, 4),
                             "trip": self.trip.dump(), "today_rec": self.today_rec,
                             "vamp_ref": {"batt": self._vamp_ref_batt,
                                          "ts": self._vamp_ref_ts,
                                          "odo": self._vamp_ref_odo}}
        for p in PERIODS:
            c[f"km_{p}"] = self.km_meters[p].to_dict()
            c[f"wb_{p}"] = self.wb_meters[p].to_dict()
            c[f"cost_{p}"] = self.cost_meters[p]
            c[f"kwh_{p}_up"] = self.kwh_meters[p]["up"].to_dict()
            c[f"kwh_{p}_down"] = self.kwh_meters[p]["down"].to_dict()
        c["pct_up"] = self.pct_daily["up"].to_dict()
        c["pct_down"] = self.pct_daily["down"].to_dict()
        self.store.data.setdefault("counters", {}).update(c)
        self.store.save()

    # ------------------------------------------------------------------ helpers
    def register_setting(self, kind: str, key: str, entity_id: str) -> None:
        """Le piattaforme number/select registrano qui le proprie entità."""
        self.setting_ids[f"{kind}.{key}"] = entity_id

    def _setting_num(self, key: str, fallback: float) -> float:
        entity_id = self.setting_ids.get(f"number.{key}")
        if entity_id:
            st = self.hass.states.get(entity_id)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                try:
                    return float(st.state)
                except (TypeError, ValueError):
                    pass
        return fallback

    def _setting_opt(self, key: str, fallback: str) -> str:
        entity_id = self.setting_ids.get(f"select.{key}")
        if entity_id:
            st = self.hass.states.get(entity_id)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                return st.state
        return fallback

    def _filtri_sig(self) -> tuple[str, ...]:
        """Valori dei select dei filtri ricariche. Entrano nella firma dell'early-exit:
        cambiando un filtro i dati filtrati DEVONO essere rifatti, altrimenti si
        continua a vedere la lista calcolata col filtro precedente."""
        return tuple(self._setting_opt(k, "") for k in
                     ("filtro_tipo", "filtro_periodo", "filtro_mese", "filtro_anno"))

    def _setting_time(self, key: str, fallback: str) -> str:
        """Legge un'entità time ("HH:MM:SS") e la riduce a "HH:MM"."""
        entity_id = self.setting_ids.get(f"time.{key}")
        if entity_id:
            st = self.hass.states.get(entity_id)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                parts = st.state.split(":")
                if len(parts) >= 2:
                    return f"{parts[0]}:{parts[1]}"
        return fallback

    def _apply_number_settings(self) -> None:
        self.capacity = self._setting_num("capacity", self._cfg_capacity) or self._cfg_capacity
        self.target_soc = self._setting_num("target", self._cfg_target_soc)
        self.price_home = self._setting_num("price_home", self._cfg_price_home)
        self.price_public = self._setting_num("price_public", self._cfg_price_public)
        self.price_solar = self._setting_num("price_solar", self._cfg_price_solar)
        self.assicurazione_costo = self._setting_num("assic_costo", self.assicurazione_costo)
        self.trip.capacity_kwh = self._eff_capacity()

    def _vamp_drop(self, battery: float, odometer: float,
                   now_ts: float) -> tuple[float, float, float] | None:
        """Calo di SoC da fermo dall'ultimo riferimento (lento e odometro fermo).

        Ritorna (drop, t0, t1) se il calo e' plausibile come vampire drain.
        Il riferimento non si sposta a ogni poll: la macchina comunica il livello
        solo alla riaccensione, quindi il calo va misurato sull'intera sosta.
        """
        if not (0 < _f(battery) <= 100) or odometer is None:
            return None
        ref = self._vamp_ref_batt
        ref_ts = self._vamp_ref_ts
        if ref is None or ref_ts is None:
            return None
        ref_odo = self._vamp_ref_odo
        drop = round(ref - _f(battery), 2)
        same_odo = ref_odo is None or abs(_f(odometer) - _f(ref_odo)) <= 0.05
        dt_h = max(now_ts - ref_ts, 0.0) / 3600.0
        if drop > 0 and same_odo and dt_h > 0 and drop / dt_h < VAMP_RATE_MAX:
            self._vamp_ref_batt = _f(battery)
            self._vamp_ref_ts = now_ts
            self._vamp_ref_odo = _f(odometer)
            return drop, ref_ts, now_ts
        if drop != 0 or not same_odo:
            # nuovo valore (o auto ripartita): il riferimento riparte da qui
            self._vamp_ref_batt = _f(battery)
            self._vamp_ref_ts = now_ts
            self._vamp_ref_odo = _f(odometer)
        return None

    def _add_drain(self, drop: float, t0: float, t1: float, now: datetime) -> None:
        """Distribuisce il calo di SoC da fermo sui giorni toccati dall'intervallo."""
        if drop <= 0:
            return
        tz = now.tzinfo
        start = datetime.fromtimestamp(min(t0, t1), tz)
        end = datetime.fromtimestamp(max(t0, t1), tz)
        today_key = now.strftime("%Y-%m-%d")
        total = max((end - start).total_seconds(), 0.0)
        shares: dict[str, float] = {}
        if total <= 0:
            shares[today_key] = drop
        else:
            cur = start.date()
            last = end.date()
            while cur <= last:
                day_start = datetime(cur.year, cur.month, cur.day, tzinfo=tz)
                day_end = day_start + timedelta(days=1)
                sec = max((min(end, day_end) - max(start, day_start)).total_seconds(), 0.0)
                if sec > 0:
                    shares[cur.isoformat()] = drop * sec / total
                cur += timedelta(days=1)
        for day, val in shares.items():
            if val <= 0:
                continue
            if day == today_key:
                self.today_rec["vamp"] = round(_f(self.today_rec.get("vamp")) + val, 2)
                continue
            row = next((r for r in self.store.data["daily"]
                        if str(r.get("data", "")) == day), None)
            if row is None:
                row = {"data": day, "km": 0.0, "kwh": 0.0, "pct": 0.0,
                       "eff": 0.0, "vamp": 0.0, "drain": 0.0}
                self.store.data["daily"].append(row)
            base = _f(row.get("vamp"), _f(row.get("drain")))
            row["vamp"] = round(base + val, 2)
            row["drain"] = round(row["vamp"], 1)

    def _repair_home_costs(self) -> None:
        """Ripara una tantum i costi a 0 delle ricariche Casa creati senza pinza rete.

        Il costo campione per campione trattava tutto come fotovoltaico (0 €) se
        `balance_grid_sensor` non era mappato: le ricariche a casa risultavano
        gratuite. Con la pinza mappata lo split resta com'e'.
        """
        if self.balance_grid_sensor or "number.price_home" not in self.setting_ids:
            return
        flags = self.store.data.setdefault("migrations", {})
        if flags.get("home_split_costs"):
            return
        prezzo = self._home_price()
        if prezzo <= 0:
            return
        touched = False
        for c in self.store.data["charges"]:
            if (str(c.get("tipo") or "") == "Casa"
                    and _f(c.get("costo")) <= 0 and _f(c.get("kwh")) > 0
                    and (_f(c.get("soc_end")) > 0 or _f(c.get("soc_start")) > 0)):
                c["costo"] = round(_f(c.get("kwh")) * prezzo, 2)
                touched = True
        flags["home_split_costs"] = True
        if touched:
            self.cost_total = round(
                sum(_f(c.get("costo")) for c in self.store.data["charges"]), 2)
            self._last_inputs = None
        self.persist(force=True)

    def _eff_capacity(self) -> float:
        """Capacità EFFETTIVA = capacità nominale × SOH ufficiale (es. 60 × 0,94 = 56,4 kWh).

        È la base giusta per convertire il SoC in kWh: 1% = capacità_eff / 100
        (col SOH 94% → 0,564 kWh invece di 0,6).
        """
        soh = max(self._setting_num("soh_official", 100.0), 40.0)
        return (self.capacity or 60.0) * (soh / 100.0)

    def _km_shown(self, p: str) -> float:
        """km del periodo: il meter, con pavimento dai VIAGGI (fonte di verità).

        I meter dei periodi lunghi si azzerano se il conteggio salvato nel file va
        perso (shutdown/riavvio integrazione): senza il pavimento «km mensili»
        resterebbe a 0. `_km_floor` è ricalcolato ogni ciclo da `trips`.
        Dopo un reset manuale il pavimento sparisce per il periodo in corso,
        sennò il pulsante «Azzera» non si vedrebbe.
        """
        v = _f(self.km_meters[p].value)
        if (getattr(self, "_floor_off", None) or {}).get(p) == period_keys(dt_util.now())[p]:
            return v
        return max(v, _f((getattr(self, "_km_floor", None) or {}).get(p)))

    def _kwh_shown(self, p: str) -> float:
        """kWh scaricati nel periodo: meter o somma dei viaggi, il maggiore."""
        v = abs(_f(self.kwh_meters[p]["down"].value))
        if (getattr(self, "_kwh_floor_off", None) or {}).get(p) == period_keys(dt_util.now())[p]:
            return v
        return max(v, _f((getattr(self, "_kwh_floor", None) or {}).get(p)))

    def _read_temp(self) -> float | None:
        """Temperatura esterna: dal sensore mappato; se manca/unknown ripiega su un'entità
        `weather` (es. weather.forecast_casa, attributo `temperature`). Meglio di niente.
        """
        ent = self.temp_entity
        if ent:
            st = self.hass.states.get(ent)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                if str(ent).split(".")[0] == "weather":
                    v = st.attributes.get("temperature")
                    if v is not None:
                        return _f(v, None)
                else:
                    return _f(st.state, None)
        # ripiego: prima weather.forecast_casa, poi il primo weather con temperatura
        cands: list = []
        f = self.hass.states.get("weather.forecast_casa")
        if f is not None:
            cands.append(f)
        cands += [s for s in self.hass.states.async_all("weather") if s is not f]
        for st in cands:
            v = st.attributes.get("temperature")
            if v is not None:
                return _f(v, None)
        return None

    def _automation_sig(self) -> tuple:
        return (
            self.capacity,
            self.target_soc,
            self.price_home,
            self.price_public,
            self.price_solar,
            self.assicurazione_costo,
            self._switch_on("notify_start"),
            self._switch_on("notify_end"),
            self._switch_on("low_soc"),
            self._switch_on("charge_sched"),
            self._switch_on("balance"),
            self._setting_num("soh_official", 100.0),
            self._setting_num("low_soc", self.low_soc_threshold),
            self._setting_num("charge_start_soc", self.charge_start_soc),
            self._setting_num("charge_stop_soc", self.charge_stop_soc),
            self._setting_num("balance_min_amps", DEFAULT_MIN_AMPS),
            self._setting_num("balance_max_amps", DEFAULT_MAX_AMPS),
            self._setting_num("battery_priority", self.battery_priority_min),
            self._setting_time("charge_start_time", self.charge_start_time),
            self._setting_time("charge_stop_time", self.charge_stop_time),
            self._setting_time("low_soc_start", self.low_soc_start),
            self._setting_time("low_soc_end", self.low_soc_end),
            self._setting_opt("charge_sched_mode", self.charge_sched_mode),
            self._setting_opt("filtro_tipo", "Tutte"),
            self._setting_opt("filtro_periodo", "Mese"),
            self._setting_opt("filtro_anno", "Tutti"),
        )

    def _prezzo_termico(self) -> float:
        """Prezzo carburante: sensore live se configurato, altrimenti il number dell'integrazione.

        FONTE UNICA: `number.<auto>_prezzo_carburante`. Prima il coordinator usava il valore
        fisso di configurazione mentre il pannello leggeva un altro valore (localStorage):
        due prezzi diversi → risparmi incoerenti.
        """
        if self.diesel_price_entity:
            st = self.hass.states.get(self.diesel_price_entity)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                v = _f(st.state, 0.0)
                if v > 0.2:
                    return v
        return self._setting_num("fuel_price", self.fuel_price)

    def _price_for_zone(self, zone: str) -> float:
        z = (zone or "").lower()
        if z == "home":
            return self._home_price()
        if self.solar_zone and z == self.solar_zone:
            return self.price_solar
        return self.price_public

    def _home_price(self) -> float:
        """Prezzo casa: sensore live opzionale, altrimenti valore configurato."""
        if self.price_home_entity:
            st = self.hass.states.get(self.price_home_entity)
            if st is not None and st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                v = _f(st.state, -1.0)
                if 0 <= v <= 10:
                    return v
        return self.price_home

    # ------------------------------------------------------------ zone di ricarica
    # La logica pura (validazione, distanza, opzioni filtro) sta in zones.py.
    def zones(self) -> list[dict[str, Any]]:
        """Zone configurate: {nome, prezzo, lat, lon}."""
        return zones_mod.norm_zones(self.store.data.get("zone_ricarica"))

    def _zone_default(self) -> str:
        return zones_mod.default_zone(self.zones())

    def _zone_price(self, nome: str) -> float:
        return zones_mod.zone_price(self.zones(), nome, self._home_price())

    def _zone_for_session(self, lat: float | None, lon: float | None, location: str) -> str:
        """Zona tariffaria della ricarica che inizia: GPS > a casa > Fuori."""
        return zones_mod.zone_for_session(self.zones(), lat, lon, location,
                                          home_far=self._gps_outside_home(lat, lon))

    def _gps_outside_home(self, lat: float | None, lon: float | None) -> bool:
        """True se il GPS e' chiaramente fuori dalla zona casa (tracker in ritardo)."""
        if lat is None or lon is None:
            return False
        home = self.hass.states.get("zone.home")
        a = home.attributes if home is not None else {}
        zlat, zlon = a.get("latitude"), a.get("longitude")
        if zlat is None or zlon is None:
            return False
        d = zones_mod.dist_m(float(lat), float(lon), _f(zlat), _f(zlon))
        return d > max(_f(a.get("radius"), 100.0), 100.0) + 500.0

    def service_set_zones(self, zones: list[dict]) -> list[dict]:
        """Valida e salva le zone (nome unico, prezzo >= 0, max 8)."""
        out = zones_mod.validate_zones(zones, self.store.data.get("zone_ricarica"))
        self.store.data["zone_ricarica"] = out
        self.persist(force=True)
        return out

    def _zone_of(self, rec: dict) -> str:
        """Zona tariffaria di una ricarica: default per i record vecchi."""
        return zones_mod.zone_of(rec, self._zone_default())

    def filter_tipo_options(self) -> list[str]:
        """Opzioni filtro ricariche: tipi + zone configurate + zone presenti nei dati."""
        nomi = [z["nome"] for z in self.zones()]
        nomi += [self._zone_of(c) for c in self.store.data["charges"]]
        return zones_mod.filter_options(nomi)

    @staticmethod
    def _is_charging(value: str) -> bool:
        v = (value or "").lower()
        return v in CHARGE_STATE_ON_VALUES

    def _plug_connected(self) -> bool | None:
        """Spina dell'auto collegata? True/False, None se l'entità manca o è ignota."""
        ent = self.opts.get(CONF_PLUG_ENTITY)
        if not ent:
            return None
        v = (_txt(self.hass, ent) or "").lower()
        if not v or v in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        return v in PLUG_CONNECTED_VALUES

    def _wb_finished(self) -> bool:
        """True se la wallbox segnala ricarica finita/ferma (chiude anche a spina inserita)."""
        ent = self.opts.get(CONF_WB_STATE)
        if not ent:
            return False
        v = (_txt(self.hass, ent) or "").lower()
        if not v or v in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return False
        if v in WALLBOX_CHARGING_STATES:
            return False
        return any(tok in v for tok in WALLBOX_FINISHED_TOKENS)

    def _wb_counter(self) -> float | None:
        """Contatore energia wallbox in kWh: prima la sessione, poi il totale."""
        for key in (CONF_WB_SESSION_ENERGY, CONF_WB_TOTAL_ENERGY):
            v = _num_kwh(self.hass, self.opts.get(key))
            if v is not None:
                return v
        return None

    def _wb_total_counter(self) -> float | None:
        """Contatore energia TOTALE wallbox (indipendente dalla sessione)."""
        return _num_kwh(self.hass, self.opts.get(CONF_WB_TOTAL_ENERGY))

    def _wb_power_kw(self) -> float:
        entity = self.opts.get(CONF_WB_POWER)
        val = _num(self.hass, entity, 0.0)
        unit = _unit(self.hass, entity).lower()
        if unit == "w":
            val = val / 1000.0
        return max(val, 0.0)

    def _grid_import_w(self) -> float:
        """Prelievo rete in W (>0 = stai importando). 0 se il sensore non è mappato."""
        ent = self.balance_grid_sensor
        if not ent:
            return 0.0
        st = self.hass.states.get(ent)
        if st is None or st.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return 0.0
        v = _f(st.state)
        return -v if self.balance_invert_grid else v

    def _battery_discharge_w(self) -> float:
        """Scarica batteria di casa in W (>0 = sta erogando). 0 se non mappata."""
        ent = self.balance_battery_sensor
        if not ent:
            return 0.0
        st = self.hass.states.get(ent)
        if st is None or st.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return 0.0
        return max(_f(st.state), 0.0)

    def _compute_heavy(self, trips, charges, daily, today_key, keys, now):
        """Calcoli pesanti O(n) eseguiti fuori dall'event loop."""
        cutoff7 = (now - timedelta(days=7)).strftime("%Y-%m-%d")
        cutoff30 = (now - timedelta(days=30)).strftime("%Y-%m-%d")
        cutoff90 = (now - timedelta(days=90)).strftime("%Y-%m-%d")
        t7 = [t for t in trips if t.get("data", "") >= cutoff7]
        t30 = [t for t in trips if t.get("data", "") >= cutoff30]
        t90 = [t for t in trips if t.get("data", "") >= cutoff90]
        trips_oggi_list = [t for t in trips if t.get("data") == today_key]
        charges_oggi = [c for c in charges if c.get("data") == today_key]
        mese_key = keys["monthly"]
        charges_mese = [c for c in charges if str(c.get("data", ""))[:7] == mese_key]
        stats_all = aggregate(trips)
        # best_eff: solo viaggi di ALMENO 3 km (come il grafico consumi vs temperatura).
        # Senza filtro il "record" veniva battuto da tratti da 1-2 km o con delta
        # batteria rumoroso: risultava 4 kWh/100km, impossibile per un'EV (12-20).
        best_eff = 0.0
        for t in trips:
            if _f(t.get("km")) < 3.0:
                continue
            e = _f(t.get("kwh_per_100km"))
            if 0 < e <= 40.0 and (best_eff == 0 or e < best_eff):
                best_eff = e
        rotte: dict[str, dict[str, float]] = {}
        for t in trips:
            key = "%s → %s" % (t.get("zona_partenza", "?"), t.get("zona_arrivo", "?"))
            r = rotte.setdefault(key, {"n": 0, "km": 0.0, "kwh": 0.0})
            r["n"] = int(r["n"]) + 1
            r["km"] += _f(t.get("km"))
            r["kwh"] += _f(t.get("kwh_consumati"))
        zone_routes = []
        for key, r in rotte.items():
            eff = round(r["kwh"] / r["km"] * 100, 2) if r["km"] > 0 else 0.0
            zone_routes.append({
                "rotta": key, "n": int(r["n"]), "km": round(r["km"], 1),
                "kwh": round(r["kwh"], 2),
                "eff": eff,
                "km_medio": round(r["km"] / int(r["n"]), 1) if int(r["n"]) else 0.0,
                "costo": round(r["kwh"] * self._home_price(), 2),
            })
        zone_routes.sort(key=lambda z: z["km"], reverse=True)
        valutabili = [z for z in zone_routes if z["eff"] > 0]
        zone_best = min(valutabili, key=lambda z: z["eff"], default=None)
        zone_worst = max(valutabili, key=lambda z: z["eff"], default=None)
        # stesso filtro di best_eff: senza, il record "Peggiore" veniva battuto da
        # tratti da 1-2 km con delta batteria rumoroso (37.7 kWh/100km, impossibile)
        mese_trips = [
            t for t in trips
            if str(t.get("data", ""))[:7] == mese_key
            and _f(t.get("km")) >= 3
            and 0 < _f(t.get("kwh_per_100km")) <= 60
        ]
        best_trip = min(mese_trips, key=lambda t: _f(t.get("kwh_per_100km")), default=None)
        worst_trip = max(mese_trips, key=lambda t: _f(t.get("kwh_per_100km")), default=None)
        return {
            "t7": t7, "t30": t30, "t90": t90,
            "trips_oggi_list": trips_oggi_list,
            "charges_oggi": charges_oggi, "charges_mese": charges_mese,
            "stats_all": stats_all, "best_eff": best_eff,
            "zone_routes": zone_routes, "zone_best": zone_best, "zone_worst": zone_worst,
            "best_trip": best_trip, "worst_trip": worst_trip,
        }

    # -------------------------------------------------------------------- tick

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            data = await self._async_update_data_inner()
            self.last_update_ok = True
        except UpdateFailed:
            self.last_update_ok = False
            raise
        except Exception as err:  # noqa: BLE001
            self.last_update_ok = False
            if self.data:
                _LOGGER.warning("Update fallito, uso dati precedenti: %s", err, exc_info=True)
                return self.data
            raise UpdateFailed(f"Aggiornamento Uconnect EV Center fallito: {err}") from err
        # eco polling: intervallo breve se auto attiva (viaggio/ricarica), lungo se ferma
        self.update_interval = timedelta(seconds=self._eco_interval(data))
        return data

    def _eco_interval(self, data: dict[str, Any]) -> int:
        """Polling intelligente: rapido quando attiva, lento quando ferma."""
        base = int(_f(self.opts.get(CONF_POLL_INTERVAL), 30)) or 30
        active = bool((data.get("trip") or {}).get("active")) or self.charge_session is not None
        return max(base, 15) if active else max(base * 4, 120)

    def start_source_listeners(self):
        """Reattività: aggiorna subito al cambio di una entità sorgente."""
        o = self.opts
        ids = [
            o.get(CONF_ODOMETER), o.get(CONF_BATTERY_LEVEL), o.get(CONF_RANGE),
            o.get(CONF_CHARGING_ENTITY), o.get(CONF_PLUG_ENTITY), o.get(CONF_LOCATION_ENTITY),
            o.get(CONF_WB_POWER), o.get(CONF_WB_STATE),
        ]
        ids = [i for i in ids if i]
        if not ids:
            return lambda: None
        return async_track_state_change_event(self.hass, ids, self._on_source_change)

    async def _on_source_change(self, event) -> None:  # noqa: ARG002
        # debounced dal coordinator: evita raffiche di aggiornamenti
        await self.async_request_refresh()

    async def _async_update_data_inner(self) -> dict[str, Any]:
        hass = self.hass
        now = dt_util.now()
        keys = period_keys(now)
        o = self.opts

        odometer = _num(hass, o.get(CONF_ODOMETER))
        battery = _num(hass, o.get(CONF_BATTERY_LEVEL))
        rng = _num(hass, o.get(CONF_RANGE))
        charging_raw = _txt(hass, o.get(CONF_CHARGING_ENTITY))
        plug = _txt(hass, o.get(CONF_PLUG_ENTITY)).lower()
        location = (_txt(hass, o.get(CONF_LOCATION_ENTITY)) or "").lower()
        charging = self._is_charging(charging_raw)

        wb_enabled = bool(o.get(CONF_WALLBOX_ENABLED))
        wb_power = self._wb_power_kw() if wb_enabled else 0.0
        wb_state = _txt(hass, o.get(CONF_WB_STATE)).lower() if wb_enabled else ""
        # L'energia della wallbox è della NOSTRA auto solo con la spina collegata:
        # una wallbox può erogare verso un'altra macchina (la Uconnect è a casa ferma
        # e scollegata) → quella corrente non va conteggiata né come kWh né come costo.
        # None (entità spina non configurata) = nessun vincolo, come prima.
        plug_ours = self._plug_connected() is not False

        self._apply_number_settings()
        self._repair_home_costs()

        # P1-3: early-exit se nulla è cambiato e nessun trip/carica attivi
        _curr_inputs = (
            round(odometer, 2),
            round(battery, 1),
            charging,
            wb_state,
            location,
            self._wb_counter(),
            self._automation_sig(),
            keys["daily"],
            # filtri ricariche: senza, l'early-exit restituiva la lista VECCHIA e
            # il filtro sembrava non funzionare (mese "Ottobre" -> usciva Settembre).
            self._filtri_sig(),
            # ora corrente: le notifiche a orario (riepilogo, scadenze, avviso
            # partenza) vivono DOPO l'early-exit. Con l'auto ferma e gli input
            # identici non giravano mai -> notifiche perse.
            now.strftime("%Y-%m-%dT%H"),
        )
        if self._last_inputs == _curr_inputs and not self.trip.active and not self.charge_session and self.data:
            # early-exit: MANCAVA persist() -> con auto ferma nessun input cambia,
            # il file restava fermo all'ultimo salvataggio (15 min prima) e un
            # riavvio di HA ripristinava contatori vecchi (14% -> 11%).
            # La firma qui sopra e' ORARIA, ma gli orari scelti dall'utente sono al
            # MINUTO: se il primo poll dell'ora cade prima del minuto (23:02 vs
            # 23:05) l'azione si perdeva per tutta l'ora. Queste due sono
            # idempotenti (contatori sched_start_*/last_summary), quindi si
            # rieseguono anche quando il resto del ciclo viene saltato.
            await self._handle_charge_events({}, self.data, now)
            await self._check_daily_summary(now)
            self.persist()
            return self.data
        self._last_inputs = _curr_inputs

        sources_ok = any(
            hass.states.get(e) is not None
            for e in (
                o.get(CONF_ODOMETER),
                o.get(CONF_BATTERY_LEVEL),
                o.get(CONF_RANGE),
            )
            if e
        )

        # --- efficienza live ---------------------------------------------------
        avail_kwh = battery * self.capacity / 100.0
        if rng > 1 and avail_kwh > 0.5:
            eff_km_kwh = round(rng / avail_kwh, 2)
            eff_kwh_100 = round(100.0 * avail_kwh / rng, 2)
            self._prev_eff_km_kwh, self._prev_eff_kwh_100 = eff_km_kwh, eff_kwh_100
        else:
            # dati insufficienti: mantiene l'ultima media utile invece di azzerare
            eff_km_kwh = self._prev_eff_km_kwh
            eff_kwh_100 = self._prev_eff_kwh_100

        # --- contatori -----------------------------------------------------------
        for p in PERIODS:
            self.km_meters[p].tick(keys[p], odometer if odometer > 0 else None)
            self.wb_meters[p].tick(
                keys[p],
                self._wb_counter(),
                allow=wb_enabled and plug_ours and wb_state in WALLBOX_CHARGING_STATES,
                max_delta=30.0,
            )
            self.kwh_meters[p]["up"].tick(keys[p], avail_kwh, allow=True, max_delta=self.capacity * 0.35)
            self.kwh_meters[p]["down"].tick(keys[p], avail_kwh, allow=True, max_delta=self.capacity * 0.35)
        self.pct_daily["up"].tick(keys["daily"], battery if 0 <= battery <= 100 else None,
                                  allow=True, max_delta=25.0)
        self.pct_daily["down"].tick(keys["daily"], battery if 0 <= battery <= 100 else None,
                                    allow=True, max_delta=25.0)

        # --- temperatura esterna (opzionale) --------------------------------------
        temp_out = self._read_temp()

        # --- energia erogata in questo ciclo → accumula costi --------------------
        wb_delta = 0.0
        if wb_enabled:
            counter = self._wb_counter()
            charging_wb = wb_state in WALLBOX_CHARGING_STATES
            if counter is not None:
                if self._wb_counter_ref is not None:
                    d = counter - self._wb_counter_ref
                    if 0 < d <= 10:
                        wb_delta = d
                self._wb_counter_ref = counter
            if charging_wb and wb_delta > 0 and plug_ours:
                prezzo = self._price_for_zone(location or "home")
                aggiunta = wb_delta * prezzo
                for p in PERIODS:
                    m = self.cost_meters[p]
                    if m["key"] != keys[p]:
                        m["last"] = round(m["value"], 2)
                        m["key"] = keys[p]
                        m["value"] = 0.0
                    m["value"] += aggiunta
                self.cost_total += aggiunta

        # --- tempo sessione wallbox (contatore personale: parte oltre la soglia) --
        wb_sess_s = self._wb_sess_time
        if wb_enabled:
            soglia_w = self._setting_num("wb_start_w", DEFAULT_WB_START_W)
            if wb_power * 1000.0 > soglia_w:
                if self._wb_sess_start is None:
                    self._wb_sess_start = now.timestamp()
                wb_sess_s = now.timestamp() - self._wb_sess_start
                self._wb_sess_time = wb_sess_s
            else:
                self._wb_sess_start = None

        # --- viaggi --------------------------------------------------------------
        now_wall = now.timestamp()
        # calo da fermo prima di aprire il viaggio: la macchina aggiorna il SoC
        # quando si riaccende, nello stesso campione in cui parte il viaggio
        _vamp_credit = self._vamp_drop(battery, odometer, now_wall)
        now_mono = __import__("time").monotonic()
        trip_opened = False
        closed_trip = None
        # coordinate GPS del tracker: servono a capire il movimento anche "fuori -> fuori"
        lat = lon = None
        _loc_ent = o.get(CONF_LOCATION_ENTITY)
        if _loc_ent:
            _st = hass.states.get(_loc_ent)
            if _st is not None:
                lat = _st.attributes.get("latitude")
                lon = _st.attributes.get("longitude")
        opened, _ = self.trip.tick(odometer, battery, location, eff_kwh_100, now_wall, now_mono, lat, lon)
        trip_opened = opened
        if opened and _vamp_credit:
            # il calo da fermo non e' consumo del viaggio appena iniziato
            self.trip.battery_start = max(0.0, self.trip.battery_start - _vamp_credit[0])
        # chiusura per zona di partenza: l'auto e' tornata da dove e' partita.
        # Serve perche' il GPS in casa fluttua oltre la soglia di moved_gps (55 m) e
        # tiene sveglio il timeout -> il viaggio restava aperto per sempre.
        tornato_a_base = (
            self.trip.active
            and self.trip.zone_start not in ("", "unknown", None)
            and location == self.trip.zone_start
            and (now_wall - self.trip.ts_start) > 300
        )
        if self.trip.should_close(now_mono) or self.trip.arrived or tornato_a_base or (self.trip.active and (now_wall - self.trip.ts_start) > 6 * 3600):
            # se l'odometro non si e' ancora aggiornato (cloud Uconnect: solo a motore
            # spento) ma c'e' consumo, il viaggio resta aperto finche' arrivano i km:
            # chiudere subito avrebbe dato km = 0 e kWh = 0
            km_zero = self.trip.mileage_now <= self.trip.mileage_start
            consumo = (self.trip.battery_start - self.trip.battery_now) >= 1.0
            if km_zero and consumo and not self.trip.arrived and (now_wall - self.trip.ts_start) < 6 * 3600:
                pass
            else:
                closed_trip = self.trip.close(location, eff_kwh_100, now_wall)
                if closed_trip is not None:
                    self._enrich_trip(closed_trip)
                    self.store.data["trips"].append(closed_trip)
                    self._queue_geocode(closed_trip)

        # --- sessione di ricarica -------------------------------------------------
        # se HA e' stato riavviato a ricarica in corso, riprendi la sessione salvata,
        # altrimenti la ricarica non verrebbe mai registrata
        if not self._charge_restored:
            self._charge_restored = True
            self._restore_charge_session()
        finished_charge = None
        started_charge = False
        if charging:
            self._charge_off_polls = 0
            self._charge_idle_since = 0.0
            # DOPPIA VERIFICA: se si collega la carica il viaggio e' sicuramente finito
            if self.trip.active:
                chiuso_verifica = self.trip.close(location, eff_kwh_100, now_wall)
                if chiuso_verifica is not None:
                    self._enrich_trip(chiuso_verifica)
                    chiuso_verifica["verifica"] = "chiuso anticipato: auto collegata alla carica"
                    self.store.data["trips"].append(chiuso_verifica)
                    self._queue_geocode(chiuso_verifica)
                    closed_trip = chiuso_verifica
            if self.charge_session is None:
                _zona = self._zone_for_session(lat, lon, location or "")
                self.charge_session = {
                    "id": int(time.time()),
                    "start_ts": time.time(),
                    "zone": location or "unknown",
                    "soc_start": battery,
                    "counter_start": self._wb_counter(),
                    "total_start": self._wb_total_counter(),
                    "kwh_accum": 0.0,
                    # delta wallbox passo-passo: supera i contatori che si azzerano
                    # o fanno salti a metà sessione (per questo 13 kWh → 4,67)
                    "wb_accum": 0.0,
                    # ripartizione per sorgente (solo ricariche a casa, con sensore rete)
                    "fv_accum": 0.0, "bat_accum": 0.0, "rete_accum": 0.0,
                    # spina collegata al momento di avvio della sessione
                    "plug_ok": self._plug_connected(),
                    "ts_last": time.time(),
                    "power_max_kw": 0.0,
                    "odometro_inizio": odometer,
                    # zona tariffaria decisa all'avvio della sessione (GPS > casa > Fuori):
                    # se il tracker e' in ritardo, il GPS decide (una ricarica al B&B
                    # risultava "Casa" e veniva prezzata come tale)
                    "zona_tariffa": _zona,
                    "prezzo": self._zone_price(_zona),
                    # costo integrato campione per campione: con tariffe dinamiche
                    # (Octopus/Nord Pool) il prezzo cambia anche dentro la sessione
                    "cost_accum": 0.0,
                    "kwh_priced": 0.0,
                    # posizione all'avvio della ricarica (per l'indirizzo, opzionale)
                    "gps": ({"lat": round(lat, 5), "lon": round(lon, 5)}
                            if lat is not None and lon is not None else {}),
                }
                started_charge = True
            self.charge_session["soc_now"] = battery
            self.charge_session["power_kw"] = wb_power
            # la spina può scollegarsi a metà: il valore peggiore vince
            if self._plug_connected() is False:
                self.charge_session["plug_ok"] = False
            # picco di potenza della sessione: serve a distinguere AC (≤22 kW) da DC (fast)
            if wb_power > _f(self.charge_session.get("power_max_kw")):
                self.charge_session["power_max_kw"] = round(wb_power, 2)
            # energia wallbox accumulata a ogni ciclo (0 < delta ≤ 10 kWh per poll)
            if wb_delta > 0:
                self.charge_session["wb_accum"] = round(
                    _f(self.charge_session.get("wb_accum")) + wb_delta, 4)
            # integrale della potenza istantanea: conta i kWh se i contatori wallbox mancano
            _now_ts = time.time()
            _dt_h = max(_now_ts - _f(self.charge_session.get("ts_last"), _now_ts), 0.0) / 3600.0
            _sample_kwh = wb_power * _dt_h
            self.charge_session["kwh_accum"] = round(
                _f(self.charge_session.get("kwh_accum")) + _sample_kwh, 4)
            self.charge_session["ts_last"] = _now_ts
            # ripartizione per sorgente: la rete copre per prima (si paga), poi la
            # batteria di casa, il resto è fotovoltaico. Solo ricariche a casa.
            _sample_rete = _sample_kwh  # pubblica o senza sensore rete: si paga tutto
            if str(self.charge_session.get("zone", "")).lower() == "home" and wb_power > 0:
                _wb_w = wb_power * 1000.0
                _grid_ent = self.balance_grid_sensor
                _grid_st = self.hass.states.get(_grid_ent) if _grid_ent else None
                if (_grid_st is not None
                        and _grid_st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)):
                    _rete_w = min(_wb_w, max(self._grid_import_w(), 0.0))
                    _non_rete = max(_wb_w - _rete_w, 0.0)
                    _bat_w = min(_non_rete, self._battery_discharge_w())
                    _fv_w = _non_rete - _bat_w
                else:
                    # senza lettura rete valida si paga tutto (niente FV gratis)
                    _rete_w, _bat_w, _fv_w = _wb_w, 0.0, 0.0
                _sample_rete = _rete_w * _dt_h / 1000.0
                self.charge_session["rete_accum"] = round(
                    _f(self.charge_session.get("rete_accum")) + _sample_rete, 4)
                self.charge_session["bat_accum"] = round(
                    _f(self.charge_session.get("bat_accum")) + _bat_w * _dt_h / 1000.0, 4)
                self.charge_session["fv_accum"] = round(
                    _f(self.charge_session.get("fv_accum")) + _fv_w * _dt_h / 1000.0, 4)
            # costo integrato: ogni kWh al prezzo del momento in cui è passato
            _prezzo_ora = self._zone_price(
                str(self.charge_session.get("zona_tariffa") or self._zone_default()))
            _costo_acc, _kwh_prezzati = cost_sample(
                _f(self.charge_session.get("cost_accum")),
                _f(self.charge_session.get("kwh_priced")),
                _sample_kwh, _sample_rete, _prezzo_ora, self.price_solar,
            )
            self.charge_session["cost_accum"] = round(_costo_acc, 4)
            self.charge_session["kwh_priced"] = round(_kwh_prezzati, 4)
            # ultimo prezzo valido: riempie i buchi (poller fermo, auto addormentata)
            self.charge_session["prezzo"] = _prezzo_ora
            if (time.time() - self.charge_session["start_ts"]) > 26 * 3600:
                finished_charge = self._finalize_charge(location, battery)
        elif self.charge_session is not None:
            # Chiusura sessione = spina STACCATA (guard) OPPURE wallbox che segnala "finita".
            # - spina ancora dentro + wallbox in pausa/load-balancing → NON chiudere (guard):
            #   altrimenti una singola ricarica viene spezzettata in più sessioni;
            # - wallbox "finita/ferma" → chiudi anche a spina inserita (utile alle colonnine
            #   pubbliche, dove la spina resta dentro o lo stato non è affidabile).
            if self._wb_finished() or self._plug_connected() is not True:
                self._charge_off_polls += 1
                if self._charge_off_polls >= 2:
                    finished_charge = self._finalize_charge(location, battery)
            elif self._wb_power_kw() > 0.2:
                # la wallbox sta ancora erogando: la flag dell'auto e' in ritardo, non chiudere
                self._charge_off_polls = 0
                self._charge_idle_since = 0.0
            else:
                # carica ferma (potenza ~0) da CHARGE_STOP_CLOSE_S: sessione chiusa anche
                # con spina inserita e stato wallbox non riconosciuto (es. "need_auth").
                # Senza questo la ricarica restava appesa e non veniva MAI registrata.
                self._charge_idle_since = self._charge_idle_since or time.time()
                if time.time() - self._charge_idle_since > CHARGE_STOP_CLOSE_S:
                    finished_charge = self._finalize_charge(location, battery)

        # riferimento vampire: si azzera durante guida/ricarica e riparte da fermo
        # con il SoC effettivo (per l'auto e' l'ultimo valore noto)
        _parked_now = (not self.trip.active and self.charge_session is None
                       and not charging)
        _vamp_reset = bool(trip_opened or closed_trip is not None
                           or finished_charge is not None)
        if not _parked_now:
            self._vamp_ref_batt = None
            self._vamp_ref_ts = None
            self._vamp_ref_odo = None
        elif _vamp_reset or self._vamp_ref_batt is None:
            _vb = _f(battery) if 0 < _f(battery) <= 100 else 0.0
            if not _vb and finished_charge is not None:
                _vb = _f(finished_charge.get("soc_end"))
            if not _vb and closed_trip is not None:
                _vb = _f(closed_trip.get("batteria_fine"))
            if 0 < _vb <= 100:
                self._vamp_ref_batt = _vb
                self._vamp_ref_ts = now_wall
                self._vamp_ref_odo = odometer
            else:
                self._vamp_ref_batt = None
                self._vamp_ref_ts = None
                self._vamp_ref_odo = None

        # copia della sessione nello store: se HA si riavvia a ricarica in corso,
        # il record si chiude al riavvio successivo invece di sparire
        self.store.data["charge_session"] = (dict(self.charge_session)
                                             if self.charge_session else None)
        if self.charge_session:
            self.store.save()

        # --- storico giornaliero ---------------------------------------------------
        history = self.store.data["daily"]
        today_key = keys["daily"]
        # --- base odometro all'installazione: serve al confronto "km da quando usi l'integrazione"
        if odometer and odometer > 0:
            _inst = self.store.data.setdefault("install", {})
            _man = _f(self.opts.get(CONF_INSTALL_ODO), 1.0)
            if _man >= 100:
                # baseline scelta a mano in Configura: vale piu' della cattura automatica
                if _inst.get("odometer") != _man:
                    _inst["odometer"] = _man
                    _inst["date"] = _inst.get("date") or today_key
                _inst.pop("mode", None)
            elif _man == 0:
                # 0 = dall'inizio vita auto: conta tutti i km, cresce col contachilometri
                if _f(_inst.get("odometer")) != 0.0 or _inst.get("mode") != "birth":
                    _inst["odometer"] = 0.0
                    _inst["mode"] = "birth"
                    _inst["date"] = _inst.get("date") or today_key
            elif _f(_inst.get("odometer")) < 100:
                # 1 (default) = dal giorno d'installazione: aggancia una volta l'odometro attuale
                _inst["odometer"] = round(odometer, 1)
                _inst["date"] = today_key
                _inst.pop("mode", None)
        if not self.today_rec or self.today_rec.get("data") != today_key:
            if self.today_rec.get("data"):
                prev = dict(self.today_rec)
                km_prev = _f(prev.get("km"))
                if km_prev >= 0.5:
                    prev["eff"] = round(_f(prev.get("kwh")) / km_prev * 100, 2) if km_prev else 0.0
                # anche i giorni a 0 km vanno in archivio: sono proprio quelli in cui
                # l'auto resta ferma, e senza riga non c'e' "ieri" da leggere
                history.append(prev)
                history.sort(key=lambda d: d.get("data", ""))
                del history[:-365]
            self.today_rec = {"data": today_key, "km": 0.0, "kwh": 0.0, "pct": 0.0, "eff": 0.0,
                              "soc_start": None, "soc_end": None}
        # riferimento reale (SoC dall'app Uconnect): massimo della giornata NON in carica.
        # Il massimo evita che un riavvio di HA a metà giornata sposti la baseline per errore.
        if not charging:
            _soc_rif = round(_f(battery), 1)
            if self.today_rec.get("soc_start") is None or _soc_rif > self.today_rec["soc_start"]:
                self.today_rec["soc_start"] = _soc_rif
        km_oggi = self._km_shown("daily")
        kwh_oggi = self._kwh_shown("daily")
        _soc_end = (round(_f(battery), 1) if 0 < _f(battery) <= 100
                    else self.today_rec.get("soc_end"))
        # --- vampire drain: calo LENTO di SoC da fermo, anche differito ----------
        # Misurato in _vamp_drop sull'intera sosta: la macchina comunica il livello
        # solo quando si riaccende, quindi il delta arriva in blocco al risveglio.
        if _vamp_credit:
            self._add_drain(_vamp_credit[0], _vamp_credit[1], _vamp_credit[2], now)
        _vamp_oggi = round(_f(self.today_rec.get("vamp")), 1)
        self.today_rec.update({
            "km": round(km_oggi, 1),
            "kwh": round(kwh_oggi, 2),
            "pct": round(_f(self.pct_daily["down"].value), 1),
            "drain": round(_vamp_oggi, 1),
            "soc_end": _soc_end,
            "temp": round(temp_out, 1) if temp_out is not None else None,
            # prezzo carburante del giorno (ultimo letto): serve al risparmio dei periodi,
            # che usa la media PESATA SUI KM dei prezzi dei giorni (vedi sotto)
            "prezzo_carburante": round(self._prezzo_termico(), 3),
        })
        _storico = self.store.data["daily"]

        def _vamp_row(_r: dict) -> float:
            # valore di vampire accumulato quel giorno (calo lento da fermo)
            return round(_f(_r.get("drain")), 1)

        _ieri = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        _vamp_ieri = _vamp_row(next((r for r in _storico
                                     if str(r.get("data", "")) == _ieri), {}))
        _settimana = {(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)}
        _vamp_sett = round(_vamp_oggi + sum(_vamp_row(r) for r in _storico
                                            if str(r.get("data", "")) in _settimana), 1)
        _vamp_mese = round(_vamp_oggi + sum(_vamp_row(r) for r in _storico
                                            if str(r.get("data", ""))[:7] == today_key[:7]), 1)
        self.today_rec["eff"] = (
            round(kwh_oggi / km_oggi * 100, 2) if km_oggi > 0.5 else 0.0
        )

        # --- archivio mensile permanente: km del mese aggiornati live,
        #     congelati al cambio mese (cosi lo storico anni funziona per sempre)
        arch_mese = self.store.data.setdefault("monthly_km", {})
        mese_key_now = today_key[:7]
        # _km_floor è quello del ciclo precedente (calcolato dopo, con i viaggi):
        # senza il max il mese corrente verrebbe congelato a 0 se il meter si azzera
        arch_mese[mese_key_now] = round(self._km_shown("monthly"), 1)
        prev_mese = (now - timedelta(days=1)).strftime("%Y-%m")
        if prev_mese != mese_key_now and prev_mese not in arch_mese:
            # primo tick dopo il cambio mese: congela il mese appena chiuso
            arch_mese[prev_mese] = round(_f(self.km_meters["monthly"].last), 1)

        self.persist()

        # statistiche di partenza: i viaggi/ordini non cambiano piu' spesso di cosi'
        self._refresh_departures()

        # --- stime ricarica ---------------------------------------------------------
        # target unico: l'obiettivo generale (number.*_obiettivo_ricarica)
        target = self.target_soc
        needed_pct = max(target - battery, 0.0)
        needed_kwh = needed_pct * self.capacity / 100.0
        minutes_left = 0
        if not charging:
            est_status = "Completo" if needed_pct <= 0 else "Non in carica"
            completion = "--:--" if needed_pct > 0 else "Completo"
            tempo_hms = "00:00:00"
        elif needed_pct <= 0:
            est_status = "Completo"
            completion = "Completo"
            tempo_hms = "00:00:00"
        elif wb_power > 0.2:
            est_status = "In carica"
            adjusted = wb_power * self.charging_eff
            if adjusted > 0:
                minutes_left = int(needed_kwh / adjusted * 60)
                end_dt = now + timedelta(minutes=minutes_left)
                completion = end_dt.strftime("%H:%M")
                hh, mm = divmod(minutes_left, 60)
                tempo_hms = "{:02d}:{:02d}:00".format(hh, mm)
            else:
                est_status = "In carica (potenza non nota)"
                completion = "--:--"
                tempo_hms = "Non disponibile"
        else:
            est_status = "In carica (potenza non nota)"
            completion = "--:--"
            tempo_hms = "Non disponibile"

        current_price = self._price_for_zone(location or "home")
        costo_stimato = round(needed_kwh * current_price, 2)

        # --- tipo ricarica ------------------------------------------------------------
        if not charging:
            tipo_ricarica = "Non in Carica"
        elif (location or "") == "home":
            tipo_ricarica = "Ricarica a Casa"
        elif self.solar_zone and location == self.solar_zone:
            tipo_ricarica = "Ricarica Fotovoltaico"
        else:
            tipo_ricarica = "Ricarica Pubblica"

        # --- viaggi/ricariche aggregate (offload su executor) --------------------------
        trips = list(self.store.data["trips"])
        charges = list(self.store.data["charges"])
        heavy = await self.hass.async_add_executor_job(
            lambda: self._compute_heavy(trips, charges, list(self.store.data["daily"]), today_key, keys, now)
        )
        t7 = heavy["t7"]; t30 = heavy["t30"]; t90 = heavy["t90"]
        trips_oggi_list = heavy["trips_oggi_list"]
        charges_oggi = heavy["charges_oggi"]; charges_mese = heavy["charges_mese"]
        ultimo_trip = trips[-1] if trips else None
        mese_key = keys["monthly"]

        # --- risparmio vs termica ----------------------------------------------------------------
        # Confronto "auto termica" vs "auto elettrica": quello che AVRESTI speso a benzina/diesel
        # (carburante + tagliandi + bollo) contro quello che HAI speso (ricariche + tagliandi + bollo EV).
        savings: dict[str, Any] = {}
        if self.fuel_enabled:
            litri_100 = self.fuel_consumption
            prezzo_l = self._prezzo_termico()
            # prezzo carburante SALVATO per giorno (store.data["daily"]): ogni periodo usa la
            # MEDIA PESATA SUI KM dei prezzi dei suoi giorni → il prezzo di oggi non riscrive
            # più retroattivamente i mesi/anni passati.
            _daily_price = [
                (str(r.get("data", "")), _f(r.get("km")), _f(r.get("prezzo_carburante")))
                for r in self.store.data.get("daily", [])
            ]

            def _prezzo_of(pred) -> float:
                num = den = 0.0
                for d, k, p in _daily_price:
                    if pred(d) and p > 0.2 and k > 0:  # >0.2 = scarta vuoti/placeholder
                        num += k * p
                        den += k
                return (num / den) if den > 0 else prezzo_l  # fallback: prezzo attuale
            # Km MIEI: si parte dall'odometro all'attivazione (auto comprata usata
            # con 10000 km: quei km non sono tuoi, il costo termico va sui tuoi).
            _base0 = _f(self.store.data.get("install", {}).get("odometer"))
            # baseline inaffidabile (1 km): meglio i km davvero tracciati
            # dell'odometro intero (0 = "usa i viaggi", vedi _periodo)
            if _f(self.store.data.get("install", {}).get("mode")) == "birth":
                km_tot = odometer if _base0 == 0 else max(0.0, odometer - _base0)
            else:
                km_tot = odometer - _base0 if 100 <= _base0 < odometer else 0.0
            # il totale non può essere MENO dei km realmente tracciati (viaggi): con una
            # baseline "all'attivazione" troppo alta il totale crollava sotto il mensile
            km_tot = max(km_tot, sum(_f(t.get("km")) for t in trips))

            def _chg_cost(pred) -> float:
                """Costo ricariche del periodo, dai RECORD (i meter live non sono affidabili)."""
                return round(sum(_f(c.get("costo")) for c in charges
                                 if pred(str(c.get("data", "")))), 2)

            def _km_of(pred) -> float:
                """Km del periodo: prima il meter, altrimenti somma dei viaggi."""
                v = 0.0
                for t in trips:
                    if pred(str(t.get("data", ""))):
                        v += _f(t.get("km"))
                return v

            def _km_chg(pred) -> float:
                """km dichiarati nelle ricariche (import storico): i meter non li vedono."""
                return sum(_f(c.get("km")) for c in charges
                           if pred(str(c.get("data", ""))))

            def _periodo(label: str, pred, km_meter: float) -> None:
                km = km_meter if km_meter > 0 else _km_of(pred)
                # mai meno dei km dichiarati nelle ricariche: un import senza km
                # rendeva termica bassissima e risparmio/CO2 negativi
                km = max(km, _km_chg(pred))
                termica = km * litri_100 * _prezzo_of(pred) / 100.0
                elettrico = _chg_cost(pred)
                savings[label] = round(termica - elettrico, 2)
                if label == "totale":
                    savings["termica_totale"] = round(termica, 2)
                    savings["elettrico_totale"] = elettrico
                    savings["km_totali"] = round(km, 1)

            _periodo("totale", lambda d: True, km_tot)
            _periodo("mese", lambda d: d[:7] == keys["monthly"],
                     self._km_shown("monthly"))
            _periodo("anno", lambda d: d[:4] == keys["yearly"],
                     self._km_shown("yearly"))
            savings["prezzo_termico"] = round(_prezzo_of(lambda d: True), 3)
            savings["prezzo_live"] = round(prezzo_l, 3)

            # --- dettaglio per voce: termica vs elettrica --------------------------
            carb_termica = _f(savings.get("termica_totale"))
            carb_ev = _f(savings.get("elettrico_totale"))
            tag_termica = tag_ev = bollo_termica = bollo_ev = 0.0
            if self.maint_enabled:
                # Bollo e tagliandi termici = COSTO ANNUO x ANNI dall'acquisto.
                # Prima era "1 anno solo" (350) oppure "km/intervallo x costo" (4x450=1800):
                # l'auto e' del 03/2023 -> 3 anni -> 1050 di bollo e 1350 di tagliandi.
                # Senza data di acquisto resta il vecchio comportamento.
                from datetime import date as _date
                anni = 0
                if self.purchase_date:
                    try:
                        _pd = _date.fromisoformat(str(self.purchase_date)[:10])
                        _og = now.date()
                        anni = max(_og.year - _pd.year
                                   - ((_og.month, _og.day) < (_pd.month, _pd.day)), 0)
                    except ValueError:
                        anni = 0
                # Tagliandi termici = TOTALE stimato (non 1 singolo intervento).
                # Il costo PER INTERVENTO resta esposto dalla card Manutenzione
                # (teo_tagliandi = floor(km/intervallo) x costo).
                tagliandi_termici = anni or int(km_tot // self.tagliando_intervallo)
                tag_termica = tagliandi_termici * self.tag_termico
                # Solo i TAGLIANDI entrano nel risparmio: gomme, riparazioni e
                # altro sono spese che avresti fatto ANCHE con la termica, quindi
                # gonfiavano la colonna EV (es. 850 di gomme) e falsavano il
                # confronto. La spesa extra resta registrata nella tabella
                # "Interventi registrati", ma non entra in questo conteggio.
                tag_ev = round(sum(
                    _f(m.get("costo")) for m in self.store.data.get("maintenance", [])
                    if str(m.get("tipo") or "Tagliando").strip().lower() == "tagliando"), 2)
                bollo_termica = (anni or 1) * self.bollo_termico
                bollo_ev = (anni or 1) * self.bollo_ev
                savings["tagliandi"] = round(tag_termica - tag_ev, 2)
                savings["tagliandi_teoria"] = round(tag_termica, 2)
                savings["tagliandi_reale"] = tag_ev
                savings["tagliandi_n"] = tagliandi_termici
                savings["bollo"] = round(bollo_termica - bollo_ev, 2)

            # --- ricariche fatte PRIMA dell'installazione (dichiarate dall'utente) -----
            # Senza, il risparmio sarebbe falsato: i km totali (odometro) contano tutti,
            # ma le ricariche registrate solo da quando usi l'integrazione.
            pre_kwh = _f(self.opts.get(CONF_PRE_KWH), 0.0)
            pre_eur = _f(self.opts.get(CONF_PRE_EUR), 0.0)
            if pre_eur <= 0 and pre_kwh > 0:
                pre_eur = pre_kwh * self._home_price()
            ric_reg = carb_ev  # ricariche registrate dall'integrazione
            savings["pre_kwh"] = round(pre_kwh, 2)
            savings["pre_eur"] = round(pre_eur, 2)
            # il valore DICHIARATO entra anche nei totali "ufficiali" (sensore Risparmio Totale,
            # risp_tot del pannello): altrimenti i due numeri non coincidono col box di confronto
            savings["elettrico_totale"] = round(ric_reg + pre_eur, 2)
            savings["totale"] = round(_f(savings.get("termica_totale"))
                                      - savings["elettrico_totale"], 2)

            savings["termica"] = {"carburante": round(carb_termica, 2),
                                  "tagliandi": round(tag_termica, 2),
                                  "bollo": round(bollo_termica, 2),
                                  "totale": round(carb_termica + tag_termica + bollo_termica, 2)}
            savings["elettrica"] = {"ricariche": round(ric_reg, 2),
                                    "ricariche_pre": round(pre_eur, 2),
                                    "tagliandi": round(tag_ev, 2),
                                    "bollo": round(bollo_ev, 2),
                                    "totale": round(ric_reg + pre_eur + tag_ev + bollo_ev, 2)}
            savings["differenza"] = round(savings["termica"]["totale"]
                                          - savings["elettrica"]["totale"], 2)
            savings["netto"] = savings["differenza"]

            # --- confronto "da installazione": km reali dal primo avvio, senza stime --------
            # È il numero PIÙ AFFIDABILE: entrambi i lati nascono da dati reali
            # (km percorsi con l'integrazione attiva vs ricariche registrate), zero input manuale.
            _inst = self.store.data.get("install", {})
            _inst_mode = str(_inst.get("mode") or "")
            _odo_base = _f(_inst.get("odometer"))
            savings["install_odometer"] = 0.0 if _inst_mode == "birth" else (round(_odo_base, 1) if _odo_base > 0 else None)
            savings["install_date"] = _inst.get("date") or None
            _birth = _inst_mode == "birth" and _odo_base == 0
            _base_ok = (_birth and odometer > 0) or (_odo_base >= 100 and odometer > _odo_base)
            if _base_ok:
                km_i = odometer if _birth else (odometer - _odo_base)
                termica_i = km_i * litri_100 * _prezzo_of(lambda d: True) / 100.0
                elettrica_i = _f(savings.get("elettrico_totale"))  # solo ricariche registrate
                savings["da_installazione"] = {
                    "km": round(km_i, 1),
                    "termica": round(termica_i, 2),
                    "elettrica": round(elettrica_i, 2),
                    "differenza": round(termica_i - elettrica_i, 2),
                }
                # allinea il confronto "totale" alla baseline install_odo:
                # 0 = tutti i km (odometro), 10000 = km da 10000 in poi
                carb_corr = km_i * litri_100 * _prezzo_of(lambda d: True) / 100.0
                savings["termica_totale"] = round(carb_corr, 2)
                if "termica" in savings and isinstance(savings["termica"], dict):
                    savings["termica"]["carburante"] = round(carb_corr, 2)
                    savings["termica"]["totale"] = round(
                        carb_corr + _f(savings["termica"].get("tagliandi"))
                        + _f(savings["termica"].get("bollo")), 2)
                _e_corr = _f(savings.get("elettrico_totale"))
                savings["totale"] = round(carb_corr - _e_corr, 2)
                if "elettrica" in savings and isinstance(savings["elettrica"], dict):
                    savings["differenza"] = round(
                        _f(savings["termica"].get("totale")) - _f(savings["elettrica"].get("totale")), 2)
                savings["netto"] = savings["differenza"]

            # --- fotovoltaico: quanto hai risparmiato caricando col sole -----------
            kwh_fv = sum(_charge_split(c)[0] for c in charges)
            kwh_bat = sum(_charge_split(c)[1] for c in charges)
            kwh_casa = sum(_charge_split(c)[2] for c in charges)
            kwh_pub = sum(_charge_split(c)[3] for c in charges)
            savings["fv_kwh"] = round(kwh_fv, 2)
            # il kWh da FV costa il prezzo FV (spesso 0): risparmio = differenza vs rete casa
            risparmio_kwh = max(self._home_price() - self.price_solar, 0.0)
            savings["fv_eur"] = round(kwh_fv * risparmio_kwh, 2)
            savings["casa_kwh"] = round(kwh_casa, 2)
            savings["batteria_kwh"] = round(kwh_bat, 2)
            savings["pubblica_kwh"] = round(kwh_pub, 2)

        stats_all = heavy["stats_all"]
        best_eff = heavy["best_eff"]

        # --- tagliandi --------------------------------------------------------------------------
        manutenzioni = self.store.data.get("maintenance", [])
        costo_tagliandi = round(sum(_f(m.get("costo")) for m in manutenzioni), 2)
        ultimo_tag_km = max((_f(m.get("km")) for m in manutenzioni), default=0.0)
        prossimo_tag_km = ultimo_tag_km + self.tagliando_intervallo if ultimo_tag_km else self.tagliando_intervallo

        # kWh per 1% di batteria (con SOH ufficiale)
        soh_u = max(self._setting_num("soh_official", 100.0), 40.0)
        kwh_per_1pct = round(self.capacity * (soh_u / 100.0) / 100.0, 3)

        # --- CO2 risparmiata ---------------------------------------------------------
        co2: dict[str, Any] = {}
        if self.co2_enabled:
            anno_key = keys["yearly"]
            kwh_caricati_tot = sum(_f(c.get("kwh")) for c in charges)
            kwh_caricati_anno = sum(
                _f(c.get("kwh")) for c in charges if str(c.get("data", ""))[:4] == str(now.year)
            )
            co2_termica = odometer * self.co2_thermal_gkm / 1000.0
            co2_ev = kwh_caricati_tot * self.co2_grid_gkwh / 1000.0
            km_anno = sum(
                _f(t.get("km")) for t in trips if str(t.get("data", ""))[:4] == str(now.year)
            )
            co2 = {
                "totale": round(co2_termica - co2_ev, 1),
                "termica": round(co2_termica, 1),
                "ev": round(co2_ev, 1),
                "anno": round(
                    km_anno * self.co2_thermal_gkm / 1000.0
                    - kwh_caricati_anno * self.co2_grid_gkwh / 1000.0, 1
                ),
            }

        # --- scadenze (dinamiche da store: assicurazione/bollo/revisione/tagliando) ------------
        scadenze: list[dict[str, Any]] = []
        if self.scadenze_enabled or self.maint_enabled:
            from datetime import date as _date
            oggi_d = now.date()
            scad_cfg = self.store.data.setdefault("scadenze", {})
            coppie = [
                ("assicurazione", scad_cfg.get("assicurazione") or self.scad_assicurazione),
                ("bollo", scad_cfg.get("bollo") or self.scad_bollo),
                ("revisione", scad_cfg.get("revisione") or self.scad_revisione),
            ]
            for key, raw in coppie:
                raw = str(raw or "").strip()
                if not raw:
                    continue
                prossima = None
                try:
                    d0 = _date.fromisoformat(raw)
                    prossima = _date(oggi_d.year, d0.month, d0.day)
                except ValueError:
                    pass
                if prossima is None:
                    try:
                        parts = raw.split("-")
                        if len(parts) == 2:
                            prossima = _date(oggi_d.year, int(parts[0]), int(parts[1]))
                    except (ValueError, TypeError):
                        continue
                if prossima is None:
                    continue
                if prossima < oggi_d:
                    try:
                        prossima = _date(oggi_d.year + 1, prossima.month, prossima.day)
                    except ValueError:
                        continue
                scadenze.append({"key": key, "nome": self._ui(f"scad_{key}"),
                                 "data": prossima.isoformat(),
                                 "giorni": (prossima - oggi_d).days})

            # tagliando / cambio gomme: scadenza per km e/o data
            # km/giorno: media REALE dall'installazione. Il km dell'anno solare
            # crolla nei primi giorni d'uso (~0,4 km/giorno) e gonfiava i giorni.
            _inst = self.store.data.get("install") or {}
            _km_giorno = 0.0
            try:
                _gg_attivi = (oggi_d - _date.fromisoformat(str(_inst.get("date"))[:10])).days
            except ValueError:
                _gg_attivi = 0
            if _gg_attivi > 0:
                _fatti = odometer - _f(_inst.get("odometer"))
                if _fatti > 0:
                    _km_giorno = _fatti / _gg_attivi
            km_giorno = _km_giorno or 15000.0 / 365.0  # senza storico: 15000 km/anno
            manutenzioni = self.store.data.get("maintenance", [])

            def _due(label: str, key: str, interval_km: float, last_change: bool = False) -> None:
                """Calcola la scadenza per km (+ eventuale data).

                `last_change=True` (gomme): il valore salvato è il km dell'**ultimo cambio**,
                quindi l'obiettivo è `ultimo + intervallo`.
                `last_change=False` (tagliando): il valore salvato è già l'obiettivo in km.
                """
                recs = [m for m in manutenzioni if key in str(m.get("tipo", "")).lower()]
                last = max(recs, key=lambda m: (str(m.get("data", "")), m.get("id", 0)), default=None)
                last_km = _f(last.get("km")) if last else 0.0
                kmv = scad_cfg.get(f"{key}_km")
                if kmv is None:
                    # nessun km di partenza noto: NON si inventa dall'odometro,
                    # la scadenza a km esiste solo con un ultimo cambio/servizio
                    kmv = last_km + interval_km if last_km > 0 else 0.0
                elif last_change:
                    # ultimo cambio dichiarato → obiettivo = ultimo + intervallo
                    kmv = _f(kmv) + interval_km
                if kmv:
                    target = _f(kmv)
                    mancanti = target - odometer
                    scadenze.append({"key": key, "nome": self._ui(f"scad_{key}"),
                                     "km": round(mancanti, 0),
                                     "data": f"{target:.0f} km",
                                     "giorni": max(int(mancanti / km_giorno), 0)})
                dv = str(scad_cfg.get(f"{key}_data") or "").strip()
                if dv:
                    try:
                        td = _date.fromisoformat(dv)
                        scadenze.append({"key": key, "nome": self._ui(f"scad_{key}"),
                                         "data": td.isoformat(),
                                         "giorni": max((td - oggi_d).days, 0)})
                    except ValueError:
                        pass

            _due("Tagliando", "tagliando", self.tagliando_intervallo)
            # gomme: il valore impostato è l'ULTIMO CAMBIO → obiettivo = ultimo + intervallo
            _due("Cambio gomme", "gomme", self.tyre_interval, last_change=True)
            # tagliando annuale conteggiato dalla data di consegna dell'auto
            if self.purchase_date:
                try:
                    pd = _date.fromisoformat(str(self.purchase_date)[:10])
                    anniv = pd.replace(year=pd.year + (oggi_d.year - pd.year))
                    if anniv < oggi_d:
                        anniv = pd.replace(year=pd.year + (oggi_d.year - pd.year) + 1)
                    scadenze.append({"key": "tagliando", "nome": self._ui("scad_tagliando_annuale"),
                                     "data": anniv.isoformat(),
                                     "giorni": (anniv - oggi_d).days})
                except ValueError:
                    pass
            # se ci sono ENTRAMBI i tagliandi (km e consegna) tengo solo quello della consegna:
            # erano due voci per la stessa cosa e la prima restava a 0 giorni
            ha_km = any(s.get("key") == "tagliando" and "km" in s for s in scadenze)
            ha_consegna = any(s.get("key") == "tagliando" and "km" not in s for s in scadenze)
            if ha_km and ha_consegna:
                scadenze = [s for s in scadenze if not (s.get("key") == "tagliando" and "km" in s)]
            scadenze.sort(key=lambda s: s["giorni"])
            await self._check_notifications(scadenze, now)

        zone_routes = heavy["zone_routes"]
        zone_best = heavy["zone_best"]
        zone_worst = heavy["zone_worst"]
        best_trip = heavy["best_trip"]
        worst_trip = heavy["worst_trip"]

        # energia prelevata dalla RETE per caricare a casa (quota pagata)
        energia_casa_tot = round(sum(_charge_split(c)[2] for c in charges), 2)
        # energia caricata dal fotovoltaico (casa + seconda casa: fonte solare)
        energia_fv_tot = round(sum(_charge_split(c)[0] for c in charges), 2)

        # energia caricata differenziata per sorgente (totale) + FV del mese
        by_type: dict[str, float] = {"Casa": 0.0, "Fotovoltaico": 0.0,
                                     "Batteria": 0.0, "Pubblica": 0.0}
        for c in charges:
            _sp = _charge_split(c)
            t = str(c.get("tipo", ""))
            by_type["Fotovoltaico"] = round(by_type["Fotovoltaico"] + _sp[0], 2)
            by_type["Batteria"] = round(by_type["Batteria"] + _sp[1], 2)
            if t == "Casa":
                by_type["Casa"] = round(by_type["Casa"] + _f(c.get("kwh")), 2)
            elif t == "Pubblica":
                by_type["Pubblica"] = round(by_type["Pubblica"] + _f(c.get("kwh")), 2)
        fv_mese = round(sum(
            _charge_split(c)[0] for c in charges
            if str(c.get("data", ""))[:7] == keys["monthly"]
        ), 2)

        def _week_key(d: str) -> str:
            try:
                iso = datetime.strptime(d, "%Y-%m-%d").isocalendar()
                return "%s-W%02d" % (iso[0], iso[1])
            except (ValueError, TypeError):
                return ""

        yday = (now - timedelta(days=1)).strftime("%Y-%m-%d")

        def _trips_sum(pred) -> tuple[float, float, float]:
            km = pct = kwh_real = 0.0
            for t in trips:
                if pred(str(t.get("data", ""))):
                    km += _f(t.get("km"))
                    pct += abs(_f(t.get("batteria_delta")))
                    kwh_real += _f(t.get("kwh_consumati"))
            # stima dal SoC REALE (delta % × capacità EFFETTIVA con SOH)
            kwh = round(pct / 100.0 * self._eff_capacity(), 2)
            # ma i kWh dei viaggi (integrati alla chiusura) sono la fonte primaria:
            # il solo delta li azzera quando il cloud non aggiorna il SoC a metà viaggio
            return round(km, 0), (round(kwh_real, 2) if kwh_real > 0 else kwh), round(pct, 1)

        o_km, o_kwh, o_pct = _trips_sum(lambda d: d == today_key)
        i_km, i_kwh, i_pct = _trips_sum(lambda d: d == yday)
        w_km, w_kwh, _ = _trips_sum(lambda d: _week_key(d) == keys["weekly"])
        m_km, m_kwh, _ = _trips_sum(lambda d: d[:7] == keys["monthly"])
        y_km, y_kwh, _ = _trips_sum(lambda d: d[:4] == keys["yearly"])
        # i meter dei periodi lunghi si azzerano se il conteggio salvato nel file
        # va perso: il valore mostrato non deve mai scendere sotto quello dei viaggi
        self._km_floor = {"daily": o_km, "weekly": w_km, "monthly": m_km, "yearly": y_km}
        self._kwh_floor = {"daily": o_kwh, "weekly": w_kwh, "monthly": m_kwh, "yearly": y_kwh}

        def _pct_from_kwh(kwh: float) -> float:
            cap = self.capacity or 60.0
            return round(kwh / cap * 100.0, 1) if kwh > 0 else 0.0

        def _pct(trip_pct: float, kwh: float) -> float:
            # priorità al delta batteria reale dei viaggi, altrimenti kWh/capacità
            return trip_pct if trip_pct > 0 else _pct_from_kwh(kwh)

        # --- ricariche per periodo, derivate dai RECORD (fonte di verità) ----------
        # I meter live dipendono dallo stato wallbox "charging" nel polling: se salta,
        # costi ed energia restavano a 0. Qui si somma direttamente l'archivio ricariche.
        def _chg_date(c: dict) -> str:
            """Data 'effettiva' della ricarica per i totali di periodo.

            Se la ricarica attraversa la mezzanotte (es. 23:06 → 00:12) conta il giorno di FINE:
            l'energia è consegnata alla fine, così «oggi» la include.
            """
            d = str(c.get("data", ""))
            oi, of = str(c.get("ora_inizio", "")), str(c.get("ora_fine", ""))
            if d and oi and of and of < oi:
                try:
                    return (datetime.strptime(d, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
                except ValueError:
                    return d
            return d

        def _chg_sum(pred) -> tuple[float, float]:
            kwh = costo = 0.0
            for c in charges:
                if pred(_chg_date(c)):
                    kwh += _f(c.get("kwh"))
                    costo += _f(c.get("costo"))
            return round(kwh, 2), round(costo, 2)

        def _prev_week_key() -> str:
            iso = (now.date() - timedelta(days=7)).isocalendar()
            return "%s-W%02d" % (iso[0], iso[1])

        _pk = keys["monthly"]
        _prev_month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        _prev_year = str(now.year - 1)

        chg = {
            "daily": _chg_sum(lambda d: d == today_key),
            "yday": _chg_sum(lambda d: d == yday),
            "weekly": _chg_sum(lambda d: _week_key(d) == keys["weekly"]),
            "prev_week": _chg_sum(lambda d: _week_key(d) == _prev_week_key()),
            "monthly": _chg_sum(lambda d: d[:7] == _pk),
            "prev_month": _chg_sum(lambda d: d[:7] == _prev_month),
            "yearly": _chg_sum(lambda d: d[:4] == keys["yearly"]),
            "prev_year": _chg_sum(lambda d: d[:4] == _prev_year),
        }

        def _chg_src(pred, idx: int) -> float:
            return round(sum(_charge_split(c)[idx] for c in charges
                             if pred(_chg_date(c))), 2)

        def _chg_by_src(idx: int) -> dict[str, float]:
            return {
                "daily": _chg_src(lambda d: d == today_key, idx),
                "yday": _chg_src(lambda d: d == yday, idx),
                "weekly": _chg_src(lambda d: _week_key(d) == keys["weekly"], idx),
                "prev_week": _chg_src(lambda d: _week_key(d) == _prev_week_key(), idx),
                "monthly": _chg_src(lambda d: d[:7] == _pk, idx),
                "prev_month": _chg_src(lambda d: d[:7] == _prev_month, idx),
                "yearly": _chg_src(lambda d: d[:4] == keys["yearly"], idx),
                "prev_year": _chg_src(lambda d: d[:4] == _prev_year, idx),
            }

        _fv = _chg_by_src(0)    # fotovoltaico
        _bat = _chg_by_src(1)   # batteria di casa
        _pub = _chg_by_src(3)   # colonnine
        _prev_key = {"daily": "yday", "weekly": "prev_week",
                     "monthly": "prev_month", "yearly": "prev_year"}

        def _prev_of(p: str) -> tuple[float, float]:
            return chg[_prev_key[p]]

        # --- statistiche complessive ricariche (AC/DC, Casa/Pubblica) --------------
        cstats: dict[str, Any] = {
            "n": 0, "kwh": 0.0, "costo": 0.0, "durata_min": 0, "picco_kw": 0.0,
            "ac": {"n": 0, "kwh": 0.0}, "dc": {"n": 0, "kwh": 0.0},
            "casa": {"n": 0, "kwh": 0.0}, "pubblica": {"n": 0, "kwh": 0.0},
        }
        for c in charges:
            kwh_c = _f(c.get("kwh"))
            cstats["n"] += 1
            cstats["kwh"] += kwh_c
            cstats["costo"] += _f(c.get("costo"))
            cstats["durata_min"] += int(_f(c.get("durata_min")))
            cstats["picco_kw"] = max(cstats["picco_kw"],
                                     _f(c.get("potenza_max_kw")), _f(c.get("potenza_media_kw")))
            ad = c.get("ac_dc") or _ac_dc_from_power(
                c.get("potenza_max_kw"), c.get("potenza_media_kw"))
            grp = "dc" if ad == "DC" else "ac"
            cstats[grp]["n"] += 1
            cstats[grp]["kwh"] += kwh_c
            casa = str(c.get("tipo", "")) != "Pubblica"
            cstats["casa" if casa else "pubblica"]["n"] += 1
            cstats["casa" if casa else "pubblica"]["kwh"] += kwh_c
        for grp in ("ac", "dc", "casa", "pubblica"):
            cstats[grp]["kwh"] = round(cstats[grp]["kwh"], 2)
        cstats["kwh"] = round(cstats["kwh"], 2)
        cstats["costo"] = round(cstats["costo"], 2)
        cstats["picco_kw"] = round(cstats["picco_kw"], 2)
        cstats["prezzo_medio"] = round(cstats["costo"] / cstats["kwh"], 3) if cstats["kwh"] > 0 else 0.0
        cstats["durata_media_min"] = round(cstats["durata_min"] / cstats["n"], 0) if cstats["n"] else 0.0

        # --- consumi vs temperatura esterna (grafico a dispersione) ----------------
        # un punto per viaggio >= 3 km, con la temperatura esterna registrata all'arrivo
        consumi_temp = [
            {"d": str(t.get("data", "")),
             "t": round(_f(t.get("temp_est")), 1),
             "e": round(_f(t.get("kwh_per_100km")), 2)}
            for t in trips
            if _f(t.get("km")) >= 3 and _f(t.get("kwh_per_100km")) > 0
            and t.get("temp_est") is not None
        ][-500:]

        percorrenza = [
            {"nome": "Oggi", "pct": _pct(o_pct, o_kwh), "usati": o_kwh,
             "caricati": chg["daily"][0], "km": o_km, "fv": _fv["daily"],
             "batteria": _bat["daily"], "pubblica": _pub["daily"]},
            {"nome": "Ieri", "pct": _pct(i_pct, i_kwh), "usati": i_kwh,
             "caricati": chg["yday"][0], "km": i_km, "fv": _fv["yday"],
             "batteria": _bat["yday"], "pubblica": _pub["yday"]},
            {"nome": "Settimana", "usati": w_kwh,
             "caricati": chg["weekly"][0], "km": w_km, "fv": _fv["weekly"],
             "batteria": _bat["weekly"], "pubblica": _pub["weekly"]},
            {"nome": "Settimana prec.", "usati": 0.0,
             "caricati": chg["prev_week"][0], "km": 0.0, "fv": _fv["prev_week"],
             "batteria": _bat["prev_week"], "pubblica": _pub["prev_week"]},
            {"nome": "Mese", "usati": m_kwh,
             "caricati": chg["monthly"][0], "km": m_km, "fv": _fv["monthly"],
             "batteria": _bat["monthly"], "pubblica": _pub["monthly"]},
            {"nome": "Mese prec.", "usati": 0.0,
             "caricati": chg["prev_month"][0], "km": 0.0, "fv": _fv["prev_month"],
             "batteria": _bat["prev_month"], "pubblica": _pub["prev_month"]},
            {"nome": "Anno", "usati": y_kwh,
             "caricati": chg["yearly"][0], "km": y_km, "fv": _fv["yearly"],
             "batteria": _bat["yearly"], "pubblica": _pub["yearly"]},
            {"nome": "Anno prec.", "usati": 0.0,
             "caricati": chg["prev_year"][0], "km": 0.0, "fv": _fv["prev_year"],
             "batteria": _bat["prev_year"], "pubblica": _pub["prev_year"]},
        ]

        # --- storico mensile multi-anno (costo, ricaricati kWh, km) ---------------
        _ZERO_MESE = {"costo": 0.0, "kwh": 0.0, "km": 0.0, "fv": 0.0,
                      "batteria": 0.0, "pubblica": 0.0}
        mesi: dict[str, dict[str, dict[str, float]]] = {}
        for c in charges:
            d = str(c.get("data", ""))
            if len(d) >= 7:
                row = mesi.setdefault(d[:4], {}).setdefault(d[5:7], dict(_ZERO_MESE))
                row["costo"] += _f(c.get("costo"))
                row["kwh"] += _f(c.get("kwh"))
                _sp = _charge_split(c)
                row["fv"] += _sp[0]
                row["batteria"] += _sp[1]
                row["pubblica"] += _sp[3]
        for t in trips:
            d = str(t.get("data", ""))
            if len(d) >= 7:
                row = mesi.setdefault(d[:4], {}).setdefault(d[5:7], dict(_ZERO_MESE))
                row["km"] += _f(t.get("km"))
        for ym, km in self.store.data.get("monthly_km", {}).items():
            ym = str(ym)
            if len(ym) >= 7:
                row = mesi.setdefault(ym[:4], {}).setdefault(ym[5:7], dict(_ZERO_MESE))
                row["km"] = max(row["km"], _f(km))
        mesi_storico = {
            y: {m: {k: round(v, 2) for k, v in row.items()} for m, row in mm.items()}
            for y, mm in mesi.items()
        }

        charges_filtered = self._filter_charges(charges, now)
        report = self._build_report(now, keys, today_key)

        data: dict[str, Any] = {
            "available": sources_ok,
            "odometer": round(odometer, 1),
            "battery": round(battery, 1),
            "soc_start_oggi": self.today_rec.get("soc_start"),
            "range": round(rng, 1),
            "charging": charging,
            "charging_state": charging_raw,
            "plug": plug,
            "location": location,
            "capacity": self.capacity,
            "target_soc": target,
            # capacità EFFETTIVA (SOH): 1% = 0,564 kWh, come kwh_per_1pct —
            # con la nominale (0,6) questa entità smentiva quella a fianco
            "battery_kwh": round(battery * self._eff_capacity() / 100.0, 2),
            "eff_km_per_kwh": eff_km_kwh,
            "eff_kwh_100km": eff_kwh_100,
            "km": {p: {**self.km_meters[p].to_dict(), "value": self._km_shown(p)}
                   for p in PERIODS},
            # energia/costo per periodo dai RECORD: i meter live restano come "last"
            "wb_energy": {p: {"value": chg[p][0], "last": _prev_of(p)[0]} for p in PERIODS},
            "cost": {p: {"value": chg[p][1], "last": _prev_of(p)[1]} for p in PERIODS},
            "cost_total": round(self.cost_total, 2),
            "pct_daily": {k: v.to_dict() for k, v in self.pct_daily.items()},
            "kwh_batt": {
                p: {d: {**self.kwh_meters[p][d].to_dict(),
                        "value": (self._kwh_shown(p)
                                  if d == "down" else self.kwh_meters[p][d].value)}
                    for d in ("up", "down")}
                for p in PERIODS
            },
            "wb_power_kw": round(wb_power, 2),
            "wb_session_time": int(wb_sess_s),
            "wb_session_active": self._wb_sess_start is not None,
            "wb_state": wb_state,
            "tipo_ricarica": tipo_ricarica,
            "estimate": {
                "status": est_status,
                "tempo": tempo_hms,
                "minuti": minutes_left,
                "completion": completion,
                "kwh_needed": round(needed_kwh, 2),
                "costo_stimato": costo_stimato,
            },
            "trip": {
                "active": self.trip.active,
                "km": round(max(self.trip.mileage_now - self.trip.mileage_start, 0), 1),
                "battery_delta": round(max(self.trip.battery_start - self.trip.battery_now, 0), 1),
                "durata_min": int((time.time() - self.trip.ts_start) / 60) if self.trip.active else 0,
                "zona_partenza": self.trip.zone_start,
                "ts_inizio": datetime.fromtimestamp(self.trip.ts_start, self.trip.tz).isoformat()
                if self.trip.active
                else "",
            },
            "last_trip": ultimo_trip,
            "trips_recent": sorted(t30, key=lambda t: (t.get("data"), t.get("ora_inizio")), reverse=True)[:60],
            "stats_all": stats_all,
            "best_eff": best_eff,
            "kwh_per_1pct": kwh_per_1pct,
            "maintenance": {
                "items": manutenzioni[-50:],
                "n": len(manutenzioni),
                "costo_totale": costo_tagliandi,
                "ultimo_km": ultimo_tag_km,
                "prossimo_km": prossimo_tag_km,
                "intervallo": self.tagliando_intervallo,
            },
            "stats_7d": aggregate(t7),
            "stats_30d": aggregate(t30),
            "stats_90d": aggregate(t90),
            "days_grouped": group_by_day(sorted(t30, key=lambda t: t.get("data")))[-31:],
            "history_days": _merge_history(history, group_by_day(sorted(t30, key=lambda t: t.get("data")))[-31:]),
            "trips_oggi": len(trips_oggi_list),
            "km_oggi_trip": round(sum(_f(t.get("km")) for t in trips_oggi_list), 1),
            "charges_oggi": len(charges_oggi),
            "charges_mese": len(charges_mese),
            "last_charge": charges[-1] if charges else None,
            "savings": savings,
            "health": dict(self.store.data.get("health", {})),
            "mesi_storico": mesi_storico,
            "charges_filtered": charges_filtered,
            "charges_stats": cstats,
            "zones": self.zones(),
            "charges_by_zone": charges_filtered.get("per_zona", []),
            "consumi_temp": consumi_temp,
            "schedule": dict(self.store.data.get("schedule", {})),
            "notify_texts": dict(self.store.data.get("notify_texts") or {}),
            "gse": self._gse_info(),
            "report": report,
            "temp_out": temp_out,
            "drain_oggi_pct": round(_vamp_oggi, 1),
            "drain_oggi_kwh": round(_vamp_oggi * kwh_per_1pct, 2),
            "drain_ieri_pct": round(_vamp_ieri, 1),
            "drain_ieri_kwh": round(_vamp_ieri * kwh_per_1pct, 2),
            "drain_settimana_pct": round(_vamp_sett, 1),
            "drain_settimana_kwh": round(_vamp_sett * kwh_per_1pct, 2),
            "drain_mese_pct": round(_vamp_mese, 1),
            "drain_mese_kwh": round(_vamp_mese * kwh_per_1pct, 2),
            "co2": co2,
            "scadenze": scadenze,
            "zone_routes": zone_routes,
            "zone_best": zone_best,
            "zone_worst": zone_worst,
            "best_trip": best_trip,
            "worst_trip": worst_trip,
            "energia_casa_totale": energia_casa_tot,
            "energia_fv_totale": energia_fv_tot,
            "charges_by_type": by_type,
            "fv_mese": fv_mese,
            "percorrenza": percorrenza,
            "assicurazione": {
                "data": self.store.data.get("scadenze", {}).get("assicurazione", ""),
                "costo": self.assicurazione_costo,
            },
            "events": {
                "trip_opened": trip_opened,
                "trip_closed": closed_trip,
                "charge_started": started_charge,
                "charge_finished": finished_charge,
            },
        }
        self._maybe_backfill_geocode()
        await self._handle_charge_events(data["events"], data, now)
        await self._balance_solar(data, wb_state)
        await self._home_balance(wb_state)
        await self._apply_gse(wb_state, bool(data.get("charging")), data.get("battery", 100.0))
        data["balance"] = dict(self.store.data.get("counters", {}).get("balance_last", {}))
        data["home_balance"] = dict(self._home_last)
        # cronologia posizione (timeline nel pannello): registra i cambi di zona
        _loc = str(data.get("location") or "")
        if _loc and _loc != self._last_pos_loc:
            hist = self.store.data.setdefault("pos_history", [])
            hist.append({"ts": datetime.now().isoformat(timespec="seconds"),
                         "loc": self._zone_label(_loc)})
            del hist[:-200]
            self._last_pos_loc = _loc
            self.persist(force=True)
        data["pos_history"] = list(self.store.data.get("pos_history", []))
        # stato on/off automazioni: seed una volta (dopo il caricamento), poi IMPONI la scelta
        if not self._auto_restored and self._managed_auto_ids():
            self.save_auto_states()
            self._auto_restored = True
        if self._auto_restored:
            try:
                await self.async_restore_auto_states()
            except Exception:  # noqa: BLE001
                pass
        # shadow mode: un passo per poll, solo osservazione (nessun comando)
        self._shadow_tick(data, wb_delta, now)
        # riepilogo serale: qui, fuori dai blocchi condizionali (una volta al giorno)
        await self._check_daily_summary(now)
        # avviso "auto pronta" per la partenza tipica (serale + rete di sicurezza)
        await self._check_departure_ready(now)
        return data

    # ------------------------------------------------------------ fine ricarica
    def _restore_charge_session(self) -> None:
        """Riprende la sessione aperta prima di un riavvio di Home Assistant."""
        raw = self.store.data.get("charge_session")
        if self.charge_session is not None or not isinstance(raw, dict):
            return
        if not raw.get("start_ts"):
            return
        sess = dict(raw)
        # l'integrale della potenza riparte da adesso: il buco del riavvio non va contato
        sess["ts_last"] = time.time()
        self.charge_session = sess
        _LOGGER.info("Sessione di ricarica ripristinata dopo il riavvio (inizio %s)",
                     datetime.fromtimestamp(_f(sess.get("start_ts"))).strftime("%d/%m %H:%M"))

    def _finalize_charge(self, zone: str, battery: float) -> dict[str, Any]:
        s = self.charge_session
        assert s is not None
        durata_min = int((time.time() - s["start_ts"]) / 60)
        counter_end = self._wb_counter()
        total_end = self._wb_total_counter()
        z = (s.get("zone") or zone or "unknown").lower()
        if z == "home":
            tipo = "Casa"
        elif self.solar_zone and z == self.solar_zone:
            tipo = "Fotovoltaico"
        else:
            tipo = "Pubblica"
        # Spina scollegata a metà sessione → la wallbox stava erogando verso un'altra
        # auto: l'energia misurata NON è della nostra Uconnect, si ricade sul delta SoC.
        if s.get("plug_ok") is False:
            measured = 0.0
            accum = 0.0
        else:
            measured = _best_measured_delta((
                (s.get("counter_start"), counter_end),
                (s.get("total_start"), total_end),
            ))
            # i contatori fanno salti (reset, sessioni altrui): il delta passo-passo
            # della sessione è la misura più affidabile, si prende il migliore
            accum = max(_f(s.get("kwh_accum")), _f(s.get("wb_accum")))
        kwh, origine = _charge_energy(
            measured, accum, tipo, s.get("soc_start"), battery, self.capacity,
        )
        if origine == "casa_senza_misura":
            _LOGGER.warning(
                "Ricarica a casa senza misura wallbox: energia stimata dal SoC "
                "(mappa i contatori in Configura → Wallbox)"
            )
        zona_tariffa = str(s.get("zona_tariffa") or self._zone_for_session(
            None, None, z)) or ZONE_FUORI
        prezzo_rete = _f(s.get("prezzo"), self._zone_price(zona_tariffa))
        # costo integrato campione per campione: ogni kWh vale il prezzo del momento
        # in cui è passato. L'energia mai campionata (poller fermo, auto addormentata,
        # timeout cloud) va all'ultimo prezzo noto invece di sparire.
        _acc = 0.0 if s.get("plug_ok") is False else _f(s.get("cost_accum"))
        costo_int = cost_final(_acc, _f(s.get("kwh_priced")), kwh, prezzo_rete)
        # ripartizione per sorgente (solo ricariche a casa con sensore rete mappato)
        src_fv = src_bat = src_rete = 0.0
        _tot_src = _f(s.get("fv_accum")) + _f(s.get("bat_accum")) + _f(s.get("rete_accum"))
        split_ok = tipo == "Casa" and self.balance_grid_sensor and _tot_src > 0 and kwh > 0
        if split_ok:
            _sc = kwh / _tot_src
            src_fv = round(_f(s.get("fv_accum")) * _sc, 2)
            src_bat = round(_f(s.get("bat_accum")) * _sc, 2)
            src_rete = round(max(kwh - src_fv - src_bat, 0.0), 2)
        if costo_int is not None:
            costo = round(costo_int, 2)
        elif split_ok:
            # nessun campione utile: calcolo classico, prezzo letto a fine sessione
            costo = round(src_rete * prezzo_rete
                          + (src_fv + src_bat) * self.price_solar, 2)
        else:
            costo = round(kwh * prezzo_rete, 2)
        ts_start = datetime.fromtimestamp(s["start_ts"])
        record = {
            "id": s["id"],
            "data": ts_start.strftime("%Y-%m-%d"),
            "ora_inizio": ts_start.strftime("%H:%M"),
            "ora_fine": datetime.now().strftime("%H:%M"),
            "durata_min": durata_min,
            "kwh": round(kwh, 2),
            "soc_start": round(_f(s.get("soc_start")), 1),
            "soc_end": round(battery, 1),
            "potenza_media_kw": round(kwh / (durata_min / 60.0), 2) if durata_min > 5 else 0.0,
            "potenza_max_kw": round(_f(s.get("power_max_kw")), 2),
            "ac_dc": _ac_dc_from_power(_f(s.get("power_max_kw")),
                                       kwh / (durata_min / 60.0) if durata_min > 5 else 0.0),
            "costo": costo,
            "tipo": tipo,
            # zona tariffaria (nome, non id: rinominare non riscrive lo storico)
            "zona_tariffa": zona_tariffa,
            # posizione della ricarica (per la notifica di fine carica)
            "zona": self._zone_label(str(s.get("zone") or zone or "")),
            # GPS della ricarica (indirizzo risolto dopo via reverse-geocode, cache condivisa)
            "gps": dict(s.get("gps") or {}),
            # fine sessione (epoch): serve alla fusione dei frammenti della stessa ricarica
            "end_ts": int(time.time()),
        }
        if split_ok:
            record["src_fv"] = src_fv
            record["src_bat"] = src_bat
            record["src_rete"] = src_rete
        if origine is not None:
            record["stima"] = origine

        # --- salute batteria (solo ricariche a casa misurate dalla wallbox) -------
        delta_pct = battery - _f(s.get("soc_start"))
        wb_misurato = origine is None and kwh > 0
        if tipo == "Casa" and wb_misurato and delta_pct > 0.2:
            soh_ufficiale = max(self._setting_num("soh_official", 100.0), 50.0)
            teorica = delta_pct * self.capacity * (soh_ufficiale / 100.0) / 100.0
            eff = min(round(teorica / kwh * 100.0, 1), 100.0) if kwh > 0 else 0.0
            perdite = round(max(kwh - teorica, 0.0), 2)
            record["efficienza"] = eff
            record["perdite_kwh"] = perdite
            record["rete_kwh"] = round(kwh, 2)
            record["batteria_kwh"] = round(teorica, 2)
            health = self.store.data.setdefault("health", {})
            health["last_eff"] = eff
            health["last_perdite_kwh"] = perdite
            health["last_rete_kwh"] = round(kwh, 2)
            health["last_batteria_kwh"] = round(teorica, 2)
            health["last_delta_pct"] = round(delta_pct, 1)
            # stima SOH solo con una ricarica SIGNIFICATIVA (>=15%): sotto, il rapporto
            # kWh/% è troppo sensibile agli errori e può superare il 100%.
            if delta_pct >= 15:
                soh = round((kwh * 0.92 / delta_pct) * (100.0 / self.capacity) * 100.0, 1)
                health["soh_stimato"] = min(soh, 100.0)
            sessions = health.setdefault("sessions", [])
            sessions.append({
                "id": record["id"], "data": record["data"], "eff": eff,
                "perdite_kwh": perdite, "delta_pct": round(delta_pct, 1), "kwh": record["kwh"],
            })
            del sessions[:-100]

        # --- fusione ricariche frammentate: la wallbox può spezzare la STESSA ricarica ---
        # (load-balancing / surplus). Se la precedente è finita da poco (<20 min), stessa
        # zona, nessun viaggio nel mezzo e non è stata separata a mano → ESTENDI quella.
        merged_into = None
        _charges = self.store.data["charges"]
        if self.merge_charges and _charges:
            last = _charges[-1]
            if (not last.get("separata")
                    and _f(last.get("end_ts")) > 0
                    and 0 <= (record["end_ts"] - _f(last.get("end_ts"))) < CHARGE_MERGE_WINDOW_S
                    and str(last.get("zona", "")) == str(record.get("zona", ""))
                    and not self._trip_between(_f(last.get("end_ts")), s["start_ts"])):
                merged_into = self._merge_charge(last, record)
        if merged_into is None:
            _charges.append(record)
            self._queue_geocode_charge(record)
        # costo totale = somma delle ricariche registrate (fonte di verità, niente doppi conteggi)
        self.cost_total = round(sum(_f(c.get("costo")) for c in _charges), 2)
        self.charge_session = None
        self.store.data["charge_session"] = None
        self._charge_off_polls = 0
        self._charge_idle_since = 0.0
        self.persist(force=True)
        return merged_into or record

    def _trip_between(self, a: float, b: float) -> bool:
        """True se un viaggio è iniziato tra 'a' e 'b' (epoch): blocca la fusione."""
        lo, hi = (a, b) if a <= b else (b, a)
        for t in self.store.data.get("trips", []):
            ts = _f(t.get("id"))
            if ts > 0 and lo <= ts <= hi:
                return True
        return False

    def _merge_charge(self, last: dict[str, Any], rec: dict[str, Any]) -> dict[str, Any]:
        """Estende la ricarica 'last' con 'rec' (fusione di frammenti della stessa sessione)."""
        # tiene traccia dei frammenti originali: consente di "separare" (annullare la fusione)
        frags = last.get("_frammenti")
        if not frags:
            frags = [{k: v for k, v in last.items() if not k.startswith("_")}]
        frags.append({k: v for k, v in rec.items() if not k.startswith("_")})
        last["kwh"] = round(_f(last.get("kwh")) + _f(rec.get("kwh")), 2)
        last["costo"] = round(_f(last.get("costo")) + _f(rec.get("costo")), 2)
        last["durata_min"] = int(_f(last.get("durata_min"))) + int(_f(rec.get("durata_min")))
        last["ora_fine"] = rec.get("ora_fine") or last.get("ora_fine")
        last["end_ts"] = rec.get("end_ts")
        last["soc_end"] = rec.get("soc_end")
        last["potenza_max_kw"] = max(_f(last.get("potenza_max_kw")),
                                     _f(rec.get("potenza_max_kw")))
        if last["durata_min"] > 5:
            last["potenza_media_kw"] = round(last["kwh"] / (last["durata_min"] / 60.0), 2)
        for k in ("src_fv", "src_bat", "src_rete", "rete_kwh", "batteria_kwh"):
            if k in rec:
                last[k] = round(_f(last.get(k)) + _f(rec.get(k)), 2)
        last["_frammenti"] = frags
        return last

    # ------------------------------------------------------------- arricchimenti
    def _zone_label(self, raw: str) -> str:
        """Traduce lo stato del tracker (home/not_home/zona) nel nome leggibile della zona HA."""
        z = str(raw or "").strip()
        if not z:
            return "—"
        zone = self.hass.states.get(f"zone.{z}")
        if zone is not None:
            return str(zone.attributes.get("friendly_name") or z)
        if z == "home":
            home = self.hass.states.get("zone.home")
            return str((home.attributes.get("friendly_name") if home else None) or "Casa")
        if z in ("not_home", "unknown", "unavailable"):
            return "Fuori"
        return z.replace("_", " ").title()

    def _enrich_trip(self, record: dict[str, Any]) -> None:
        """Costo stimato, fonte ultima ricarica e DOPPIA VERIFICA con il GPS."""
        record["zona_partenza"] = self._zone_label(record.get("zona_partenza", ""))
        record["zona_arrivo"] = self._zone_label(record.get("zona_arrivo", ""))
        record["costo_stimato"] = round(_f(record.get("kwh_consumati")) * self._home_price(), 2)
        # temperatura esterna all'arrivo: serve al grafico "consumi vs temperatura"
        if record.get("temp_est") is None:
            _t = self._read_temp()
            if _t is not None:
                record["temp_est"] = round(_f(_t), 1)
        # doppia verifica: coordinate reali del tracker all'arrivo + posizione aggiornata
        gps = {}
        posizione_aggiornata = False
        loc_entity = self.opts.get(CONF_LOCATION_ENTITY)
        if loc_entity:
            st = self.hass.states.get(loc_entity)
            if st is not None:
                lat = st.attributes.get("latitude")
                lon = st.attributes.get("longitude")
                if lat is not None and lon is not None:
                    gps = {"lat": round(_f(lat), 5), "lon": round(_f(lon), 5)}
                try:
                    ultima = st.last_updated
                    if ultima is not None and ultima.timestamp() >= self.trip.ts_start:
                        posizione_aggiornata = True
                except Exception:  # noqa: BLE001
                    pass
        record["gps_arrivo"] = gps
        record["verifica_posizione"] = posizione_aggiornata
        record["verifica"] = (
            "ok" if posizione_aggiornata else "gps non aggiornato (cloud Uconnect in ritardo)"
        )
        carica_prec = ""
        for c in reversed(self.store.data["charges"]):
            if c.get("data", "") < record.get("data", "") or (
                c.get("data") == record.get("data")
                and str(c.get("ora_fine", "")) <= record.get("ora_inizio", "")
            ):
                carica_prec = str(c.get("tipo", ""))
                break
        record["carica_precedente"] = carica_prec

    # ------------------------------------------------------ reverse geocoding GPS
    def _queue_geocode(self, record: dict[str, Any]) -> None:
        """Avvia in background il reverse-geocoding partenza+arrivo (non blocca il ciclo)."""
        if not self.geocode_enabled:
            return
        if (record.get("luogo_partenza") and record.get("luogo_arrivo")
                and record.get("geo_lang") == self._geo_lang()):
            return
        if not (record.get("gps_partenza") or record.get("gps_arrivo")):
            return
        try:
            self.hass.async_create_task(self._geocode_trip(record))
        except RuntimeError:  # nessun event loop attivo
            pass

    # vocabolario FISSO degli errori di rete: mai host/IP/testo di sistema nel bundle
    _NET_ERROR_KINDS = ("timeout", "dns_failure", "connection_refused", "connection_reset",
                        "network_unreachable", "tls_failure", "http_4xx", "http_5xx",
                        "invalid_response", "unknown")

    @staticmethod
    def _classify_error(err: Exception) -> str:
        """Riconduce un errore di rete a una voce fissa (niente testo di sistema)."""
        name = type(err).__name__.lower()
        msg = str(err).lower()
        if "timeout" in name or "timeout" in msg or "timed out" in msg:
            return "timeout"
        if ("name or service" in msg or "nodename" in msg or "getaddrinfo" in msg
                or "resolver" in name or "gaierror" in name):
            return "dns_failure"
        if "certificate" in msg or "ssl" in name or "tls" in name or "cert" in msg:
            return "tls_failure"
        if "refused" in msg:
            return "connection_refused"
        if "reset" in msg:
            return "connection_reset"
        if "unreachable" in msg or "network is down" in msg or "no route" in msg:
            return "network_unreachable"
        if isinstance(err, ValueError) or "json" in name or "decode" in msg:
            return "invalid_response"
        return "unknown"

    def _note_geo(self, outcome: str, kind: str | None = None) -> None:
        """Registra l'esito della geocodifica (ok/none/error) per la diagnostica."""
        self.geocode_stats[outcome] = self.geocode_stats.get(outcome, 0) + 1
        self.geocode_last = outcome
        if kind:
            self.last_net_error = {
                "kind": kind if kind in self._NET_ERROR_KINDS else "unknown",
                "at": dt_util.now().isoformat(timespec="seconds"),
            }

    def _geo_lang(self) -> str:
        """Lingua dei toponimi = lingua di Home Assistant (prima era "it" fisso)."""
        return str(getattr(self.hass.config, "language", "") or "it").split("-")[0].lower()

    async def _reverse_geocode(self, lat: float, lon: float) -> dict[str, str]:
        """Coordinate → {via, citta, paese, label} via Nominatim/OSM, con cache su disco."""
        if not self.geocode_enabled:
            return {}
        lat4, lon4 = round(_f(lat), 4), round(_f(lon), 4)
        lang = self._geo_lang()
        key = f"{lat4},{lon4},{lang}"
        cache = self.store.data.setdefault("geocache", {})
        if key in cache:
            return cache[key]
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        url = ("https://nominatim.openstreetmap.org/reverse?format=jsonv2"
               f"&lat={lat4}&lon={lon4}&zoom=16&addressdetails=1&accept-language={lang}")
        await self._geo_throttle()  # condiviso da viaggi E ricariche (~1/1.1 s)
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(
                url, headers={"User-Agent": "uconnect-ev-center/1.0 (Home Assistant)"}, timeout=6
            ) as resp:
                if resp.status != 200:
                    self._note_geo("error", "http_5xx" if resp.status >= 500 else "http_4xx")
                    return {}
                js = await resp.json()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Reverse geocoding non riuscito: %s", err)
            self._note_geo("error", self._classify_error(err))
            return {}
        ad = js.get("address") or {}
        via = ad.get("road") or ad.get("pedestrian") or ad.get("suburb") or ""
        citta = (ad.get("city") or ad.get("town") or ad.get("village")
                 or ad.get("municipality") or ad.get("county") or "")
        paese = ad.get("country") or ""
        out = {"via": via, "citta": citta, "paese": paese,
               "label": ", ".join(p for p in (via, citta) if p)}
        self._note_geo("ok" if (via or citta or paese) else "none")
        cache[key] = out
        if len(cache) > 500:
            for k in list(cache)[: len(cache) - 500]:
                cache.pop(k, None)
        self.persist()
        return out

    async def _geocode_trip(self, record: dict[str, Any]) -> None:
        """Scrive via/città/paese di partenza e arrivo sul viaggio (best-effort)."""
        lang = self._geo_lang()
        got = False
        for gkey, lkey, pkey in (("gps_partenza", "luogo_partenza", "paese_partenza"),
                                 ("gps_arrivo", "luogo_arrivo", "paese_arrivo")):
            gps = record.get(gkey) or {}
            lat, lon = gps.get("lat"), gps.get("lon")
            if lat is None or lon is None:
                continue  # senza coordinate il toponimo esistente resta (e' tutto cio' che c'e')
            if record.get(lkey) and record.get("geo_lang") == lang:
                continue
            if record.get(lkey):
                record[lkey] = ""  # c'e' ma in un'altra lingua: rigeocodifica
            info = await self._reverse_geocode(lat, lon)
            if info:
                record[lkey] = info.get("label") or info.get("citta") or ""
                record[pkey] = info.get("paese") or ""
                got = True
        # la lingua si marca solo se almeno un toponimo è stato scritto: altrimenti il
        # record resterebbe con il testo vecchio e non verrebbe più riprovato
        if got:
            record["geo_lang"] = lang
        self.persist()

    async def _geo_throttle(self) -> None:
        """Spazia le richieste a Nominatim (~1/1.1 s) per non farsi bannare."""
        wait = 1.1 - (time.monotonic() - self._geo_last_ts)
        if wait > 0:
            await asyncio.sleep(wait)
        self._geo_last_ts = time.monotonic()

    def _queue_geocode_charge(self, record: dict[str, Any]) -> None:
        """Reverse-geocoding della POSIZIONE della ricarica (best-effort, non bloccante)."""
        if not self.geocode_enabled:
            return
        gps = record.get("gps") or {}
        if gps.get("lat") is None or gps.get("lon") is None:
            return  # senza coordinate il toponimo esistente resta (e' tutto cio' che c'e')
        lang = self._geo_lang()
        if record.get("luogo") and record.get("geo_lang") == lang:
            return
        if record.get("luogo"):
            record["luogo"] = ""  # presente ma in un'altra lingua: rigeocodifica
            record["paese"] = ""
        try:
            self.hass.async_create_task(self._geocode_charge(record))
        except RuntimeError:  # nessun event loop attivo
            pass

    async def _geocode_charge(self, record: dict[str, Any]) -> None:
        """Scrive luogo/paese della ricarica (cache CONDIVISA con i viaggi)."""
        gps = record.get("gps") or {}
        info = await self._reverse_geocode(gps.get("lat"), gps.get("lon"))
        if info:
            record["luogo"] = info.get("label") or info.get("citta") or ""
            record["paese"] = info.get("paese") or ""
            record["geo_lang"] = self._geo_lang()
            self.persist()

    def _maybe_backfill_geocode(self) -> None:
        """Rigeocodifica viaggi/ricariche quando cambia la lingua di Home Assistant.

        Gira una volta per lingua avviata: la cache e' gia' per lingua e il throttle
        Nominatim resta quello di `_reverse_geocode`.
        """
        if not self.geocode_enabled or self._geocode_busy:
            return
        if self._geocode_lang_done == self._geo_lang():
            return
        self.hass.async_create_task(self._geocode_backfill())

    def _geocode_pending(self, lang: str) -> int:
        """Quanti record hanno ancora bisogno di toponimi nella lingua `lang`."""
        n = 0
        for t in self.store.data.get("trips", []):
            if not (t.get("gps_partenza") or t.get("gps_arrivo")):
                continue
            if (t.get("geo_lang") == lang and t.get("luogo_partenza")
                    and t.get("luogo_arrivo")):
                continue
            n += 1
        for cc in self.store.data.get("charges", []):
            if not cc.get("gps"):
                continue
            if cc.get("geo_lang") == lang and cc.get("luogo"):
                continue
            n += 1
        return n

    async def _geocode_backfill(self) -> None:
        """Geocodifica i record senza toponimi o con lingua diversa, 1 alla volta (~1 req/s)."""
        lang = self._geo_lang()
        self._geocode_busy = True
        n = 0
        try:
            for t in self.store.data.get("trips", []):
                if not (t.get("gps_partenza") or t.get("gps_arrivo")):
                    continue
                if (t.get("geo_lang") == lang and t.get("luogo_partenza")
                        and t.get("luogo_arrivo")):
                    continue
                await self._geocode_trip(t)
                n += 1
                if n >= 120:
                    break
                await asyncio.sleep(1.1)
            for cc in self.store.data.get("charges", []):
                if not cc.get("gps"):
                    continue
                if cc.get("geo_lang") == lang and cc.get("luogo"):
                    continue
                await self._geocode_charge(cc)
                n += 1
                if n >= 160:
                    break
                await asyncio.sleep(1.1)
        finally:
            self._geocode_busy = False
        if n:
            _LOGGER.info("Geocoding: rielaborati %s record (%s)", n, lang)
        if self._geocode_pending(lang) == 0:
            self._geocode_lang_done = lang
        self.persist()

    def _filter_charges(self, charges: list[dict], now) -> dict[str, Any]:
        """Filtra le ricariche secondo i select tipo/periodo/anno e calcola i totali."""
        tipo = self._setting_opt("filtro_tipo", "Tutte")
        periodo = self._setting_opt("filtro_periodo", "Mese")
        mese = self._setting_opt("filtro_mese", "Tutti")
        anno = self._setting_opt("filtro_anno", "Tutti")
        d = now.date()
        num_mese = MESI_FILTRO.index(mese) if mese in MESI_FILTRO else 0  # 0 = Tutti
        # Se e' scelto un MESE preciso, quello decide la finestra. Prima veniva
        # ANDato col "dal 1 del mese corrente": un mese diverso da quello in
        # corso (es. Settembre a inizio Ottobre) restava SEMPRE vuoto.
        if num_mese:
            start = ""
        elif periodo == "Settimana":
            start = (d - timedelta(days=d.weekday())).isoformat()
        elif periodo == "Mese":
            start = d.replace(day=1).isoformat()
        elif periodo == "Anno":
            start = d.replace(month=1, day=1).isoformat()
        else:
            start = ""
        items = []
        tipi = {t.lower() for t in ZONE_TIPI}
        for c in charges:
            if tipo != "Tutte":
                if tipo.lower() in tipi:
                    # un nome zona uguale a un tipo noto: vince il tipo
                    if _norm_tipo(c.get("tipo")) != _norm_tipo(tipo):
                        continue
                elif self._zone_of(c) != tipo:
                    continue
            if anno != "Tutti" and str(c.get("data", ""))[:4] != anno:
                continue
            if num_mese and str(c.get("data", ""))[5:7] != f"{num_mese:02d}":
                continue
            if start and str(c.get("data", "")) < start:
                continue
            items.append(c)
        items.sort(key=lambda c: (str(c.get("data", "")), str(c.get("ora_inizio", ""))), reverse=True)
        per_zona: dict[str, dict[str, Any]] = {}
        for c in items:
            k = self._zone_of(c)
            row = per_zona.setdefault(k, {"zona": k, "n": 0, "kwh": 0.0, "costo": 0.0})
            row["n"] += 1
            row["kwh"] += _f(c.get("kwh"))
            row["costo"] += _f(c.get("costo"))
        return {
            "items": items[:300],
            "n": len(items),
            "kwh": round(sum(_f(c.get("kwh")) for c in items), 2),
            "costo": round(sum(_f(c.get("costo")) for c in items), 2),
            "tipo": tipo,
            "periodo": periodo,
            "mese": mese,
            "anno": anno,
            "per_zona": [
                {**r, "kwh": round(r["kwh"], 2), "costo": round(r["costo"], 2)}
                for r in sorted(per_zona.values(), key=lambda r: -r["kwh"])
            ],
        }

    def _build_report(self, now, keys: dict[str, str], today_key: str) -> dict[str, Any]:
        """Tabelle Generale / Settimanale / Mensile (costo, kWh caricati, km)."""
        charges = self.store.data["charges"]
        history = {d.get("data"): d for d in self.store.data["daily"]}
        arch_mese = self.store.data.get("monthly_km", {})

        costo_giorno: dict[str, float] = {}
        kwh_giorno: dict[str, float] = {}
        for c in charges:
            g = str(c.get("data", ""))
            if not g:
                continue
            costo_giorno[g] = costo_giorno.get(g, 0.0) + _f(c.get("costo"))
            kwh_giorno[g] = kwh_giorno.get(g, 0.0) + _f(c.get("kwh"))

        ieri = (now - timedelta(days=1)).strftime("%Y-%m-%d")
        mese_key = keys["monthly"]
        anno_key = keys["yearly"]

        def km_di(giorno: str) -> float:
            if giorno == today_key:
                return self._km_shown("daily")
            rec = history.get(giorno)
            return _f(rec.get("km")) if rec else 0.0

        def somma_per(mappa: dict, prefisso: str) -> float:
            return round(sum(v for g, v in mappa.items() if g[:7] == prefisso), 2)

        generale = [
            {"periodo": "Ieri", "costo": round(costo_giorno.get(ieri, 0.0), 2),
             "kwh": round(kwh_giorno.get(ieri, 0.0), 2),
             "km": round(_f(self.km_meters["daily"].last), 0)},
            {"periodo": "Oggi", "costo": round(costo_giorno.get(today_key, 0.0), 2),
             "kwh": round(kwh_giorno.get(today_key, 0.0), 2),
             "km": round(km_di(today_key), 0)},
            {"periodo": "Mese", "costo": somma_per(costo_giorno, mese_key),
             "kwh": somma_per(kwh_giorno, mese_key),
             "km": round(self._km_shown("monthly"), 0)},
            {"periodo": "Anno", "costo": somma_per(costo_giorno, anno_key),
             "kwh": somma_per(kwh_giorno, anno_key),
             "km": round(self._km_shown("yearly"), 0)},
        ]

        giorni_it = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
        lunedi = (now.date() - timedelta(days=now.weekday()))
        settimanale = []
        for i in range(7):
            g = (lunedi + timedelta(days=i)).isoformat()
            settimanale.append({
                "giorno": giorni_it[i], "data": g,
                "costo": round(costo_giorno.get(g, 0.0), 2),
                "kwh": round(kwh_giorno.get(g, 0.0), 2),
                "km": round(km_di(g), 0),
            })

        mesi_it = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
                   "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]
        # anno selezionato dal Filtro Anno (default: corrente)
        anno_sel = self._setting_opt("filtro_anno", str(now.year))
        if not (anno_sel.isdigit() and len(anno_sel) == 4):
            anno_sel = str(now.year)
        anno_corrente = str(now.year)
        mensile = []
        for m in range(1, 13):
            mk = "%s-%02d" % (anno_sel, m)
            if mk in arch_mese:
                # dall'archivio permanente (affidabile anche per anni passati)
                km_tot = _f(arch_mese.get(mk))
            else:
                km_tot = 0.0
                for g, rec in history.items():
                    if g[:7] == mk:
                        km_tot += _f(rec.get("km"))
                # il mese corrente dell'anno selezionato usa anche i dati live di oggi
                if mk == mese_key:
                    km_tot += self._km_shown("daily")
            mensile.append({
                "mese": mesi_it[m - 1],
                "anno": anno_sel,
                "costo": somma_per(costo_giorno, mk),
                "kwh": somma_per(kwh_giorno, mk),
                "km": round(km_tot, 0),
            })

        solare = []
        for m in range(1, 13):
            mk = "%s-%02d" % (anno_sel, m)
            casa = round(sum(_f(c.get("kwh")) for c in charges
                             if c.get("tipo") == "Casa" and str(c.get("data", ""))[:7] == mk), 2)
            fv = round(sum(_f(c.get("kwh")) for c in charges
                           if c.get("tipo") == "Fotovoltaico" and str(c.get("data", ""))[:7] == mk), 2)
            pub = round(sum(_f(c.get("kwh")) for c in charges
                            if c.get("tipo") == "Pubblica" and str(c.get("data", ""))[:7] == mk), 2)
            solare.append({"mese": mesi_it[m - 1], "casa": casa, "fv": fv,
                           "pubblica": pub, "tot": round(casa + fv + pub, 2)})
        return {"generale": generale, "settimanale": settimanale, "mensile": mensile,
                "solare": solare, "anno": anno_sel, "anno_corrente": anno_corrente}

    # ---------------------------------------------------------------- servizi
    def service_close_trip(self) -> dict[str, Any] | None:
        """Chiude subito il viaggio attivo."""
        if not self.trip.active:
            return None
        location = (_txt(self.hass, self.opts.get(CONF_LOCATION_ENTITY)) or "").lower()
        eff = _f(self.data.get("eff_kwh_100km")) if self.data else 0.0
        rec = self.trip.close(location, eff, __import__("time").time())
        if rec is not None:
            self.store.data["trips"].append(rec)
        self.persist(force=True)
        return rec

    def service_reset_counters(self, scope: str) -> None:
        """Reset dei contatori: km | energia | costi | viaggi | ricariche | all."""
        now = dt_util.now()
        keys = period_keys(now)
        odometer = _num(self.hass, self.opts.get(CONF_ODOMETER))

        if scope in ("km", "all"):
            for p in PERIODS:
                mm = self.km_meters[p]
                mm.value = 0.0
                mm.last = 0.0
                mm.key = keys[p]
                mm.baseline = odometer if odometer > 0 else None
            # i viaggi restano: senza spegnere il pavimento il reset non si vedrebbe
            self._floor_off = {p: keys[p] for p in PERIODS}
        if scope in ("energia", "all"):
            for p in PERIODS:
                wm = self.wb_meters[p]
                wm.value = 0.0
                wm.last = 0.0
                wm.key = keys[p]
                wm.ref_last = self._wb_counter()
                for d in ("up", "down"):
                    kd = self.kwh_meters[p][d]
                    kd.value = 0.0
                    kd.last = 0.0
                    kd.key = keys[p]
                    kd.ref_last = None
            self._kwh_floor_off = {p: keys[p] for p in PERIODS}
            for d in ("up", "down"):
                pd = self.pct_daily[d]
                pd.value = 0.0
                pd.last = 0.0
                pd.ref_last = None
        if scope in ("costi", "all"):
            for p in PERIODS:
                self.cost_meters[p] = _new_cost_meter()
            self.cost_total = 0.0
        if scope in ("viaggi", "all"):
            self.store.data["trips"] = []
            self.trip.active = False
        if scope in ("ricariche", "all"):
            self.store.data["charges"] = []
            self.charge_session = None
            self.store.data["charge_session"] = None
        self.persist(force=True)

    def service_add_manual_charge(self, kwh: float, costo: float, tipo: str,
                                  quando: datetime | None, descrizione: str = "",
                                  durata_min: float = 0.0, km: float = 0.0) -> dict[str, Any]:
        q = quando or dt_util.now()
        dur = round(float(durata_min or 0), 1)
        fine = q + timedelta(minutes=dur) if dur > 0 else q
        # id univoco: due ricariche nello stesso secondo non devono collidere
        rid = int(q.timestamp())
        _ids = {c.get("id") for c in self.store.data["charges"]}
        while rid in _ids:
            rid += 1
        record = {
            "id": rid,
            "data": q.strftime("%Y-%m-%d"),
            "ora_inizio": q.strftime("%H:%M"),
            "ora_fine": fine.strftime("%H:%M"),
            "durata_min": dur,
            "kwh": round(kwh, 2),
            "soc_start": 0.0,
            "soc_end": 0.0,
            "potenza_media_kw": 0.0,
            "costo": round(costo, 2),
            "km": round(max(0.0, _f(km)), 1),
            "tipo": _norm_tipo(tipo or "Manuale"),
            "note": str(descrizione or "").strip(),
            "manuale": True,
        }
        self.store.data["charges"].append(record)
        self.cost_total = round(
            sum(_f(c.get("costo")) for c in self.store.data["charges"]), 2
        )
        self.persist(force=True)
        return record

    def service_delete_charge(self, charge_id: int) -> bool:
        prima = len(self.store.data["charges"])
        self.store.data["charges"] = [
            c for c in self.store.data["charges"] if c.get("id") != charge_id
        ]
        self.cost_total = round(
            sum(_f(c.get("costo")) for c in self.store.data["charges"]), 2
        )
        self.persist(force=True)
        return len(self.store.data["charges"]) < prima

    def service_update_charge(self, charge_id: int, kwh: float | None = None,
                              costo: float | None = None, tipo: str | None = None,
                              durata_min: float | None = None, descrizione: str | None = None,
                              quando: datetime | None = None,
                              km: float | None = None) -> dict[str, Any] | None:
        """Modifica una ricarica esistente (solo i campi passati)."""
        rec = next((c for c in self.store.data["charges"] if c.get("id") == charge_id), None)
        if rec is None:
            return None
        if quando is not None:
            rec["data"] = quando.strftime("%Y-%m-%d")
            rec["ora_inizio"] = quando.strftime("%H:%M")
        if kwh is not None:
            rec["kwh"] = round(float(kwh), 2)
        if costo is not None:
            rec["costo"] = round(float(costo), 2)
        if km is not None:
            rec["km"] = round(max(0.0, float(km)), 1)
        if tipo is not None:
            rec["tipo"] = _norm_tipo(tipo)
        if descrizione is not None:
            rec["note"] = str(descrizione).strip()
        if durata_min is not None:
            rec["durata_min"] = round(float(durata_min), 1)
        # la potenza media va ricalcolata anche se cambia solo il kWh (o solo la durata)
        if kwh is not None or durata_min is not None:
            _dur = _f(rec.get("durata_min"))
            if _dur > 0 and _f(rec.get("kwh")) > 0:
                rec["potenza_media_kw"] = round(_f(rec.get("kwh")) / (_dur / 60), 2)
        # ora_fine = ora_inizio + durata (avvolgendo la mezzanotte)
        dur = _f(rec.get("durata_min"))
        try:
            hh, mm = str(rec.get("ora_inizio") or "00:00").split(":")[:2]
            if dur > 0:
                t1 = (int(hh) * 60 + int(mm) + int(round(dur))) % (24 * 60)
                rec["ora_fine"] = f"{t1 // 60:02d}:{t1 % 60:02d}"
            else:
                rec["ora_fine"] = rec.get("ora_inizio") or rec.get("ora_fine")
        except (ValueError, TypeError):
            pass
        self.cost_total = round(
            sum(_f(c.get("costo")) for c in self.store.data["charges"]), 2
        )
        self.persist(force=True)
        return rec

    def service_separate_charge(self, charge_id: int | None = None) -> int:
        """Separa una ricarica fusa nei frammenti originali. Senza id: l'ultima."""
        charges = self.store.data["charges"]
        idx = None
        if charge_id is not None:
            idx = next((i for i, c in enumerate(charges) if c.get("id") == charge_id), None)
        elif charges:
            idx = len(charges) - 1
        if idx is None:
            return 0
        rec = charges[idx]
        frags = rec.get("_frammenti")
        if frags and len(frags) > 1:
            for fr in frags:
                fr.pop("_frammenti", None)
                fr["separata"] = True  # evita che venga ri-fusa
            charges[idx:idx + 1] = frags
            n = len(frags)
        else:
            rec.pop("_frammenti", None)
            rec["separata"] = True
            n = 1
        self.cost_total = round(sum(_f(c.get("costo")) for c in charges), 2)
        self.persist(force=True)
        return n

    def service_delete_trip(self, trip_id: int) -> bool:
        prima = len(self.store.data["trips"])
        self.store.data["trips"] = [t for t in self.store.data["trips"] if t.get("id") != trip_id]
        self.persist(force=True)
        return len(self.store.data["trips"]) < prima

    def service_add_maintenance(self, data: str = "", km: float | None = None, costo: float = 0.0,
                                tipo: str = "Tagliando", note: str = "") -> dict[str, Any]:
        """Registra una manutenzione (data e/o km opzionali)."""
        from datetime import date as _date

        record = {
            "id": int(time.time()),
            "data": data or _date.today().isoformat(),
            "km": round(km, 0) if km else 0.0,
            "costo": round(costo, 2),
            "tipo": tipo or "Tagliando",
            "note": note or "",
        }
        self.store.data.setdefault("maintenance", []).append(record)
        self.store.data["maintenance"].sort(key=lambda m: m.get("data", ""))
        self.persist(force=True)
        return record

    def service_set_maintenance(self, tipo: str, km: float | None, data: str) -> dict[str, Any]:
        """Imposta la prossima scadenza per un tipo (tagliando/gomme): km e/o data."""
        scad = self.store.data.setdefault("scadenze", {})
        key = "gomme" if tipo == "gomme" else "tagliando"
        if km is not None:
            scad[f"{key}_km"] = float(km)
        else:
            scad.pop(f"{key}_km", None)
        if data:
            scad[f"{key}_data"] = data
        else:
            scad.pop(f"{key}_data", None)
        self.persist(force=True)
        return {k: v for k, v in scad.items() if k.startswith(key)}

    def service_delete_maintenance(self, maint_id: int) -> bool:
        prima = len(self.store.data.get("maintenance", []))
        self.store.data["maintenance"] = [
            m for m in self.store.data["maintenance"] if m.get("id") != maint_id
        ]
        self.persist(force=True)
        return len(self.store.data.get("maintenance", [])) < prima

    # ------------------------------------------------- scadenze / notifiche
    def service_renew_insurance(self, mesi: int = 12, data: str = "") -> str:
        """Rinnova l'assicurazione: da oggi +mesi oppure data specifica (YYYY-MM-DD)."""
        from datetime import date as _date

        if data:
            nuova = str(data)
        else:
            oggi = _date.today()
            m = oggi.month - 1 + int(mesi)
            anno = oggi.year + m // 12
            mese = m % 12 + 1
            nuova = ""
            for g in (oggi.day, 30, 28):
                try:
                    nuova = _date(anno, mese, g).isoformat()
                    break
                except ValueError:
                    continue
        scad = self.store.data.setdefault("scadenze", {})
        scad["assicurazione"] = nuova
        self.persist(force=True)
        return nuova

    def service_set_scadenza(self, nome: str, data: str) -> str:
        """Imposta una scadenza per nome: assicurazione|bollo|revisione|tagliando_data."""
        chiavi = {"assicurazione", "bollo", "revisione", "tagliando_data"}
        if nome not in chiavi:
            raise ValueError(f"nome deve essere uno di {chiavi}")
        scad = self.store.data.setdefault("scadenze", {})
        scad[nome] = data
        self.persist(force=True)
        return data

    def service_set_tagliando(self, mode: str, valore: str) -> str:
        """Modalità tagliando: 'km' (prossimo a km assoluti) o 'data' (YYYY-MM-DD)."""
        if mode not in ("km", "data"):
            raise ValueError("mode deve essere km o data")
        scad = self.store.data.setdefault("scadenze", {})
        scad["tagliando_mode"] = mode
        if mode == "km":
            scad["tagliando_km"] = float(valore)
        else:
            scad["tagliando_data"] = valore
        self.persist(force=True)
        return mode

    def service_set_low_soc_days(self, days: list[str]) -> list[str]:
        """Imposta i giorni della settimana dell'avviso batteria bassa."""
        validi = [d for d in (days or []) if d in WEEKDAYS]
        opts = dict(self.entry.options)
        opts[CONF_LOW_SOC_DAYS] = validi
        self.hass.config_entries.async_update_entry(self.entry, options=opts)
        self.low_soc_days = validi
        return validi

    def service_set_notify_service(self, value: str) -> str:
        """Salva il servizio notify nella config dell'integrazione (non nel browser)."""
        opts = dict(self.entry.options)
        opts[CONF_NOTIFY_SERVICE] = str(value or "").strip()
        self.hass.config_entries.async_update_entry(self.entry, options=opts)
        self.notify_service = opts[CONF_NOTIFY_SERVICE]
        return self.notify_service

    async def service_set_schedule(self, tipo: str, attivo: bool, inizio: str,
                                   fine: str, soc: int, modo: str, temperatura: int,
                                   giorni: list[str]) -> list[str]:
        """Salva il programma di ricarica/clima nello store.

        Nessun file YAML viene toccato: avvio, fermo e climatizzazione sono
        valutati dal coordinatore a ogni ciclo.
        """
        sel: dict = {
            "attivo": bool(attivo), "inizio": str(inizio), "fine": str(fine),
            # per la ricarica il SoC resta allineato all'obiettivo generale
            "soc": (int(round(self._setting_num("target", self.target_soc)))
                    if tipo == "ricarica" else int(soc or 0)),
            "modo": str(modo), "temperatura": int(temperatura or 0),
            "giorni": [d for d in (giorni or []) if d in WEEKDAYS],
        }
        self.store.data.setdefault("schedule", {})[tipo] = sel
        self.persist(force=True)
        # lo switch gate e' la fonte del fermo nel coordinatore: senza questo il
        # checkbox "Attivo" del pannello faceva partire la carica ma non la fermava.
        if tipo == "ricarica":
            gate = self.setting_ids.get("switch.charge_sched")
            if gate and self.hass.states.get(gate) is not None:
                await self.hass.services.async_call(
                    "switch", "turn_on" if attivo else "turn_off",
                    {"entity_id": gate}, blocking=False)
                self._sched_sync_done = True
        return [f"schedule.{tipo}"]

    async def async_sync_schedule_from_automation(self) -> None:
        """Riprende orario, giorni e SoC della carica programmata DALL'automazione esistente.

        Così le scelte NON si perdono dopo un aggiornamento/riavvio: se lo store non ha
        l'orario (o ha SoC 0), li legge dal trigger e dall'azione dell'automazione.
        """
        from homeassistant.config import AUTOMATION_CONFIG_PATH
        from homeassistant.util.yaml import load_yaml as _yaml_load

        from .dashboard import entry_name, slugify

        sch = self.store.data.setdefault("schedule", {})
        cur = dict(sch.get("ricarica") or {})
        path = self.hass.config.path(AUTOMATION_CONFIG_PATH)
        try:
            data = await self.hass.async_add_executor_job(_yaml_load, path)
        except Exception:  # noqa: BLE001
            return
        n = slugify(entry_name(self.entry))
        aid = f"uconnect_ev_center_{n}_programma_ricarica"
        autos = data if isinstance(data, list) else []
        for a in autos:
            if not (isinstance(a, dict) and a.get("id") == aid):
                continue
            trig = a.get("trigger") or a.get("triggers") or []
            if isinstance(trig, dict):
                trig = [trig]
            if not isinstance(trig, list):
                trig = []
            giorni: list[str] = []
            for c in (a.get("condition") or a.get("conditions") or []):
                if isinstance(c, dict) and c.get("weekday"):
                    wd = c["weekday"]
                    giorni = [wd] if isinstance(wd, str) else list(wd)
            # SoC obiettivo dall'azione number.set_value dell'automazione
            soc = 0
            for act in (a.get("action") or a.get("actions") or []):
                if isinstance(act, dict):
                    val = (act.get("data") or {}).get("value")
                    if val is not None:
                        try:
                            soc = int(float(val))
                        except (TypeError, ValueError):
                            pass
            for t in trig:
                at = str((t or {}).get("at") or "")[:5]
                if at:
                    cur["inizio"] = at
                    cur["giorni"] = giorni or cur.get("giorni", [])
                    if soc > 0:
                        cur["soc"] = soc
                    cur.setdefault("attivo", True)
                    cur.setdefault("fine", "")
                    cur.setdefault("modo", "cool")
                    cur.setdefault("temperatura", 0)
                    sch["ricarica"] = cur
                    self.persist(force=True)
                    _LOGGER.info("Carica programmata ripresa dall'automazione: %s · SoC %s%%",
                                 at, cur.get("soc"))
                    return

    async def async_cleanup_automations(self) -> None:
        """Segnala (senza toccare nulla) le automazioni legacy create in passato.

        automations.yaml e' SOLO in lettura: la notifica batteria bassa e quella di
        ricarica completata sono native, quindi le vecchie automazioni sono
        ridondanti ma le rimuove l'utente.
        """
        legacy: list[str] = []
        for st in self.hass.states.async_all("automation"):
            eid = st.entity_id
            name = str(st.attributes.get("friendly_name") or "").lower()
            if not ("uconnect ev center" in name or eid.startswith("automation.uconnect_ev_center_")):
                continue
            if any(k in eid or k in name for k in
                   ("_batteria_bassa", "batteria bassa", "promemoria collegamento",
                    "_programma_promemoria")):
                legacy.append(eid)
        if legacy:
            _LOGGER.warning(
                "Automazioni legacy non piu' necessarie (notifiche native): %s. "
                "Puoi eliminarle da Impostazioni > Automazioni.",
                ", ".join(sorted(legacy)),
            )

    def _managed_auto_ids(self) -> list[str]:
        """Automazioni create dall'integrazione (per nome o entity_id)."""
        out: list[str] = []
        for s in self.hass.states.async_all("automation"):
            name = str(s.attributes.get("friendly_name") or "").lower()
            if "uconnect ev center" in name or "uconnect_ev_center" in s.entity_id:
                out.append(s.entity_id)
        return out

    def save_auto_states(self) -> None:
        """Seed iniziale: memorizza lo stato on/off delle automazioni gestite (una volta)."""
        states: dict[str, str] = {}
        for eid in self._managed_auto_ids():
            s = self.hass.states.get(eid)
            if s is not None:
                states[eid] = s.state
        if states and not self.store.data.get("auto_states"):
            self.store.data["auto_states"] = states
            self.persist()

    async def async_restore_auto_states(self) -> None:
        """IMPONE lo stato on/off scelto dall'utente: quelle spente restano spente.

        Gira a ogni ciclo (lo store è la fonte di verità): così HA non può riaccenderle
        al refresh/riavvio/update.
        """
        saved = self.store.data.setdefault("auto_states", {})
        # le automazioni che ricaricano l'integrazione partono SPENTE: un reload
        # a metà notte/mezzogiorno non deve essere il comportamento di base.
        seeded = False
        for st in self.hass.states.async_all("automation"):
            if "reload" in st.entity_id and st.entity_id not in saved:
                saved[st.entity_id] = "off"
                seeded = True
        if seeded:
            self.persist(force=True)
        for eid, stt in saved.items():
            if stt not in ("on", "off"):
                continue
            cur = self.hass.states.get(eid)
            if cur is not None and cur.state != stt:
                await self.hass.services.async_call(
                    "automation", "turn_on" if stt == "on" else "turn_off",
                    {"entity_id": eid}, blocking=False)

    async def service_set_auto_state(self, entity_id: str, state: str) -> None:
        """Accende/spegne un'automazione e MEMORIZZA la scelta (così non si riattiva più)."""
        saved = dict(self.store.data.get("auto_states") or {})
        saved[entity_id] = "on" if state == "on" else "off"
        self.store.data["auto_states"] = saved
        self.persist(force=True)
        # i servizi automation sono turn_on/turn_off: passare "on"/"off" produce
        # "La servizia automation.off non e stata trovata"
        await self.hass.services.async_call(
            "automation", "turn_on" if saved[entity_id] == "on" else "turn_off",
            {"entity_id": entity_id}, blocking=False)

    async def _enable_automation(self, alias: str) -> None:
        """Accende l'automazione (id derivato dall'alias) e lo segnala nel log."""
        from .dashboard import entry_name, slugify

        eid = f"automation.{slugify(alias)}"
        st = self.hass.states.get(eid)
        if st is None:
            _LOGGER.warning("Automazione non trovata (%s): controlla che automations.yaml "
                            "sia incluso in configuration.yaml", eid)
            return
        if st.state == "on":
            return
        try:
            await self.hass.services.async_call(
                "automation", "turn_on", {"entity_id": eid}, blocking=False)
            _LOGGER.info("Automazione attivata: %s", eid)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Attivazione automazione fallita (%s): %s", eid, err)

    async def _check_notifications(self, scadenze: list[dict], oggi) -> None:
        """Invia una notifica al giorno se una scadenza rientra nel preavviso."""
        if not self.notify_service or not scadenze:
            return
        if not self._switch_on("notify_scadenze"):
            return
        # invio a partire dall'ora scelta (default 00:00 = al primo ciclo dopo mezzanotte)
        if oggi.strftime("%H:%M") < self._setting_time("notify_scadenze_time",
                                                       DEFAULT_NOTIFY_SCADENZE_TIME):
            return
        counters = self.store.data["counters"]
        today_key = oggi.strftime("%Y-%m-%d")
        if counters.get("last_notify") == today_key:
            return
        def _arrived(s):
            km = s.get("km")
            if km is None:
                return True
            try:
                return float(str(km).replace(",", ".")) <= 0
            except (TypeError, ValueError):
                return True
        # non notificare km-scadenze se restano km mancanti, anche se "giorni" stimati e' 0
        vicine = [s for s in scadenze if s["giorni"] <= self.notify_days and _arrived(s)]
        if not vicine:
            return
        righe = "\n".join(f"• {s['nome']}: {s['data']} (tra {s['giorni']} gg)" for s in vicine)
        await self._send_notify("🚗 Uconnect EV Center — Scadenze",
                                f"Scadenze in arrivo:\n{righe}")
        counters["last_notify"] = today_key
        self.persist(force=True)

    # testi predefiniti delle notifiche native, per lingua di Home Assistant
    _NOTIFY_DEFAULTS = {
        "it": {
            "charge_title": "🔋 Ricarica completata",
            "charge_body": "📍 Zona: {zona}\n⚡ Energia: {kwh} kWh\n🕐 Tempo: {minuti} min\n"
                           "📊 Batteria: {soc_start}% → {soc_end}%\n💰 Costo stimato: {costo} €",
            "low_title": "⚠️ Batteria bassa",
            "low_body": "Batteria al {batteria}% ({autonomia} km).\nCollega la wallbox!",
            "sum_title": "📊 Riepilogo giornaliero",
            "sum_km": "Km oggi: {km} km",
            "sum_energy": "Energia consumata oggi: {kwh} kWh",
            "sum_cost": "Costo totale energia oggi (stimato, tariffa casa): {costo} €",
            "sum_cons": "Consumo: {cons} kWh/100km · Costo/km: {costkm} €/km",
            "ready_title": "🚗 Auto pronta per domani",
            "ready_body": "Partenza tipica di {km} km: batteria al {soc}%, mancano {kwh} kWh. Attacca la spina stasera.",
            "ready_body_unk": "Partenza tipica di {km} km: batteria al {soc}%, mancano {kwh} kWh. Controlla che l'auto sia in carica.",
            "ready_now_title": "🔌 Carica ora",
            "ready_now_body": "Tra poco parti: mancano {kwh} kWh (batteria al {soc}%). Avvia la ricarica adesso.",
            "test_title": "🧪 Notifica di prova",
            "test_body": "Prova \"{tipo}\": {dettagli}",
        },
        "en": {
            "charge_title": "🔋 Charging complete",
            "charge_body": "📍 Area: {zona}\n⚡ Energy: {kwh} kWh\n🕐 Time: {minuti} min\n"
                           "📊 Battery: {soc_start}% → {soc_end}%\n💰 Estimated cost: {costo} €",
            "low_title": "⚠️ Low battery",
            "low_body": "Battery at {batteria}% ({autonomia} km).\nPlug in the wallbox!",
            "sum_title": "📊 Daily summary",
            "sum_km": "Km today: {km} km",
            "sum_energy": "Energy used today: {kwh} kWh",
            "sum_cost": "Total energy cost today (estimated, home tariff): {costo} €",
            "sum_cons": "Consumption: {cons} kWh/100km · Cost/km: {costkm} €/km",
            "ready_title": "🚗 Ready to leave tomorrow",
            "ready_body": "Typical trip of {km} km: battery at {soc}%, {kwh} kWh missing. Plug in tonight.",
            "ready_body_unk": "Typical trip of {km} km: battery at {soc}%, {kwh} kWh missing. Check the car is charging.",
            "ready_now_title": "🔌 Charge now",
            "ready_now_body": "You leave soon: {kwh} kWh missing (battery {soc}%). Start charging now.",
            "test_title": "🧪 Test notification",
            "test_body": "Test \"{tipo}\": {dettagli}",
        },
        "fr": {
            "charge_title": "🔋 Recharge terminée",
            "charge_body": "📍 Zone : {zona}\n⚡ Énergie : {kwh} kWh\n🕐 Durée : {minuti} min\n"
                           "📊 Batterie : {soc_start}% → {soc_end}%\n💰 Coût estimé : {costo} €",
            "low_title": "⚠️ Batterie faible",
            "low_body": "Batterie à {batteria}% ({autonomia} km).\nBranchez la wallbox !",
            "sum_title": "📊 Résumé quotidien",
            "sum_km": "Km aujourd'hui : {km} km",
            "sum_energy": "Énergie consommée aujourd'hui : {kwh} kWh",
            "sum_cost": "Coût total de l'énergie aujourd'hui (estimé, tarif maison) : {costo} €",
            "sum_cons": "Consommation : {cons} kWh/100km · Coût/km : {costkm} €/km",
            "ready_title": "🚗 Voiture prête demain",
            "ready_body": "Trajet type de {km} km : batterie à {soc}%, {kwh} kWh manquants. Branchez ce soir.",
            "ready_body_unk": "Trajet type de {km} km : batterie à {soc}%, {kwh} kWh manquants. Vérifiez que la voiture charge.",
            "ready_now_title": "🔌 Chargez maintenant",
            "ready_now_body": "Départ prochain : {kwh} kWh manquants (batterie {soc}%). Lancez la charge maintenant.",
            "test_title": "🧪 Notification de test",
            "test_body": "Test \"{tipo}\" : {dettagli}",
        },
        "es": {
            "charge_title": "🔋 Recarga completada",
            "charge_body": "📍 Zona: {zona}\n⚡ Energía: {kwh} kWh\n🕐 Tiempo: {minuti} min\n"
                           "📊 Batería: {soc_start}% → {soc_end}%\n💰 Coste estimado: {costo} €",
            "low_title": "⚠️ Batería baja",
            "low_body": "Batería al {batteria}% ({autonomia} km).\n¡Conecta la wallbox!",
            "sum_title": "📊 Resumen diario",
            "sum_km": "Km hoy: {km} km",
            "sum_energy": "Energía consumida hoy: {kwh} kWh",
            "sum_cost": "Coste total de la energía hoy (estimado, tarifa casa): {costo} €",
            "sum_cons": "Consumo: {cons} kWh/100km · Coste/km: {costkm} €/km",
            "ready_title": "🚗 Coche listo mañana",
            "ready_body": "Trayecto típico de {km} km: batería al {soc}%, faltan {kwh} kWh. Conecta esta noche.",
            "ready_body_unk": "Trayecto típico de {km} km: batería al {soc}%, faltan {kwh} kWh. Comprueba que el coche esté cargando.",
            "ready_now_title": "🔌 Carga ahora",
            "ready_now_body": "Sales pronto: faltan {kwh} kWh (batería al {soc}%). Empieza a cargar ahora.",
            "test_title": "🧪 Notificación de prueba",
            "test_body": "Prueba \"{tipo}\": {dettagli}",
        },
        "de": {
            "charge_title": "🔋 Ladung abgeschlossen",
            "charge_body": "📍 Bereich: {zona}\n⚡ Energie: {kwh} kWh\n🕐 Dauer: {minuti} min\n"
                           "📊 Batterie: {soc_start}% → {soc_end}%\n💰 Geschätzte Kosten: {costo} €",
            "low_title": "⚠️ Batterie schwach",
            "low_body": "Batterie bei {batteria}% ({autonomia} km).\nWallbox anschließen!",
            "sum_title": "📊 Tageszusammenfassung",
            "sum_km": "Km heute: {km} km",
            "sum_energy": "Heute verbrauchte Energie: {kwh} kWh",
            "sum_cost": "Gesamtkosten Energie heute (geschätzt, Haustarif): {costo} €",
            "sum_cons": "Verbrauch: {cons} kWh/100km · Kosten/km: {costkm} €/km",
            "ready_title": "🚗 Morgen bereit",
            "ready_body": "Typische Fahrt von {km} km: Akku bei {soc}%, {kwh} kWh fehlen. Heute Abend einstecken.",
            "ready_body_unk": "Typische Fahrt von {km} km: Akku bei {soc}%, {kwh} kWh fehlen. Prüfen, ob das Auto lädt.",
            "ready_now_title": "🔌 Jetzt laden",
            "ready_now_body": "Du fährst bald: {kwh} kWh fehlen (Akku {soc}%). Jetzt laden starten.",
            "test_title": "🧪 Testbenachrichtigung",
            "test_body": "Test \"{tipo}\": {dettagli}",
        },
    }

    def _notify_text(self, key: str) -> str:
        """Testo di notifica: quello scelto dall'utente, altrimenti il default per lingua."""
        custom = (self.store.data.get("notify_texts") or {}).get(key)
        if custom:
            return str(custom)
        lang = str(getattr(self.hass.config, "language", "en") or "en")[:2].lower()
        return self._NOTIFY_DEFAULTS.get(lang, self._NOTIFY_DEFAULTS["en"]).get(key, "")

    def service_set_notify_texts(self, texts: dict[str, str]) -> dict[str, str]:
        """Salva i testi delle notifiche native (editabili dal pannello)."""
        cur = dict(self.store.data.get("notify_texts") or {})
        for k, v in (texts or {}).items():
            if k in ("charge_title", "charge_body", "low_title", "low_body"):
                cur[k] = str(v or "").strip()
        self.store.data["notify_texts"] = cur
        self.persist(force=True)
        return cur

    async def _notify_charge_finished(self, rec: dict[str, Any]) -> None:
        """Notifica nativa di fine ricarica (prima era un'automazione in YAML)."""
        if not self._switch_on("notify_end"):
            return
        vals = {
            "zona": rec.get("zona") or "—",
            "kwh": round(_f(rec.get("kwh")), 2),
            "minuti": int(_f(rec.get("durata_min"))),
            "soc_start": rec.get("soc_start", "—"),
            "soc_end": rec.get("soc_end", "—"),
            "costo": round(_f(rec.get("costo")), 2),
        }

        def _fmt(text: str) -> str:
            try:
                return text.format(**vals)
            except (KeyError, IndexError, ValueError):
                return text

        await self._send_notify(self._notify_text("charge_title"),
                                _fmt(self._notify_text("charge_body")))

    # --- notifiche: riepilogo giornaliero e prove dal pannello -------------------
    NOTIFY_TEST_TYPES = ("cs", "cc", "lb", "sum", "dead", "bal", "sol",
                         "gse_stop", "gse_go", "auto_start")
    # valori finti per i placeholder di ogni messaggio di prova
    NOTIFY_TEST_SAMPLES = {
        "cs": {"zona": "Casa", "kwh": 12.4, "minuti": 95, "soc_start": 42,
               "soc_end": 78, "costo": 3.1},
        "cc": {"zona": "Casa", "kwh": 18.2, "minuti": 130, "soc_start": 40,
               "soc_end": 80, "costo": 4.55},
        "lb": {"batteria": 12, "autonomia": 45},
        "sum": {"km": 9.0, "kwh": 1.8, "costo": 0.45, "cons": 16.62, "costkm": 0.042},
        "dead": {"batteria": 3, "autonomia": 8, "ore": 6},
        "bal": {"kwh": 2.4, "minuti": 35, "soc": 66},
        "sol": {"kwh": 3.1, "minuti": 50, "soc": 71},
        "gse_stop": {"kwh": 1.2, "minuti": 20, "soc": 58},
        "gse_go": {"kwh": 4.6, "minuti": 70, "soc": 83},
        "auto_start": {"kwh": 0.9, "minuti": 12, "soc": 55},
    }

    def _tr(self, key: str, vals: dict[str, Any]) -> str:
        """Testo con i placeholder sostituiti; se non combaciano torna il grezzo.

        Senza il try/except una notifica di prova crasha appena l'utente cambia
        un placeholder dal pannello.
        """
        text = self._notify_text(key)
        try:
            return text.format(**vals)
        except (KeyError, IndexError, ValueError):
            return text

    def _notify_test_body(self, tipo: str) -> tuple[str, str]:
        """(titolo, corpo) del messaggio di prova per il tipo richiesto."""
        vals = dict(self.NOTIFY_TEST_SAMPLES.get(tipo) or {})
        if tipo == "sum":
            righe = [self._tr(k, vals) for k in
                     ("sum_km", "sum_energy", "sum_cost", "sum_cons")]
            return self._tr("sum_title", vals), "\n".join(r for r in righe if r)
        if tipo == "lb":
            return self._tr("low_title", vals), self._tr("low_body", vals)
        if tipo in ("cs", "cc"):
            # qui esiste un solo messaggio di ricarica (fine): la prova lo usa
            return self._tr("charge_title", vals), self._tr("charge_body", vals)
        # tipi senza un testo dedicato in questa integrazione: riga generica con i valori
        dettagli = ", ".join(f"{k}={v}" for k, v in vals.items()) or "—"
        return (self._tr("test_title", {"tipo": tipo}),
                self._tr("test_body", {"tipo": tipo, "dettagli": dettagli}))

    async def service_test_notification(self, tipo: str) -> bool:
        """Invia una notifica di prova con valori finti. False se il tipo non esiste."""
        tipo = str(tipo or "").strip().lower()
        if tipo not in self.NOTIFY_TEST_TYPES:
            return False
        title, body = self._notify_test_body(tipo)
        await self._send_notify(title, body)
        return True

    async def _check_daily_summary(self, oggi: datetime) -> None:
        """Riepilogo giornaliero dall'ora scelta (switch notify_daily): km, energia, costo, consumo."""
        if not self.notify_service or not self._switch_on("notify_daily"):
            return
        if oggi.strftime("%H:%M") < self._setting_time("notify_summary_time",
                                                       DEFAULT_NOTIFY_SUMMARY_TIME):
            return
        data_oggi = oggi.date().isoformat()
        counters = self.store.data.setdefault("counters", {})
        if str(counters.get("last_summary") or "") == data_oggi:
            return
        km = _f(self._km_shown("daily"))
        if km <= 0.5:
            km = _f((self.data or {}).get("km_oggi_trip"))
        kwh = abs(_f(self._kwh_shown("daily")))
        if km <= 0.5 or kwh <= 0:
            return
        cons = round(kwh / km * 100, 2)
        costo = round(kwh * self._home_price(), 2)
        costo_km = round(costo / km, 3)
        vals = {"km": round(km, 1), "kwh": round(kwh, 2), "costo": costo,
                "cons": cons, "costkm": costo_km}
        righe = [self._tr(k, vals) for k in
                 ("sum_km", "sum_energy", "sum_cost", "sum_cons")]
        await self._send_notify(self._tr("sum_title", vals),
                                "\n".join(r for r in righe if r))
        counters["last_summary"] = data_oggi
        self.persist(force=True)

    # ------------------------------------------- partenze apprese / auto pronta
    def _refresh_departures(self) -> None:
        """Statistiche di partenza per giorno della settimana: al massimo all'ora."""
        ts = time.time()
        if self._dep_stats is not None and ts - self._dep_ts < 3600:
            return
        self._dep_ts = ts
        daily = list(self.store.data.get("daily") or [])
        oggi = str((self.today_rec or {}).get("data") or "")
        if oggi and all(str(d.get("data") or "") != oggi for d in daily):
            daily.append(self.today_rec)   # il giorno corrente non e' ancora in archivio
        self._dep_stats = weekday_stats(
            list(self.store.data.get("trips") or []), daily, now=datetime.now(),
            charges=list(self.store.data.get("charges") or []))

    @property
    def dep_need(self):
        """Quanta energia serve per la partenza tipica del giorno corrente."""
        stat = (self._dep_stats or {}).get(datetime.now().weekday())
        soc = _num(self.hass, self.opts.get(CONF_BATTERY_LEVEL), 0.0)
        if not 0 < soc <= 100:
            soc = None                     # SoC ignoto: si parte da vuoto
        return need_for(stat, self.reserve_km, soc, self.capacity,
                        stat.consumption if stat else None)

    @staticmethod
    def _ready_vals(need, soc: float) -> dict[str, Any]:
        return {"km": need.km, "kwh": need.charge_kwh, "soc": int(round(soc)),
                "fonte": need.source}

    async def _check_departure_ready(self, now: datetime) -> None:
        """Avviso serale "auto pronta" e, entro 3 ore dalla partenza, "carica ora"."""
        if not self.notify_service or not self._switch_on("notify_ready"):
            return
        if self._dep_stats is None:
            return
        stat = self._dep_stats.get(now.weekday())
        if stat is None or stat.samples < MIN_SAMPLES:
            return                          # pochi campioni: niente da dichiarare
        soc = _num(self.hass, self.opts.get(CONF_BATTERY_LEVEL), 0.0)
        if not 0 < soc <= 100:
            return                          # SoC ignoto: non si inventa un avviso
        plug = self._plug_connected()
        if plug:
            return                          # gia' collegata: non serve avvisare
        need = self.dep_need
        if need.charge_kwh <= 1.0:
            return                          # la batteria basta gia': niente da fare
        counters = self.store.data.setdefault("counters", {})
        vals = self._ready_vals(need, soc)

        # rete di sicurezza: entro 3 ore dalla partenza, se manchia energia
        dep = next_departure(now, self._dep_stats, reserve_km=self.reserve_km)
        if dep is not None and 0 <= (dep - now).total_seconds() <= 3 * 3600:
            ultimo = str(counters.get("last_ready_now") or "")
            scaduto = True
            if ultimo:
                try:
                    scaduto = (now - datetime.fromisoformat(ultimo)).total_seconds() > 3 * 3600
                except ValueError:
                    scaduto = True
            if scaduto:
                await self._send_notify(self._tr("ready_now_title", vals),
                                        self._tr("ready_now_body", vals))
                counters["last_ready_now"] = now.isoformat(timespec="seconds")
                self.persist(force=True)
            return

        rt = str(self.entry.options.get(CONF_NOTIFY_READY_TIME, self.entry.data.get(CONF_NOTIFY_READY_TIME, DEFAULT_NOTIFY_READY_TIME)) or "21:00")
        try:
            rh, rm = (int(x) for x in rt.split(":")[:2])
        except Exception:
            rh, rm = 21, 0
        if (now.hour, now.minute) < (rh, rm):  # ora notifica auto pronta configurabile
            return
        if str(counters.get("last_ready") or "") == now.date().isoformat():
            return
        # spina ignota: testo neutro, non si afferma che l'auto sia scollegata
        body = "ready_body" if plug is False else "ready_body_unk"
        await self._send_notify(self._tr("ready_title", vals), self._tr(body, vals))
        counters["last_ready"] = now.date().isoformat()
        self.persist(force=True)

    def _shadow_tick(self, data: dict[str, Any], energy_kwh: float, now: datetime) -> None:
        """Registra intenzione vs realta' del quartod'ora: nessun comando, solo log."""
        soc = _f(data.get("battery"), 0.0)
        charging = bool(data.get("charging"))
        plugged = self._plug_connected()
        if plugged is None or not 0 < soc <= 100:
            decision = None                  # spina/SoC ignoti: nessuna prova
        else:
            sc = (self.store.data.get("schedule", {}) or {}).get("ricarica") or {}
            attivo = bool(sc.get("attivo"))
            if attivo and self._setting_opt("charge_sched_mode",
                                            self.charge_sched_mode) == "orario":
                giorni = [d for d in (sc.get("giorni") or []) if d in WEEKDAYS]
                oggi_ok = not giorni or WEEKDAYS[now.weekday()] in giorni
                plan = oggi_ok and _in_window(
                    now.strftime("%H:%M"),
                    str(sc.get("inizio") or "") or self.charge_start_time,
                    str(sc.get("fine") or "") or self.charge_stop_time)
            else:
                plan = attivo
            decision = decide(soc=soc, target_soc=data.get("target_soc"),
                              plugged=plugged, charging=charging, plan_window=plan)
        log = ShadowLog(self.store.data.get("shadow"))
        if log.update(now, decision, charging, energy_kwh):
            self.store.data["shadow"] = log.to_dict()
            self.persist(force=True)

    async def _send_notify(self, title: str, message: str) -> None:
        """Invia una notifica tramite il servizio notify configurato."""
        if not self.notify_service:
            return
        service = self.notify_service.split(".", 1)[-1] if "." in self.notify_service else self.notify_service
        try:
            await self.hass.services.async_call(
                "notify", service, {"title": title, "message": message}, blocking=True,
            )
            _LOGGER.info("Notifica inviata via %s", self.notify_service)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Notifica fallita (%s): %s — ritento senza title", self.notify_service, err)
            try:
                await self.hass.services.async_call(
                    "notify", service, {"message": f"{title}\n{message}"}, blocking=False,
                )
            except Exception as err2:  # noqa: BLE001
                _LOGGER.warning("Notifica fallback fallita (%s): %s", self.notify_service, err2)

    def _switch_on(self, key: str) -> bool:
        entity_id = self.setting_ids.get(f"switch.{key}")
        if entity_id:
            st = self.hass.states.get(entity_id)
            if st is not None:
                return st.state == "on"
        return False

    async def _wb_charge(self, avvia: bool, battery: float = 0.0) -> None:
        """Avvia/ferma la carica tramite la WALLBOX (switch o button).

        - switch: turn_on per avviare, turn_off per fermare
        - button: press (toggle) — usato solo se non c'è uno switch
        - fallback: number target di carica Uconnect (stop portando il target al SoC attuale)
        """
        ent = self.charge_start_button  # avvio (switch/button wallbox)
        # per FERMARE: stop dedicato, poi target Uconnect, e SOLO in ultimo luogo il
        # button di avvio (ripremuto NON ferma)
        target_ent = ent if avvia else (self.wb_stop_switch or self.charge_target_number or ent)
        try:
            domain = target_ent.split(".")[0] if target_ent else ""
            if target_ent and domain == "switch":
                await self.hass.services.async_call(
                    "switch", "turn_on" if avvia else "turn_off",
                    {"entity_id": target_ent}, blocking=False,
                )
                _LOGGER.info("Carica programmata: wallbox %s", "avviata" if avvia else "fermata")
                return
            if target_ent and domain == "button":
                await self.hass.services.async_call(
                    "button", "press", {"entity_id": target_ent}, blocking=False,
                )
                _LOGGER.info("Carica programmata: pulsante %s premuto",
                             "avvio" if avvia else "stop")
                return
            # fallback: target Uconnect (solo per lo stop)
            if not avvia and self.charge_target_number:
                await self.hass.services.async_call(
                    "number", "set_value",
                    {"entity_id": self.charge_target_number, "value": max(int(battery), 0)},
                    blocking=False,
                )
                _LOGGER.info("Carica programmata: target Uconnect impostato a %s%%", int(battery))
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Comando carica programmata fallito: %s", err)

    def _gse_info(self) -> dict[str, Any]:
        """Stato della sperimentazione GSE per il pannello."""
        if not self.gse_enabled:
            return {}
        attivo = self._switch_on("gse")
        info: dict[str, Any] = {
            "attivo": attivo,
            "fascia": f"{self.gse_start}–{self.gse_end}",
            "kw_piena": self.gse_kw_max,
            "kw_ridotta": self.gse_kw_ridotta,
            "domenica": self.gse_domenica,
        }
        if attivo:
            kw = self._gse_limite_kw(dt_util.now())
            info["kw_adesso"] = kw
            info["in_fascia"] = kw >= self.gse_kw_max
        return info

    def _gse_limite_kw(self, now) -> float:
        """Potenza consentita dalla sperimentazione GSE in questo momento."""
        if self.gse_domenica and now.weekday() == 6:      # domenica
            return self.gse_kw_max
        if self.gse_holiday:
            st = self.hass.states.get(self.gse_holiday)
            if st is not None and st.state == "on":       # festivo
                return self.gse_kw_max
        hhmm = now.strftime("%H:%M")
        s, e = self.gse_start, self.gse_end
        dentro = (s <= hhmm or hhmm < e) if s > e else (s <= hhmm < e)
        return self.gse_kw_max if dentro else self.gse_kw_ridotta

    async def _apply_gse(self, wb_state: str, charging: bool, battery: float = 100.0) -> None:
        """Sperimentazione GSE: limita la CASA al budget, fermando/riprendendo l'auto.

        Fascia a potenza piena: da `gse_start` a `gse_end` nei feriali, tutta la domenica
        (e i festivi se mappati). Fuori fascia: potenza ridotta. Se nemmeno il minimo
        della wallbox (6 A) sta sotto il budget, la ricarica viene FERMATA e riprende solo
        se i consumi restano bassi per 30 minuti, in fascia e sotto il SoC obiettivo.
        """
        if not self.gse_enabled or not self._switch_on("gse"):
            return
        ent = self.opts.get(CONF_WB_MAX_CURRENT)
        if not ent:
            return
        kw = self._gse_limite_kw(dt_util.now())
        # la soglia GSE e' sulla CASA: dal budget (con tolleranza) tolgo il resto dei
        # consumi (casa totale - wallbox), altrimenti wallbox + casa sfonda il tetto.
        budget_w = kw * 1000.0 * GSE_TOLERANCE
        avail_w = budget_w
        house_w: float | None = None
        if self.home_power_sensor:
            st_home = self.hass.states.get(self.home_power_sensor)
            if st_home is not None and st_home.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                house_w = _f(st_home.state)
                if str(st_home.attributes.get("unit_of_measurement") or "").lower().startswith("kw"):
                    house_w *= 1000.0
                other_w = max(house_w - self._wb_power_kw() * 1000.0, 0.0)
                avail_w = max(budget_w - other_w, 0.0)
        min_w = 6.0 * self.gse_wpa                          # minimo fisico wallbox (6 A)
        if avail_w < min_w:
            # nemmeno il minimo sta sotto il budget: FERMA la ricarica (una volta sola)
            if not getattr(self, "_gse_paused", False):
                self._gse_paused = True
                self._gse_ok_since = None
                await self._wb_charge(False, battery)
                await self._send_notify(
                    "⛔ GSE: ricarica sospesa",
                    f"Casa {round(house_w or 0)} W + wallbox 6 A > {round(budget_w)} W.\n"
                    "Riprende se i consumi restano bassi 30 min (in fascia).")
            return
        # margine sufficiente: gestisci la ripresa dopo 30 min sotto soglia
        if getattr(self, "_gse_paused", False):
            now_t = time.time()
            if not self._gse_resume_ok(battery):
                self._gse_ok_since = None
            elif getattr(self, "_gse_ok_since", None) is None:
                self._gse_ok_since = now_t
            elif now_t - self._gse_ok_since >= 1800:
                self._gse_ok_since = None
                self._gse_paused = False
                if wb_state not in WALLBOX_CHARGING_STATES:
                    await self._press_start()
                    await self._send_notify(
                        "▶️ GSE: ricarica ripresa",
                        "Consumi sotto soglia da 30 minuti.")
        if wb_state not in WALLBOX_CHARGING_STATES and not charging:
            return
        amps = max(int(round(avail_w / self.gse_wpa)), 6)
        cur = _num(self.hass, str(ent), None)
        if cur is not None and abs(cur - amps) < 0.5:
            return                                        # già corretto: nessuna chiamata
        try:
            await self.hass.services.async_call(
                "number", "set_value", {"entity_id": ent, "value": amps}, blocking=False)
            _LOGGER.info("Sperimentazione GSE: %.1f kW → %s A", kw, amps)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("GSE: impostazione corrente fallita: %s", err)

    def _gse_resume_ok(self, battery: float) -> bool:
        """La ricarica puo' riprendere: in fascia impostata e sotto il SoC obiettivo."""
        sc = (self.store.data.get("schedule", {}) or {}).get("ricarica") or {}
        avvio = str(sc.get("inizio") or "") or self._setting_time(
            "charge_start_time", self.charge_start_time)
        fine = str(sc.get("fine") or "") or self._setting_time(
            "charge_stop_time", self.charge_stop_time)
        target = self.target_soc
        if battery is None or battery >= target:
            return False
        return _in_window(dt_util.now().strftime("%H:%M"), avvio, fine)

    async def _balance_solar(self, data: dict[str, Any], wb_state: str) -> None:
        """Bilanciamento solare dinamico (adattato dall'automazione utente).

        Ogni ciclo: surplus disponibile = esportazione rete (+ eventuale scarica
        batteria se inclusa). Corregge gli ampere della wallbox per mantenere
        il prelievo da rete ~0, con isteresi di 1 A e pausa minima 60 s.
        """
        if not self._switch_on("balance"):
            return
        if wb_state not in WALLBOX_CHARGING_STATES or not self.balance_grid_sensor:
            return
        max_entity = self.opts.get(CONF_WB_MAX_CURRENT)
        if not max_entity:
            _LOGGER.warning("Bilanciamento: mappa il number corrente wallbox in configurazione")
            return
        now_t = time.time()
        if now_t - self._balance_last_change < 60:
            return

        st_grid = self.hass.states.get(self.balance_grid_sensor)
        if st_grid is None or st_grid.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return
        grid_w = _f(st_grid.state)
        if self.balance_invert_grid:
            grid_w = -grid_w
        surplus = -grid_w  # positivo = stai esportando
        batteria_prima = False
        soc_bat = None
        if self.balance_battery_soc_sensor:
            st_soc = self.hass.states.get(self.balance_battery_soc_sensor)
            if st_soc is not None and st_soc.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                soc_bat = _f(st_soc.state)
        priorita = self._setting_num("battery_priority", self.battery_priority_min)
        if soc_bat is not None and soc_bat < priorita:
            batteria_prima = True  # la batteria di casa deve caricarsi PRIMA dell'auto
        if self.balance_include_battery and self.balance_battery_sensor and not batteria_prima:
            st_bat = self.hass.states.get(self.balance_battery_sensor)
            if st_bat is not None and st_bat.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                # "Batteria solo senza sole" (switch): di giorno, col sole, l'auto va a SOLARE PURO.
                # La scarica batteria entra nel surplus solo quando la rete sta IMPORTANDO.
                if not self._switch_on("battery_night_only") or grid_w > 0:
                    surplus += _f(st_bat.state)  # scarica batteria >0 aggiunge al surplus

        amps_att = _num(self.hass, max_entity, 16.0)
        amps_min = self._setting_num("balance_min_amps", DEFAULT_MIN_AMPS)
        amps_max = self._setting_num("balance_max_amps", DEFAULT_MAX_AMPS)

        # deadband 100 W per evitare oscillazioni
        correzione = round(surplus / self.balance_wpa) if abs(surplus) > 100 else 0
        nuovi = min(max(amps_att + correzione, amps_min), amps_max)
        nuovi = float(round(nuovi))

        self.store.data.setdefault("counters", {})["balance_last"] = {
            "surplus_w": round(surplus), "ampere": nuovi,
            "rete_w": round(grid_w), "ts": datetime.now().strftime("%H:%M:%S"),
            "batteria_prima": batteria_prima, "soc_batteria": soc_bat,
        }
        if nuovi == amps_att:
            return

        try:
            await self.hass.services.async_call(
                "number", "set_value",
                {"entity_id": max_entity, "value": nuovi}, blocking=False,
            )
            self._balance_last_change = now_t
            _LOGGER.info("Bilanciamento solare: %s A → %s A (surplus %s W)",
                         amps_att, nuovi, round(surplus))
            if self._switch_on("notify_start"):
                await self._send_notify(
                    "☀️ Bilanciamento solare",
                    f"Rete: {round(grid_w)} W · Surplus: {round(surplus)} W\n"
                    f"Ampere: {amps_att} A → {nuovi} A",
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Bilanciamento: impostazione ampere fallita: %s", err)

    async def _home_balance(self, wb_state: str) -> None:
        """Bilanciamento casalingo: abbassa la wallbox se il consumo casa sale troppo.

        Soglie derivate dal contatore dichiarato: alta = potenza contatore,
        bassa = 80%. Isteresi temporale: 10 min sopra → ampere ridotti,
        15 min sotto → ampere ripristinati. Adattato dalle automazioni utente.
        """
        if not self._switch_on("home_balance") or not self.home_power_sensor:
            return
        # con la GSE attiva il tetto lo calcola _apply_gse (casa+wallbox, budget e
        # tolleranza): il bilanciamento casa non deve rialzare gli ampere oltre quel
        # limite (prima riportava a "max_amps" 25 A mentre la GSE era a 3 kW).
        if self._switch_on("gse"):
            return
        if wb_state not in WALLBOX_CHARGING_STATES:
            self._home_hi_since = self._home_lo_since = None
            return
        max_entity = self.opts.get(CONF_WB_MAX_CURRENT)
        if not max_entity:
            return
        st = self.hass.states.get(self.home_power_sensor)
        if st is None or st.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return
        w = _f(st.state)
        unit = str(st.attributes.get("unit_of_measurement") or "").lower()
        if unit.startswith("kw"):  # sensore in kW → W
            w *= 1000.0
        hi = self.home_meter_kw * 1000.0
        lo = hi * 0.8
        now_t = time.time()
        self._home_last = {"w": round(w), "hi": round(hi), "lo": round(lo)}
        if w > hi:
            self._home_lo_since = None
            if self._home_hi_since is None:
                self._home_hi_since = now_t
            elif now_t - self._home_hi_since >= 600:
                self._home_hi_since = None
                await self._set_wb_amps(
                    max_entity, self.home_reduce_amps,
                    f"consumo casa {round(w)} W > {round(hi)} W per 10 min")
        elif w < lo:
            self._home_hi_since = None
            if self._home_lo_since is None:
                self._home_lo_since = now_t
            elif now_t - self._home_lo_since >= 900:
                self._home_lo_since = None
                await self._set_wb_amps(
                    max_entity, self.home_max_amps,
                    f"consumo casa {round(w)} W < {round(lo)} W per 15 min")
        else:
            self._home_hi_since = self._home_lo_since = None

    async def _set_wb_amps(self, entity: str, amps: float, motivo: str) -> None:
        """Imposta la corrente wallbox solo se diversa (tolleranza 0.5 A)."""
        cur = _num(self.hass, entity, None)
        if cur is not None and abs(cur - amps) < 0.5:
            return
        try:
            await self.hass.services.async_call(
                "number", "set_value", {"entity_id": entity, "value": amps},
                blocking=False,
            )
            _LOGGER.info("Bilanciamento casa: wallbox a %s A (%s)", amps, motivo)
            await self._send_notify(
                "🏠 Bilanciamento casa",
                f"Wallbox: {cur} A → {amps} A\n{motivo}",
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Bilanciamento casa: impostazione fallita: %s", err)

    async def _handle_charge_events(self, events: dict[str, Any], data: dict[str, Any],
                                    now) -> None:
        """Notifiche avvio/fine ricarica + promemoria + carica programmata."""
        # --- avvio / fine ricarica ------------------------------------------------
        if events.get("charge_started") and self._switch_on("notify_start"):
            zona = data.get("tipo_ricarica", "")
            nome_auto = self.entry.data.get(CONF_NAME) or self.entry.options.get(CONF_NAME) or self.entry.title or "Auto"
            await self._send_notify(
                "? Ricarica avviata",
                f"La {nome_auto} si sta caricando.\n"
                f"Tipo: {zona}\nBatteria: {data.get('battery')}%"
            )
        # notifica di FINE ricarica: NATIVA (testi modificabili dal pannello).
        if events.get("charge_finished") and self._switch_on("notify_end"):
            rec = events["charge_finished"] or {}
            await self._notify_charge_finished(rec)

        # --- promemoria batteria bassa a casa --------------------------------------
        soglia = self._setting_num("low_soc", self.low_soc_threshold)
        inizio = self._setting_time("low_soc_start", self.low_soc_start)
        fine = self._setting_time("low_soc_end", self.low_soc_end)
        if self._switch_on("low_soc") and not data.get("charging"):
            hhmm = now.strftime("%H:%M")
            dentro = inizio <= hhmm <= fine if inizio <= fine else (hhmm >= inizio or hhmm <= fine)
            counters = self.store.data["counters"]
            today_key = now.strftime("%Y-%m-%d")
            if (dentro and WEEKDAYS[now.weekday()] in self.low_soc_days
                    and (data.get("location") or "") == "home"
                    and data.get("battery", 100) <= soglia
                    and counters.get("last_low_notify") != today_key):
                _vals = {"batteria": data.get("battery"), "autonomia": data.get("range")}

                def _lb(text: str) -> str:
                    try:
                        return text.format(**_vals)
                    except (KeyError, IndexError, ValueError):
                        return text

                await self._send_notify(self._notify_text("low_title"),
                                        _lb(self._notify_text("low_body")))
                counters["last_low_notify"] = today_key
                self.persist(force=True)

        # --- carica programmata (orario o percentuale) ------------------------------
        # gate SOLO sullo switch: l'opzione charge_sched_enabled non compare in
        # nessuno schema del config flow (resta sempre False), quindi il fermo a
        # SoC obiettivo / a fine finestra non partiva MAI e la carica arrivava a 100%.
        # sincronizzazione una tantum: se il programma salvato e' "attivo" (cosi'
        # nasce l'automazione di avvio) ma lo switch gate e' ancora spento, il fermo
        # non partirebbe mai. Lo accendo da qui, cosi' basta aggiornare l'integrazione.
        if not getattr(self, "_sched_sync_done", False):
            self._sched_sync_done = True
            gate = self.setting_ids.get("switch.charge_sched")
            sc = (self.store.data.get("schedule", {}) or {}).get("ricarica") or {}
            if gate and "attivo" in sc and self.hass.states.get(gate) is not None:
                if bool(sc.get("attivo")) and not self._switch_on("charge_sched"):
                    await self.hass.services.async_call(
                        "switch", "turn_on", {"entity_id": gate}, blocking=False)
                    _LOGGER.info("Carica programmata: gate acceso dal programma salvato")
        if not self._switch_on("charge_sched"):
            return
        if not (self.wb_stop_switch or self.charge_start_button):
            return
        charging = bool(data.get("charging"))
        battery = data.get("battery", 100.0)
        hhmm = now.strftime("%H:%M")

        mode = self._setting_opt("charge_sched_mode", self.charge_sched_mode)
        # Orari dalla programmazione salvata (vista Automazioni), altrimenti default;
        # il SoC obiettivo e' SEMPRE quello generale (number.*_obiettivo_ricarica).
        _sc_prog = (self.store.data.get("schedule", {}) or {}).get("ricarica") or {}
        avvio_ora_s = str(_sc_prog.get("inizio") or "") or self._setting_time("charge_start_time", self.charge_start_time)
        stop_ora_s = str(_sc_prog.get("fine") or "") or self._setting_time("charge_stop_time", self.charge_stop_time)
        target = self.target_soc

        # AVVIO e FERMO li valuta il coordinatore (niente automazioni scritte in YAML).
        # Il marker per finestra evita di premere il pulsante a ogni poll.
        giorni = [d for d in (_sc_prog.get("giorni") or []) if d in WEEKDAYS]
        oggi_ok = not giorni or WEEKDAYS[now.weekday()] in giorni
        counters = self.store.data["counters"]
        if mode == "orario":
            in_window = _in_window(hhmm, avvio_ora_s, stop_ora_s)
            win_key = f"{now.strftime('%Y-%m-%d')}|{avvio_ora_s}|{stop_ora_s}"
            if in_window and oggi_ok and not charging and battery < target:
                if counters.get("last_sched_start") != win_key:
                    await self._wb_charge(True, battery)
                    counters["last_sched_start"] = win_key
                    self.persist(force=True)
                    _LOGGER.info("Carica programmata: avvio (%s-%s)", avvio_ora_s, stop_ora_s)
            # stop: fuori dalla finestra OPPURE SoC obiettivo raggiunto
            if charging and (not in_window or battery >= target):
                await self._wb_charge(False, battery)
        else:  # percentuale: carica fino al SoC obiettivo, una volta al giorno
            day_key = now.strftime("%Y-%m-%d")
            if oggi_ok and not charging and battery < target:
                if counters.get("last_sched_start") != day_key:
                    await self._wb_charge(True, battery)
                    counters["last_sched_start"] = day_key
                    self.persist(force=True)
                    _LOGGER.info("Carica programmata: avvio a SoC %s%%", int(target))
            if charging and battery >= target:
                await self._wb_charge(False, battery)

    async def _press_start(self) -> None:
        try:
            await self.hass.services.async_call(
                "button", "press", {"entity_id": self.charge_start_button}, blocking=False,
            )
            _LOGGER.info("Carica programmata: avvio inviato")
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Avvio carica programmata fallito: %s", err)

    async def _set_target_stop(self, battery: float) -> None:
        """Ferma la carica portando il target al SoC attuale."""
        if not self.charge_target_number:
            return
        try:
            await self.hass.services.async_call(
                "number", "set_value",
                {"entity_id": self.charge_target_number, "value": max(int(battery), 0)},
                blocking=False,
            )
            _LOGGER.info("Carica programmata: target impostato a %s%%", int(battery))
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Stop carica programmata fallito: %s", err)

    async def service_refresh_car(self) -> list[str]:
        """Forza la rilettura dal cloud Uconnect (posizione, odometro, batteria, autonomia…).

        Utile quando la posizione/lo stato restano indietro: chiede a HA di aggiornare
        le entità dell'auto (l'integrazione Uconnect ufficiale rifà il poll dal cloud).
        """
        ents = [
            self.opts.get(CONF_ODOMETER), self.opts.get(CONF_BATTERY_LEVEL),
            self.opts.get(CONF_RANGE), self.opts.get(CONF_CHARGING_ENTITY),
            self.opts.get(CONF_PLUG_ENTITY), self.opts.get(CONF_LOCATION_ENTITY),
        ]
        ents = [e for e in ents if e and self.hass.states.get(e) is not None]
        if not ents:
            return []
        try:
            await self.hass.services.async_call(
                "homeassistant", "update_entity", {"entity_id": ents}, blocking=False)
            _LOGGER.info("Aggiornamento auto forzato: %s", ", ".join(ents))
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Aggiornamento auto forzato fallito: %s", err)
        return ents

    async def service_export_data(self) -> dict[str, Any]:
        """Tutto lo store (viaggi, ricariche, storico, contatori) in un solo JSON."""
        base = self.hass.config.path(EXPORT_DIR)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(base, f"uconnect_ev_center_data_{stamp}.json")
        payload = {"version": 1, "domain": DOMAIN,
                   "data": copy.deepcopy(self.store.data)}

        def _write() -> None:
            os.makedirs(base, exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=1, default=str)

        await self.hass.async_add_executor_job(_write)
        _LOGGER.info("Export dati scritto in %s", path)
        return {"path": path, "json": payload,
                "trips": len(self.store.data["trips"]),
                "charges": len(self.store.data["charges"]),
                "daily": len(self.store.data["daily"])}

    def service_import_data(self, raw: Any) -> dict[str, int]:
        """Sostituisce i dati dell'entry con quelli di un export (JSON)."""
        counts = self.store.apply_data(raw)
        self.cost_total = round(
            sum(_f(c.get("costo")) for c in self.store.data["charges"]), 2)
        self.persist(force=True)
        _LOGGER.warning("Import dati: %s", counts)
        return counts

    async def service_export_csv(self) -> str:
        """Esporta viaggi e ricariche in CSV dentro config/uconnect_ev_center_export."""
        base = self.hass.config.path(EXPORT_DIR)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        trips_path = os.path.join(base, f"{self.entry.entry_id[:8]}_trips_{stamp}.csv")

        def _write() -> str:
            os.makedirs(base, exist_ok=True)
            fields = ["id", "data", "ora_inizio", "ora_fine", "durata_min", "km",
                      "mileage_inizio", "mileage_fine", "batteria_inizio", "batteria_fine",
                      "batteria_delta", "kwh_consumati", "kwh_per_100km",
                      "zona_partenza", "zona_arrivo"]
            with open(trips_path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                for row in self.store.data["trips"]:
                    writer.writerow(row)
            return trips_path

        return await self.hass.async_add_executor_job(_write)
