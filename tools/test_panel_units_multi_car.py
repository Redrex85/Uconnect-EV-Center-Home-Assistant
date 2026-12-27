"""Self-check: unita' tabella ricariche, modifica ricarica e costi casa.

    py -3 tools/test_panel_units_multi_car.py

Bug 1: nella tabella ricariche kWh/kW non avevano unita' e la modifica di una
ricarica riscriveva l'ora a mezzogiorno.
Bug 1: le ricariche a casa registrate senza pinza rete restavano a 0 €.

Il sistema multi-auto basato sul registro entita' di Renault NON e' applicabile
qui: il pannello Uconnect risolve gli id con _pfx/_eid/_car e il config flow
forza nomi di entry unici, quindi non serve entry_id.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components" / "uconnect_ev_center"
PANEL = (COMP / "www" / "uconnect-ev-center-panel.js").read_text(encoding="utf-8")
COORD = (COMP / "coordinator.py").read_text(encoding="utf-8")

# --- Bug 1: unita' tabella ricariche -----------------------------------------
tab = PANEL[PANEL.index("  _tableRicariche(root) {"):PANEL.index("  _tableSalute(root) {")]
assert "this._fmt(parseFloat(r.kwh ?? r.energia ?? 0), 2)} kWh" in tab, \
    "colonna kWh non usa kWh"
assert "this._fmt(parseFloat(r.potenza_media_kw ?? r.kw_medio ?? 0), 2)} kW" in tab, \
    "colonna potenza media non usa kW"
assert "_fmtMoney(parseFloat(r.kwh ?? r.energia ?? 0), 2)" not in tab, \
    "kWh ancora formattato come valuta"
assert "_fmtMoney(totKwh, 2)" not in tab, "totale kWh ancora formattato come valuta"
assert "this._fmt(totKwh, 2)} kWh" in tab, "totale kWh non usa kWh"

# --- Bug 1: modifica ricarica non azzera l'ora -------------------------------
# nel pannello Uconnect non c'e' un metodo _editCharge(id): il codice di modifica
# e' inline nel case "add_charge_manual" (pulizia) + nel handler data-ricedit
assert "this._editWhen = { data:" in PANEL, "manca memoria data/ora originale"
cmd = PANEL[PANEL.index('case "add_charge_manual":'):PANEL.index('case "tfilter-reset":')]
edit_branch = cmd[cmd.index("if (this._editChargeId)"):cmd.index("} else {")]
assert "data !== orig.data" in edit_branch, \
    "la modifica manda sempre quando e sovrascrive l'ora"
assert "T12:00:00" not in edit_branch, "ora originale ancora persa in modifica"
assert "orig.time" in edit_branch, "la data modificata non conserva l'ora originale"
assert "this._editWhen = null" in edit_branch, "la memoria data/ora non viene azzerata"

# update_charge ricalcola potenza media da kWh/durata
i = COORD.index("def service_update_charge")
svc = COORD[i:COORD.index("\n    def ", i + 10)]
assert 'rec["potenza_media_kw"] = round(_f(rec.get("kwh")) / (_dur / 60), 2)' in svc, \
    "potenza_media_kw non ricalcolata dall'update"
assert "ora_fine" in svc, "ora_fine non ricalcolata dalla durata"

# --- Bug 1: costi casa a 0 senza pinza rete ---------------------------------
# senza sensore rete valido si paga tutto (non fotovoltaico gratis)
assert "_grid_st.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)" in COORD, \
    "fallback senza sensore rete mancante"
assert "_rete_w, _bat_w, _fv_w = _wb_w, 0.0, 0.0" in COORD, \
    "senza lettura rete valida il costo non ricade sulla rete"
assert "def _repair_home_costs" in COORD, "manca riparazione costi casa a 0"
assert '_f(c.get("soc_end")) > 0 or _f(c.get("soc_start")) > 0' in COORD, \
    "la riparazione non deve toccare le ricariche manuali"
assert "self._repair_home_costs()" in COORD, "la riparazione non viene eseguita"

print("OK: unita' ricariche, modifica ora, update_charge e costi casa")
