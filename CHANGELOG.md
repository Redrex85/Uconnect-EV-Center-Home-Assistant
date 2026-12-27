## 1.0.25 - Obiettivo ricarica unico, wallbox, ricariche e vampire drain

- **Obiettivo di ricarica unico**: fermo carica, stime e ripresa GSE usano sempre `number.*_obiettivo_ricarica`; la programmazione non ha più un SoC separato (come Renault 1.2.6-beta4).
- **Corrente e tensione wallbox configurabili**: nuovi campi opzionali in Configura → Wallbox, con override `wallbox_current`/`wallbox_voltage` per il pannello (issue Renault #24).
- **Tabella ricariche**: kWh e potenza media mostrati con le unità giuste (kWh/kW) invece della valuta; la modifica di una ricarica conserva l'ora originale quando cambia solo la data; `update_charge` ricalcola `ora_fine` e potenza media.
- **Costi casa senza pinza rete**: senza un sensore di rete valido si paga tutto (niente fotovoltaico gratis) e riparazione una tantum delle ricariche Casa rimaste a 0 € (`_repair_home_costs`).
- **Vampire drain**: riferimento SoC da fermo stabile, calo differito alla riaccensione distribuito sui giorni toccati, sottratto dal viaggio appena aperto e persistito (`vamp_ref`).

Porting Renault 1.2.6-beta4 e 1.2.6-beta5.

## 1.0.36-beta - Avvio carica all'orario scelto e costo con tariffe dinamiche

- **Avvio della ricarica programmata all'orario scelto**: l'early-exit del ciclo è orario ma gli orari scelti sono al minuto: se il primo poll dell'ora cadeva prima dell'orario (23:02 contro 23:05) la ricarica non partiva affatto. Programmazione e riepilogo ora girano anche nei cicli saltati (azioni idempotenti via contatori `sched_start_*`/`last_summary`).
- **Costo ricarica con tariffe dinamiche**: con Octopus/Nord Pool il prezzo cambia dentro la stessa sessione, quindi il costo è integrato campione per campione (potenza × tempo reale al prezzo di quell'istante), con ripartizione rete/fotovoltaico da `min(wallbox, prelievo rete)`. L'energia mai campionata va all'ultimo prezzo noto; se l'integrale supera il misurato il costo viene scalato. Senza campioni si ricade sul calcolo classico.
- Nuovi self-check `tools/test_costing.py` e `tools/test_schedule_guard.py`; nuovo modulo puro `costing.py`.
- README: corretta la semantica di `install_odo` (`0` = dall'inizio vita auto, `1` = dal giorno d'installazione, `>=100` = km alla data d'acquisto).

Porting Renault 1.2.3 e 1.2.4-beta.

## 1.0.35-beta - Fix pagina Pronto per partire (_drawLearn)

- Fix errore JavaScript in `_drawLearn`: usava `_esc(...)` globale, che su Uconnect non esisteva (e' un metodo della classe). Aggiunta la funzione globale `_esc`, cosi' il codice portato dalle gemelle BYD/Renault funziona anche qui.

## 1.0.34-beta - Pannello Automazioni senza dipendenze da _esc

- `data-nsw` usa le chiavi statiche degli switch: un escape mancante non può più far cadere l'intero pannello.

## 1.0.33-beta - Fix errore pannello Automazioni

- Fix errore JavaScript `_drawNotifSwitches` che impediva l'apertura del pannello: `_esc` ora usato come metodo (`S._esc`) e `querySelector` degli switch usa la chiave giusta.

## 1.0.32-beta - Fix simboli valuta in Impostazioni



- Fix simboli valuta in Impostazioni: "€ EUR" e "£ GBP" (prima mostravano "? EUR"/"? GBP").



## 1.0.31-beta - - **Prezzo casa live (opzionale)**: nuovo campo `Sensore prezzo energia casa` in Configura → Prezzi energia. Se configurato, il pannello usa il valore in tempo reale al posto del prezzo fisso per i costi e il risparmio.

- Fix simboli valuta in Impostazioni: "€ EUR" e "£ GBP" (prima mostravano "? EUR"/"? GBP").

- **Fix grafico che sparisce**: le card ApexCharts (km, wallbox) vengono ricreate quando il pannello ricostruisce la shadow DOM, invece di restare agganciate a un elemento rimosso.

- **Pagina «Pronto per partire»**: nuova vista con stato/apprendimento del giorno tipico, settimana tipo, prossima partenza, kWh mancanti, SoC target, avvisi serali/carica ora, spina e modalità shadow.

- **Doppio emoji rimosso** dalla voce di menu.



Porting Renault 1.2.1-beta e 1.2.2-beta.





## 1.0.30-beta - Notifiche a orario affidabili



- **Fix notifiche perse con auto ferma**: l'aggiornamento usciva in anticipo quando nessun dato cambiava, saltando i controlli a orario (riepilogo giornaliero, promemoria scadenze, avviso partenza). Ora il ciclo completo gira almeno una volta all'ora.

- Orario regolabile per **Riepilogo giornaliero** e **Scadenze**: nuovo campo orario accanto allo switch nella pagina Automazioni (entit? `time` dedicate, il valore in opzioni resta solo il default).

- Le automazioni che ricaricano l'integrazione partono **spente** di default.



## 1.0.25-beta2 - Beta2 di test



Include fix `CONF_RESERVE_KM` import in config_flow + `CONF_NOTIFY_READY_TIME`/`DEFAULT_NOTIFY_READY_TIME`, `notify_ready_time`, pannello `?`, `install_odo=0`/birth.



## 1.0.25-beta - Beta di test (1.0.24 + fix)



Beta per test prima di final. Include fix fatal `CONF_NOTIFY_READY_TIME`/`DEFAULT_NOTIFY_READY_TIME`, campo orario auto pronta, `notify_ready_time`, pannello `?`, unit? formattazione, `install_odo=0`/birth risparmi hardening.



## 1.0.24 - Fix display/pannello, notifiche e risparmi



- **Fix garbling UI pannello**: riparate emoji/bandiere/label corrotte in "Aspetto e lingua", "Unità e visualizzazione" e automazioni. Ripuliti artefatti `?` da formattazione errata.

- **Fix formattazione unità**: corretti casi in cui km/kWh/kWh/100km/% venivano mostrati come valuta (es. Salute batteria, viaggi/statistiche).

- **Notifica avvio ricarica**: usa il nome auto configurato invece di "{cap}-kWh".

- **Notifica auto pronta**: orario configurabile `notify_ready_time` in opzioni (default 21:00).

- **Fix risparmi `install_odo=0` (birth)**: il confronto `da_installazione` ora viene calcolato anche in modalità "dall'inizio vita auto" (baseline 0, km = odometro totale); hardening baseline `_man==0`/`mode=birth`, `km_tot`, `_base_ok`.





## 1.0.23 - Unit? display, valuta e fix risparmi



- **Impostazioni Aspetto e lingua**: palette e lingua riunite in un solo riquadro, con nuove opzioni sotto.

- **Unit? e visualizzazione (solo pannello)**: distanza km/mi, valuta EUR/GBP con tasso EUR?GBP manuale, separatore decimali (locale/virgola/punto). Solo display: sensori e storico restano in km/?.

- **Fix `install_odo` / risparmi**: semantica coerente ? `0` = dall'inizio vita auto (tutti i km), `1` = dal giorno d'installazione (auto-cattura), `>=100` = km odometro alla data scelta. Etichette aggiornate in IT/EN/FR/ES/DE.



## 1.0.22 - Release: partenze apprese e shadow mode



- **Partenze apprese (solo avvisi, nessun controllo wallbox)**: il nuovo sensore `sensor.<slug>_uso_tipico` impara dai viaggi gi? registrati i km tipici e l'orario di prima partenza per giorno della settimana (mediana / p80, ultimi 8 campioni). Attributi: `settimana`, `partenza_prevista`, `fonte` (reserve/learned/away), `campioni`, `kwh_mancanti`, `target_soc`.

- **Due notifiche "auto pronta"**: avviso serale dopo le 20:00 se il SoC non basta per la partenza tipica (una volta al giorno), e rete di sicurezza "carica ora" entro 3 ore dalla partenza prevista (max una ogni 3 ore). Spina gi? collegata ? silenzio; spina ignota ? testo neutro. Accese/spente con lo switch `Notifica auto pronta` (Notifiche/Automazioni nel pannello).

- **`reserve_km` nelle opzioni** (default 50 km, 0-500, step 5): pavimento sempre garantito. L'apprendimento alza solo se il giorno tipico ? pi? lungo; con `home_charge_share < 0.3` conta solo la riserva (fonte `away`).

- **Shadow mode (validazione)**: modulo puro che registra ogni quartod'ora l'intenzione (charge/pause/none) e la confronta con la realt?, senza comandare la wallbox. Sensore `sensor.<slug>_shadow_accordo` (%) con attributi `giorni`, `quarti`, `pronti` (?80% accordo su ?7 giorni). Dati nello store, inclusi in export/import.

- **Prime 2-3 settimane**: con pochi campioni (<3) vale solo la riserva e l'avviso pu? non scattare ? ? voluto. Tutto in locale, nessuna telemetria, nessuna chiamata esterna.



## 1.0.21 - Release: correzioni della segnalazione di @PedroHA2026



Portati dalla gemella Renault (1.1.42) i fix della segnalazione di **@PedroHA2026**. Tre dei cinque punti si applicano pari pari; il pannello vuoto con Home Assistant in lingua non italiana non riguarda Uconnect (qui i sensori hanno il nome italiano fisso, quindi l'`entity_id` non cambia con la lingua della UI).



- **Potenza wallbox mostrata in kW anche con il sensore in W**: una pinza da 11,5 W appariva come "11,5 kW". Ora l'unità (`W`/`kW`/`MW`) viene normalizzata sul valore della tile "Potenza adesso" e nei valori derivati.

- **Configura → Wallbox**: anche "Potenza istantanea" e "Stato della wallbox" sono opzionali. Un setup con la sola pinza di misura non resta più bloccato (etichette aggiornate in tutte le 5 lingue).

- **Ricarica manuale con km**: nuovo campo `km` nel form e nei servizi `add_manual_charge` / `update_charge`; le ricariche importate portano i loro km e il confronto risparmi non li ignora più (con soli costi importati, risparmio e CO₂ diventavano negativi).

- **Km dall'installazione**: una baseline di 1 km (default di "km all'attivazione") faceva contare **tutto** l'odometro al box "da quando usi l'integrazione". Ora i valori sotto 100 km non sono considerati una scelta e valgono i km davvero tracciati.



Grazie a **@PedroHA2026** per la segnalazione.



# Changelog



Tutte le modifiche rilevanti di **Uconnect EV Center**.



Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.0.0/) e il progetto adotta il [Semantic Versioning](https://semver.org/lang/it/).



## 1.0.18 - Porting 1.1.35-1.1.38 del riferimento



- **Archivio viaggi**: di default è espanso solo l'ultimo mese presente in archivio (prima restavano aperti tutti tranne il mese precedente); gli anni restano contenitori aperti e l'apertura manuale viene ricordata.

- **Toast tradotti**: la traduzione del DOM è stata estratta in `_trText()` e applicata anche ai toast, che prima restavano in italiano in ogni lingua.

- **~30 stringhe del pannello** che erano letterali italiani ora passano dalle tabelle (IT/EN/FR/ES/DE) e 28 voci nuove in UI2 (esiti azioni, rimandi "Configura → …", "Archivio viaggi vuoto", "Fascia di temperatura", "km mancanti", "TOTALE", "sess", "gg", "giorni", "FV/Bat/Pub").

- **Plurali**: nuova `_pl()` (singolare/plurale corretto nei contatori: "1 viaggio / 2 viaggi", "1 giorno / 5 giorni").

- **Geocoding**: il backfill non è più una tantum (prima si fermava dopo 120 viaggi + 40 ricariche e il resto restava in italiano); la lingua viene marcata solo se il toponimo è stato davvero aggiornato.

- **Options flow**: unità `€/anno` e `gg`, giorni della settimana, opzione `data` e opzione `Custom` del modello seguono la lingua di Home Assistant; fix unità `?` → `€` sulla spesa pre-integrazione.

- **Foto auto**: sostituire `auto.png` si vede subito senza ricaricare l'integrazione.



## [1.0.17] - 2026-11-12



### Corretto

- **Vampire drain onesto**: il calo da fermo contava anche la guida lenta e le letture

  senza odometro ("oggi 4%, mese 44%"). Ora conta solo con auto non in carica, nessun

  viaggio in corso e odometro immobile tra due letture, con tetto `VAMP_RATE_MAX`

  = 1 %/h (nuova costante).

- **Toponimi nella lingua di Home Assistant**: Nominatim riceve `accept-language` dalla

  lingua di HA (prima "it" fisso), la cache e' per lingua e al cambio lingua viaggi e

  ricariche vengono rigeocodificati una volta (throttle invariato ~1,1 s).

- **Climate senza avvisi di deprecazione**: `native_temperature_unit`,

  `native_target_temperature`, `native_current_temperature`.



### Aggiunto

- **Foto auto personalizzata**: se esiste `/config/www/uconnect_ev_center/auto.png`

  viene usata nella dashboard (cache-busting via mtime), con fallback sul modello e

  placeholder solo al secondo errore.

- **Pannello**: ~40 testi residui tradotti in UI2 (mesi, stati, opzioni filtro,

  messaggi di tabelle/grafici vuoti, toast, tooltip) e la frase "Fuori" e' tradotta

  anche dentro i testi composti ("Dehors → Fuori" e simili) via PHRASES.



## [1.0.16] - 2026-11-12



### Corretto

- **La notifica di fine ricarica ignorava il suo switch**: partiva anche con

  `switch.<auto>_notifica_fine_ricarica` spento. Ora il gate e' sia nel ciclo degli

  eventi sia dentro `_notify_charge_finished`, come per avvio, batteria bassa e

  riepilogo giornaliero.



### Modificato

- **Automazioni → Notifiche — attiva/disattiva**: riquadro con gli interruttori di

  riepilogo giornaliero, avvio ricarica, fine ricarica, batteria bassa e scadenze.

- **Impostazioni compatte**: card piu' dense (.compact), griglia a 4 colonne

  (Zone ricariche | Palette | Lingua | Notifiche), Backup dati dentro "Reset & export",

  Automazioni e Testi notifiche a tutta larghezza.

- Etichette degli interruttori tradotte IT/EN/FR/ES/DE.



## [1.0.15] - 2026-11-04



### Modificato

- Card Notifiche rifatta: in cima i **toggle** per accendere/spegnere ogni notifica

  (avvio e fine ricarica, batteria bassa, riepilogo giornaliero, scadenze), sotto una

  sezione richiudibile "Invia una notifica di prova (dati di esempio)" con i dieci

  pulsanti colorati ed etichettati (icona + nome).

- Nuovo switch **Notifica Scadenze** (`notify_scadenze`, default attivo): prima le

  scadenze partivano senza poterle silenziare.

- Etichette dei pulsanti di prova e nuove stringhe tradotte in IT/EN/FR/ES/DE.



## [1.0.14] - 2026-11-04



### Aggiunto

- **Riepilogo giornaliero nativo**: dopo le 21, una volta al giorno, arriva una notifica

  con km, energia consumata, costo stimato a tariffa casa, consumo e costo per km.

  Si accende/spegne con lo switch "Riepilogo Giornaliero" (`notify_daily`, attivo di

  default) e richiede il servizio notify configurato.

- **Notifiche di prova**: servizio `test_notification` (`tipo`: cs, cc, lb, sum, dead,

  bal, sol, gse_stop, gse_go, auto_start) e dieci pulsanti nella card Notifiche della

  pagina Impostazioni. Serve a verificare subito il servizio notify senza aspettare

  una ricarica.



### Note

- I testi del riepilogo e della prova hanno i default in IT/EN/FR/ES/DE; se un

  placeholder non combacia viene inviato il testo grezzo (niente errori).



## [1.0.13] - 2026-11-04



### Corretto

- **Ricariche mai registrate con wallbox Lektrico**: lo stato finisce in `need_auth`

  mentre la spina resta `plugged`, quindi la chiusura della sessione non scattava mai.

  Aggiunti i token `need_auth`/`available`/`idle`/`ready`/`paused` e una chiusura di

  sicurezza dopo 15 minuti (`CHARGE_STOP_CLOSE_S`) di potenza ~0; se la wallbox sta

  ancora erogando (>0,2 kW) la sessione resta aperta anche se l'auto dice "ferma".

- **Sessione di ricarica persa al riavvio**: ora e' salvata nello store (`charge_session`)

  e ripresa al primo poll; il buco del riavvio non entra nell'integrale della potenza.

- **Ricariche spezzate**: la finestra di fusione passa da 6 a 20 minuti

  (`CHARGE_MERGE_WINDOW_S`), cosi' il top-off dopo il target finisce nella stessa riga.

- **Filtro per tipo**: confronto normalizzato (`_norm_tipo`), un tipo scritto con

  maiuscole/spazi diversi non sfugge piu' al filtro; la tabella ricariche mostra

  30 righe invece di 8.



### Aggiunto

- Servizi `export_data` e `import_data`: backup/ripristino completo in

  `config/uconnect_ev_center_export/*.json` (import riservato agli amministratori,

  solo file `.json` di quella cartella).

- **Zone di ricarica**: fino a 8 zone con nome libero e prezzo €/kWh proprio

  (`set_zone_ricarica`, editor in Impostazioni). La zona della sessione si sceglie

  da sola: GPS entro 300 m > zona predefinita a casa > `Fuori`.

- Costo della ricarica calcolato con il prezzo della zona (fallback: prezzo casa);

  la zona assegnata resta salvata nel record di ogni ricarica.

- Filtro ricariche per zona: le voci compaiono solo per le zone esistenti nei dati,

  le opzioni del select si aggiornano da sole e un valore sparito torna a `Tutte`.

- Tabella "Energia e costo per zona" in Distribuzione ricariche (kWh, €, €/kWh).



### Note

- `zona` continua a indicare la posizione (indirizzo/geocoding); la zona tariffaria

  e' il nuovo campo `zona_tariffa`, quindi i record vecchi restano validi.

- Logica pura in `zones.py` con self-check `tools/test_zones.py` (nessun bisogno di Home

  Assistant per eseguirlo).



## [1.0.12] - 2026-10-15



### Corretto

- `manifest.json`: dichiarata la dipendenza `http` (servono gli static path del pannello) —

  hassfest verde.

- Pannello: escape HTML completato sui valori interpolati rimasti — colore/valore/etichetta

  dei grafici SVG a barre, etichette delle scadenze, storico tagliandi (data, tipo, id usato

  per l'eliminazione).



## [1.0.11] - 2026-10-15



### Modificato (breaking)

- **Nessuna scrittura in `automations.yaml`**: rimossi `_automations_apply` e il servizio

  `create_automations`. Il file resta in sola lettura (import del vecchio programma di ricarica).

- **Avvio e fermo della carica programmata** li valuta il coordinatore, con un marker per

  finestra che evita doppi comandi a ogni aggiornamento.

- **Notifiche native**: fine ricarica e batteria bassa sono inviate dall'integrazione, con testi

  modificabili dalla vista Automazioni o dal nuovo servizio `set_notify_texts`.

- `async_cleanup_automations` non cancella nulla: segnala solo le automazioni legacy nel log.

- Automazioni pronte (riassunto serale, aggiornamento posizione) spostate in `examples/`:

  le importa chi le vuole.



### Corretto

- Card e pannello serviti dal pacchetto con `async_register_static_paths`

  (`/uconnect_ev_center/www/…`, `/uconnect_ev_center/images/…`): niente più copie in

  `/config/www`, nessun `rmtree` alla rimozione, foto auto risolta dal modello.

- Le vecchie risorse `/local/uconnect-ev-center/…` vengono rimosse dal registro Lovelace.

- Pannello: escape HTML dei valori interpolati (nomi entità, zone, località del geocoding,

  note delle ricariche) — segnalazione di sicurezza della review HACS.

- `export_trips_csv`: creazione cartella spostata in executor (niente blocco dell'event loop).



## [1.0.10] - 2026-10-15



### Corretto

- Pannello: logo della sidebar corretto — mostra il marchio **Uconnect EV Center** (arco blu + fulmine, come `brand/icon.png`) al posto del rombo Renault.



## [1.0.9] - 2026-10-15



### Corretto

- Pannello: copia-incolla dei valori funziona in tutte le sezioni (il ridisegno automatico non interrompe piu' la selezione del testo).

- Viaggi: consumo fuori scala (es. 155 kWh/100km con pochi km, odometro aggiornato in ritardo dal cloud) non viene piu' mostrato ne' conteggiato nelle medie: i kWh restano, il rapporto kWh/100km si azzera.

- Grafico km: punti kWh/100km sopra 60 esclusi; i giorni a 0 km non entrano nella media.

- Storico ricariche: spaziatura uniforme rispetto alla card Distribuzione.



### Modificato

- Avviso "apexcharts-card mancante" tradotto in IT/EN/FR/ES/DE con istruzioni di installazione (HACS → Frontend).



## [1.0.8] - 2026-10-11



### Aggiunto

- Pannello: stile **EV Center** — nuovo tema `ev` (blu notte + accento giallo) **predefinito**, superfici in vetro (glass) con angoli arrotondati, alone colorato di sfondo, font Inter (fallback Segoe UI offline) e **toggle Chiaro/Scuro** in sidebar (persistito nel browser).



## [1.0.7] - 2026-10-11



### Modificato

- Calendario ricariche: mostra il mese delle ricariche **filtrate** (segue i filtri tipo/periodo/mese/anno), così anche i mesi vecchi (es. settembre) diventano visibili; rimosso il cambio mese separato (più semplice). Storico ricariche esposto dal sensore: 30 → 120 record.

- Configura: *Chilometri all'attivazione* predefinito **1** (metti **0** per partire dal giorno d'installazione); README aggiornato — 0 = dal giorno d'installazione, 1 = dall'inizio vita auto, auto usata = km alla data d'acquisto.



## [1.0.6] - 2026-10-11



### Aggiunto

- Pannello Ricariche: **calendario mensile** con i kWh per giorno e filtro cliccando una data (mese persistito nel browser).



## [1.0.5] - 2026-10-11



### Aggiunto

- Indirizzo dell'auto nelle ricariche (via/paese dall'OpenStreetMap `geocoding`), mostrato nella tabella ricariche del pannello.

- Fusione automatica delle ricariche frammentate della **stessa sessione** (stessa zona, entro 360 s, nessun viaggio nel mezzo), con azione **Separa** (✂️) per annullarla. Opzione in Configura («Unisci ricariche frammentate»).

- Ricerca testuale nello storico ricariche (filtro client, persistito nel browser).

- Diagnostica scaricabile (Download diagnostics) con esito ultimo aggiornamento, stato sorgenti, ultimo errore di rete e statistiche geocoding — valori sensibili oscurati.



### Corretto

- Ricariche: la sessione **non viene più chiusa mentre la spina è ancora collegata** (la wallbox in pausa/load-balancing non spezzetta più una singola ricarica in tante sessioni). La chiusura avviene ora o **staccando la spina** oppure quando la **wallbox segnala "ricarica finita"** (utile alle colonnine pubbliche, dove la spina resta inserita): lo stacco spina resta la *guard* anti-spezzettamento.



## [1.0.4] - 2026-10-11



### Aggiunto

- Ricariche manuali: compaiono subito dopo l'inserimento, campo **Durata (min)** opzionale e azioni **modifica** (✏️) / **elimina** (🗑) sui record manuali (servizi `update_charge`, `delete_charge`).

- Risparmi: il **prezzo carburante** è salvato **giorno per giorno**; ogni periodo (totale/mese/anno) usa la **media pesata sui km** dei prezzi dei suoi giorni, così il prezzo di oggi non riscrive più i periodi passati.



### Corretto

- Viaggi: il delta batteria è ricostruito dai kWh quando il cloud Uconnect non aggiorna il SoC a fine viaggio (record coerenti: niente più `batteria_inizio == batteria_fine`).

- Percorrenza: gli "usati" (kWh) usano i kWh reali dei viaggi, non più 0 quando il delta batteria risulta nullo.

- Risparmi: il **totale** non può essere inferiore ai km realmente tracciati (non più sotto il mensile).

- Grafico Km (7 giorni): la linea "Media Consumi" usa il consumo **giornaliero reale** (pesato sui km) e non crolla più nei giorni a 0 km.



### Modificato

- Bollo EV predefinito **0 €/anno** (esenzione tipica EV in Italia; il termico resta 350).

- README: spiegazione dei km del confronto (campo *Chilometri all'attivazione*) e integrazione **Fuel Prices Italy** (open data MIMIT) consigliata per gli utenti italiani.



## [1.0.3] - 2026-10-10



### Modificato

- Configura: rimosso il campo inutile "Immagine veicolo" (la foto auto dipende solo dal modello).

- Configura: "Avvia A/C" rinominato "Avvia preriscaldamento"; luci esterne, clacson e number target di carica ora marcati come opzionali.

- Configura: confronto CO2 e confronto costi manutenzione attivi di default; costo tagliando EV predefinito 100 €/anno; costo diesel predefinito 2,0 €/l.

- Configura: la sperimentazione GSE ha un interruttore per attivarla/disattivarla.

- Configura: "Ultimo cambio (km)" non più precompilato (default 0), niente più valore gonfiato.

- Pannello Panoramica: clacson e luci lampeggianti nascosti se non mappati.

- Pannello Wallbox: stati tradotti (anche `free`); potenza del sensore convertita W→kW; corrente ricavata da potenza/tensione se manca il sensore.

- Pannello Automazioni: automazioni omonime raggruppate in una riga (niente doppioni).

- Notifiche: il servizio notify del pannello ora viene salvato nella config dell'integrazione (servizio `set_notify_service`).

- README e guide: nota sul riavvio di Home Assistant dopo la prima configurazione.



## [1.0.2] - 2026-10-10



### Modificato

- Statistiche: la colonna della batteria fotovoltaica è ora etichettata **"Batteria FV"** (storico mensile e percorrenza).



## [1.0.1] - 2026-10-10



### Corretto

- Pannello: `REC_VER` allineata alla versione dell'integrazione (niente reload spurio, badge versione corretto).

- Rimozione completa dei servizi all'unload (mancavano `set_maintenance`, `refresh_car`, `set_auto_state`, `set_schedule`).

- Servizi: targeting opzionale per singola auto via `entry_id` (con più di un veicolo non agiscono più su tutti).

- README: rimosso il link di donazione che puntava a un terzo.

- Copia della card JS nella radice riallineata a quella del pacchetto.

- `tools/check_status.py`: esecuzione affidabile su Windows (UTF-8) e file interni non più segnalati come errori.



## [1.0.0] - 2026-10-10



### Aggiunto

- Prima release di **Uconnect EV Center**, *companion* delle auto Stellantis con **Uconnect** (costruito sopra l'integrazione [`hass-uconnect`](https://github.com/hass-uconnect/hass-uconnect)).

- Vista **Veicolo (Uconnect)**: stato auto (accensione, portiere, finestrini, baule, antifurto SVLA), pneumatici (pressioni + avvisi), ricarica (tipo colonnina, tempo L1/L2/L3, batteria stimata), termico (carburante, autonomia), diagnostica/service e **comandi rapidi** (precondiziona, HVAC, comfort, avvia carica, deep refresh, aggiorna posizione, luci, luci+clacson, blocco porte).

- **Mappatura guidata** delle entità Uconnect: ricarica, stato, termico, service, comandi e immagine veicolo (tutte opzionali).

- Viaggi automatici, ricariche, statistica, risparmi vs termica, salute batteria, manutenzione e automazioni integrate.

- Pannello web in **5 lingue** (it / en / fr / de / es); documentazione in italiano, inglese e francese.



### Note

- Progetto *companion* autonomo per le auto Stellantis con Uconnect.

</content>

