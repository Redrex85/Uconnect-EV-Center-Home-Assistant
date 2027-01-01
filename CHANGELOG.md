## 1.1.6-beta - Fix scadenza tagliando: la data salvata conta davvero

- **Tagliando: data e km non si escludevano**: se salvavi solo la data di scadenza, il pannello continuava a mostrare (e notificare) anche la scadenza a chilometraggio, ricavata dall'ultimo tagliando. Ora, con una data salvata e nessun km esplicito, conta solo la data.
- **Se hai salvato sia km sia data**, quale dei due conta lo decide l'impostazione «Tagliando: scadenza per km o data» in Configura (prima l'impostazione non veniva letta nel calcolo).
- **Nessun dato salvato**: resta la stima a km dall'ultimo intervento, come prima. Il cambio gomme non cambia (km e data restano entrambi).
- Aggiunto test automatico sul calcolo delle scadenze (5 casi: sola data, soli km, entrambi per modalità, stima, gomme).

## 1.1.5-beta - Ripristinata la pagina Veicolo completa

- **Pagina "Veicolo" senza comandi e schede**: durante il porting erano perse 26 righe — card "Termico" (PHEV), card "Diagnostica & service" (olio, carburante, km/giorni al tagliando, health report, ultimo intervento) e card "Comandi Uconnect" (10 pulsanti: precondiziona, HVAC, comfort, carica, avvia carica, deep refresh, posizione, luci, luci+clacson, porte). Ripristinate identiche alla 1.0.x.

## 1.1.4-beta - Fix etichetta menu "Veicolo" e "Pronto per partire"

- **Voce di menu "Veicolo" mostrava "Pronto per partire"**: chiave i18n `nav_p12` duplicata nel pannello (l'ultima vinceva nell'oggetto JS); la seconda occorrenza è ora `nav_p13`, corretta in tutte e 5 le lingue.
- **Pagina "Pronto per partire" senza traduzione**: mancava la chiave `nav_p13` (entrambe le pagine usavano `nav_p12`), ora presente in IT/EN/FR/ES/DE.
- **Chiavi i18n duplicate rimosse**: `lrn_st_pronto`/`lrn_st_in_apprendimento`/`lrn_st_da_caricare`/`lrn_st_disattivo` (versioni con emoji, sovrascrivevano quelle senza) e `h3_palette_colori_uconnect` in EN/FR/ES/DE.
- **Tile "Pronto per partire" in Panoramica apriva la pagina sbagliata**: il pulsante puntava a `p12` (Veicolo) invece di `p13`, corretto.
- **Stile riepilogo "Dati" nella pagina "Pronto per partire"**: selettore CSS ancora su `#p12` dopo il cambio di numero pagina, spostato su `#p13`.

## 1.1.3-beta - Fix calendario ricariche nel pannello

- **Corretto `ReferenceError: rows is not defined`** in `_calRic` (calendario mensile delle ricariche): durante il porting erano rimaste fuori le righe che caricano l'elenco ricariche dal sensore `lista_ricariche`. Il calendario ora legge `items_all` con il solito fallback, come a monte.
- Verifica statica aggiuntiva su tutto il pannello: nessun altro identificatore usato ma non dichiarato (classe di errori dei residui di merge); la gemella BYD risulta pulita.

## 1.1.2-beta - Fix errore wallbox nel pannello

- **Corretto `ReferenceError: stMap is not defined`** in `_drawWallbox`: un residuo del vecchio mapping stati wallbox (la cui tabella `stMap` non esiste pi? nel pannello rinnovato) restava nel codice e bloccava l'aggiornamento della vista Wallbox. Lo stato della wallbox ora passa solo dal nuovo helper `_wbParola`/`_wbLettura`.
- Include la correzione della dashboard automatica di `1.1.1-beta` (`KeyError: 'entry_id'`).

## 1.1.1-beta - Fix dashboard automatica

- **Corretta la creazione della dashboard laterale**: al secondo salvataggio (riavvio o reload dell'integrazione) andava in `KeyError: 'entry_id'` e l'integrazione proponeva il file YAML manuale. La card generata ora porta l'`entry_id` dell'integrazione, come previsto dal merge delle viste; l'aggiornamento della dashboard esistente funziona senza perdere le modifiche manuali.
- Se avevi gi? seguito la procedura manuale incollando `uconnect-ev-center_avenger_dashboard.yaml`, puoi continuare a usare quella dashboard; dopo l'aggiornamento e il riavvio l'integrazione ricrea/aggiorna anche la sua dashboard laterale, che puoi usare in alternativa.

## 1.1.0-beta - Carica intelligente, ore economiche, notifiche con pulsanti

Versione beta. Provata con test automatici (Home Assistant 2025.11, wallbox e prezzi simulati) e aprendo il pannello in un browser con un Home Assistant simulato: **non** su auto, wallbox, telefoni o servizi di prezzo veri

### Da sapere prima di aggiornare

- **La carica intelligente parte in modalità Prova**: calcola il piano e lo confronta con le ricariche vere, senza comandare la wallbox. Il programma a orario funziona come prima finché non scegli «Attiva» in Automazioni.
- **Con «Attiva» il programma a orario è di riserva**: vale solo finché le partenze non sono state imparate o la batteria non è leggibile. Una carica avviata a mano fuori dalle ore del piano viene fermata: per caricare subito usa «Carica ora».
- **Le notifiche hanno pulsanti che comandano la ricarica** (solo con `notify.mobile_app_…` e con i comandi della wallbox configurati). Chi riceve la notifica può usarli.
- **Fasce F1/F2/F3**: se le compili tutte e tre, dal salvataggio in poi valgono anche per il costo delle ricariche a casa, se non c'è un sensore del prezzo. Le ricariche già registrate non cambiano.

### Carica intelligente

- Decide quando caricare per la prossima partenza: orario ed energia vengono dai viaggi degli stessi giorni della settimana, più la riserva. Si arriva almeno alla carica minima (50%, modificabile) e al massimo all'obiettivo di ricarica.
- Finisce mezz'ora prima della partenza. Sotto il 20% parte subito, fino al 20%.
- Il piano si rifà ogni quarto d'ora e quando cambiano batteria, spina, prezzi o impostazioni. Accensioni e pause durano almeno mezz'ora, salvo quando il tempo non basta.
- Se la wallbox non risponde ci sono al massimo tre tentativi, uno ogni 15 minuti, poi un avviso. Con un pulsante di avvio e nessuna lettura dalla wallbox il tentativo è uno solo, perché un secondo potrebbe spegnerla.
- Non ferma mai una ricarica fuori casa né quella di un'altra auto (spina staccata). Di giorno, con il bilanciamento solare acceso, non interrompe una carica in corso sotto l'obiettivo.
- La GSE resta sopra al piano: le ore senza potenza per almeno 6 A non vengono scelte.
- Il registro «Piano e ricariche vere» mette a confronto energia e costo previsti con quelli reali.

### Ore economiche

- Nuovo campo «Prezzi delle prossime ore»: Nord Pool, Tibber, Octopus Energy, ENTSO-e, EPEX Spot, Prezzi PUN e sensori simili, a ore o a quarti d'ora.
- Nuovi prezzi per le fasce F1, F2 e F3, con le festività nazionali.
- I prezzi non ancora pubblicati si stimano dal giorno prima e sono segnati come stimati. Se la scala dei prezzi non è riconoscibile, le ore si scelgono lo stesso ma il costo non viene mostrato.

### Notifiche con pulsanti

- «Carica ora», «Salta stanotte» e «Porta al 100%» negli avvisi di partenza e di batteria bassa. Dopo la scelta arriva una conferma con «Annulla».
- Con la carica intelligente attiva e l'auto collegata, all'ora dell'avviso di partenza arriva il piano della notte.
- «Salta stanotte» vale fino a mezzogiorno e ferma anche il programma a orario. «Porta al 100%» vale una volta sola: alza anche il limite di carica dell'auto, se configurato, e poi lo rimette com'era.
- Le stesse azioni sono nel servizio `uconnect_ev_center.smart_action` e nel pannello.

### Pannello ridisegnato e correzioni a ricarica, dati e permessi

Versione beta. Provata con test automatici (Home Assistant 2025.11 ed entità simulate) e aprendo pannello e card in un browser Chromium con un Home Assistant simulato: **non** su auto, wallbox o cloud Uconnect veri, né con la mappa e i grafici ApexCharts veri.

### Da sapere prima di aggiornare (pannello ridisegnato)

- **Fai prima un backup** di Home Assistant (i dati dell'integrazione sono in `.storage`). Con una sola auto puoi salvare in più un file con il servizio `uconnect_ev_center.export_data`; con più auto non basta, perché nella versione precedente i file delle diverse auto hanno lo stesso nome e possono sovrascriversi.
- **Alcuni servizi sono riservati agli amministratori**: `reset_counters`, `delete_charge`, `delete_trip`, `delete_maintenance`, `export_data`, `export_trips_csv`, `import_data`, `set_notify_texts`, `create_dashboard`, `set_auto_state`. Una chiamata fatta da un utente non amministratore viene rifiutata; le automazioni avviate senza un utente continuano a funzionare. Lo stesso vale per i pulsanti (entità `button`) Esporta CSV e i tre Reset premuti da un utente non amministratore; «Chiudi viaggio» resta libero. Una pressione rifiutata aggiorna comunque l'ora di ultima pressione del pulsante: non usarla come innesco di un'automazione.
- **Con più auto serve `entry_id`** nelle chiamate ai servizi (nella schermata Azioni è il campo «Auto»). Senza, la chiamata viene rifiutata invece di agire su tutte. Vale anche per le automazioni e per le vecchie dashboard YAML. La card senza `entry_id` non sempre riesce a ricavarlo: in quel caso aggiungilo alla card.
- **Comandi solo su entità mappate o di quest'auto**: clacson, luci, A/C, avvio e stop carica, comandi wallbox e limite di corrente non usano più nomi predefiniti né «la prima entità simile». Se compare «non mappato», scegli l'entità in Configura.
- **Ricerca di via e paese (OpenStreetMap)**: ora è spenta se l'opzione non è mai stata salvata. Se nella tua configurazione risulta già attiva (di norma perché salvata con il valore predefinito di prima) **resta attiva**: se non la vuoi, spegnila in Configura, sezione «Avanzate» → «Via e paese in viaggi e ricariche».
- **Interruttori delle notifiche**: se in Configura «Notifica avvio», «Notifica fine» o «Promemoria batteria bassa» sono spenti, al primo avvio i relativi interruttori si spengono, anche se li avevi lasciati accesi dalla dashboard.
- **Programma clima**: ora viene eseguito davvero. **I programmi già salvati e attivi partiranno** dopo l'aggiornamento: controllali. Il tipo `promemoria` di `set_schedule`, che non veniva mai eseguito, ora dà errore.
- **Scadenze**: una scadenza superata risulta scaduta, con giorni (o km) negativi nei sensori. Le date passate di bollo e assicurazione già salvate diventano ricorrenti ogni anno e una notifica elenca le date originali: se una è davvero scaduta, correggila. Una revisione con data passata risulta scaduta.
- **I valori sbagliati già registrati non vengono corretti in automatico**, tranne i nomi tradotti dei tipi di ricarica e di intervento (viaggi, ricariche, costi, righe doppie nella cronologia posizione, storico di Home Assistant). Controllali e, se serve, modificali o eliminali.
- **Target di carica Uconnect**: se la versione precedente l'aveva lasciato abbassato, rimettilo a mano; il ripristino automatico vale solo per gli abbassamenti fatti da questa versione.
- **Importazione e valori dalla dashboard**: «Importa» sostituisce i dati dell'auto (prima ne salva un backup). Il valore di un'entità scelto dalla dashboard resta finché non cambi la stessa opzione in Configura.
- **Aggiornamento automatico (esempio)**: la vecchia automazione «auto update» installava gli aggiornamenti da sola. Il nuovo `examples/aggiornamento_automatico.yaml` avvisa soltanto; se avevi importato la vecchia, sostituiscila o eliminala.
- **Card**: è stata rimossa la copia duplicata in `www/`. Se una risorsa Lovelace punta a `/local/uconnect-ev-center/uconnect-ev-center-card.js`, usa `/uconnect_ev_center/www/uconnect-ev-center-card.js`.

### Nuovo aspetto

- **La giornata** in Panoramica: una striscia da 8 ore fa a 20 ore avanti con soste, viaggi (km), ricariche (kWh) e, tratteggiati, la fine della ricarica, la carica programmata e la prossima partenza prevista. Sotto c'è lo stesso contenuto come elenco.
- In cima, una frase dice che cosa sta facendo l'auto. Prima ancora vengono gli avvisi, in ordine: batteria bassa, gomme, dati non aggiornati, scadenze. Ognuno apre la pagina che lo risolve.
- Menu in cinque gruppi (Adesso, Ricarica, Viaggi, Auto e costi, Imposta), in basso sul telefono.
- «Extra» ora si chiama **Analisi consumi**. Alcuni blocchi sono nella pagina a cui appartengono: consumo da fermo e autonomia reale in Salute batteria, costo e prezzo mensili in Ricariche, risparmio e CO2 in Risparmi, scadenze in Manutenzione.
- «Chiudi viaggio» ed «Esporta CSV» sono in Viaggi, non più in Impostazioni. «Chiudi viaggio» compare con un viaggio in corso e chiede conferma.
- Accessibilità: contrasti verificati nei cinque temi, scuri e chiari; comandi raggiungibili da tastiera; il focus e i campi non salvati restano al loro posto quando arrivano dati nuovi; nessuno scorrimento orizzontale da 320 px in su e con il testo al 200%.
- «Ferma carica» in Panoramica ferma la wallbox di casa solo se l'auto è a casa e la wallbox non dice di essere ferma; con la posizione sconosciuta, solo se la wallbox dichiara di caricare. Altrimenti usa il pulsante dell'auto.
- Un comando verso un dispositivo non disponibile lo dice e non viene inviato. Prima il pannello poteva scrivere «Carica fermata» senza averla fermata.
- I decimali seguono ovunque la lingua o la scelta di Impostazioni: alcuni valori avevano sempre la virgola.
- Card ridisegnata coi colori del tema di Home Assistant. Nuova opzione facoltativa `tap_action`: `navigate` con `navigation_path` per aprire una pagina, `none` per non fare nulla. Le card già configurate funzionano senza modifiche.

### Ricarica, wallbox e clima

- Quando lo stop abbassa il target Uconnect, il valore scelto da te viene ricordato e rimesso all'avvio successivo, a spina staccata o quando lo stop non serve più. Con l'auto fuori casa il target non viene toccato (posizione sconosciuta = a casa).
- Uno stop senza effetto viene ripetuto ogni 5 minuti.
- La corrente della wallbox è decisa in un solo punto: non supera il più basso tra limite GSE, riduzione di bilanciamento casa, massimo impostato e massimo della wallbox, e non scende sotto 6 A.
- Il bilanciamento casa agisce anche con la GSE attiva (solo per ridurre) e la riduzione resta dopo un riavvio o con il sensore casa non disponibile.
- La pausa GSE esiste solo se la GSE ha fermato una carica in corso o impedito l'avvio programmato: un picco di consumi con l'auto solo collegata non lascia pause e non ritarda la carica notturna. Staccando la spina (a wallbox ferma) la pausa decade; se succede dentro la fascia di ricarica e il programma di ricarica è acceso, la carica resta dovuta e riparte ricollegando, con le stesse condizioni della ripresa.
- Ripresa dopo una pausa: in fascia di ricarica e con la casa sotto soglia da 30 minuti. I 30 minuti si contano a ogni lettura, anche fuori fascia: se sono già passati, la carica riparte subito all'orario. Un avvio programmato senza pausa parte all'orario se in quel momento c'è margine per 6 A; se non c'è, resta in attesa e parte dopo 30 minuti sotto soglia. L'attesa vale fino a fine fascia anche se spina o posizione si aggiornano dopo mezzanotte (almeno 5 minuti dopo la conferma).
- L'avvio programmato non preme un pulsante di avvio se la wallbox sta già erogando (un pulsante a impulso la spegnerebbe).
- Sensori della wallbox lenti: con la GSE attiva ogni avvio parte da 6 A e, per 5 minuti dopo un cambio di corrente, finché la casa resta entro la soglia la GSE non alza, non abbassa e non ferma. Limite noto: con un sensore di potenza in ritardo di 5 minuti o più, l'avvio e lo stop ogni mezz'ora possono ripresentarsi.
- Un avvio rimandato dalla GSE aspetta la spina: non viene speso su una wallbox vuota e, appena colleghi l'auto, lascia 5 minuti alla wallbox per partire da sola.
- Lo stop GSE a fine finestra di ricarica non lascia più una pausa che faceva ripartire la carica la sera dopo, anche in un giorno escluso.
- Rendimento di ricarica: senza l'opzione impostata valeva 0,9% invece di 90% e le stime di fine ricarica erano circa 100 volte più lunghe.
- Limite noto, come nelle versioni precedenti: se colleghi l'auto dopo l'orario di avvio e la casa era sotto soglia, l'avvio di quel giorno è già stato usato e la carica non parte da sola. Collegala prima, o avviala a mano.
- Pausa e conteggio dei 30 minuti sono ricordati dopo un riavvio. Con il sensore del consumo casa non disponibile il conteggio non parte né si azzera.
- Se la GSE non riesce a fermare la wallbox, abbassa la corrente a 6 A; senza un comando di stop lo dice in una notifica (al massimo una al giorno).
- Con la wallbox che eroga, il ciclo completo gira a ogni lettura anche se l'auto non risulta ancora in carica.
- Una pausa della wallbox che prevede di riprendere non divide più la ricarica in due, e l'intervallo fermo non viene contato come energia erogata.
- Programma clima: un avvio al giorno, nei giorni scelti, entro 15 minuti dall'orario, col pulsante/switch A/C o in mancanza con l'entità climate. Un orario che non esiste per l'ora legale slitta di un'ora.
- Climatizzatore: risulta non disponibile se non lo è la sorgente, si aggiorna subito, funziona con sorgenti senza accensione/spegnimento diretti e rispetta unità e limiti di temperatura.
- **W per ampere** (GSE e bilanciamento): 230 per le nuove installazioni monofase, 690 per il trifase. Le installazioni esistenti non cambiano: se sei in monofase e leggi 690, impostalo a 230. La configurazione rifiuta una corrente «a carico alto» oltre la potenza del contatore; nelle Opzioni un 690 salvato vale come trifase, quindi se sei in monofase e il modulo rifiuta, imposta 230. Con il sensore di potenza della wallbox il trifase viene anche riconosciuto dalla misura, dopo 5 minuti di letture coerenti con un valore cambiato dopo l'ultimo cambio di corrente (lo stesso valore ripubblicato non conta). Limite noto: in trifase senza sensore di potenza della wallbox, la riduzione di bilanciamento casa usa ancora il valore della GSE (230 se non modificato).

### Dati, viaggi e scadenze

- Importazione: backup automatico prima di sostituire, ripristino anche dei contatori, file di versioni precedenti o con campi mancanti accettati, contatori km riallineati se il file è di un'altra auto. Un contachilometri solo rinominato, o l'integrazione Uconnect reinstallata, viene riconosciuto; un sensore senza identità nel registro di Home Assistant, se rinominato, conta come un'altra auto. Se lo stesso nome passa a un'altra integrazione, valgono nome e chilometri. Il file contiene solo un'impronta dell'identità del sensore, non il VIN in chiaro.
- I file esportati includono un identificativo dell'auto nel nome; l'esportazione CSV crea due file (viaggi e ricariche) e neutralizza le formule nei testi.
- ID doppi di ricariche, viaggi e manutenzioni rinumerati.
- I servizi rifiutano date e numeri non validi invece di salvarli. Una data di scadenza cambiata in Configura ora ha effetto; una cancellata col servizio non ritorna.
- «Chilometri all'attivazione = 0» conta davvero tutti i km: possono cambiare km totali e confronto con la termica.
- Con il cloud Uconnect non raggiungibile dopo un riavvio restano gli ultimi SoC, km e autonomia validi, senza falso avviso di batteria allo 0%. SoC, km o autonomia mai letti dall'installazione non compaiono più come 0: i sensori kWh in batteria, kWh totali, km/kWh risultano sconosciuti.
- Date e orari seguono il fuso di Home Assistant.
- La cronologia posizione sopravvive ai riavvii senza aggiungere righe doppie.
- **CO2 evitata**: l'auto termica conta i km dall'attivazione, come i risparmi. Prima usava tutto il contachilometri ma solo le ricariche registrate: il totale era gonfiato e ora scende. Con «Chilometri all'attivazione = 0» restano tutti i km, e contano anche i kWh dichiarati.
- **Pronto per partire**: carica necessaria e avviso serale «Auto pronta per domani» si calcolano sul giorno della prossima partenza. Prima usavano i km tipici di oggi: prima di un giorno di viaggio lungo poteva risultare pronta un'auto da caricare. L'avviso serale arriva solo se domani è prevista una partenza.
- Il prossimo tagliando si calcola dall'ultimo tagliando: prima anche una riparazione o un cambio gomme lo spostavano in avanti.

### Privacy, permessi e affidabilità

- Le coordinate GPS non sono più negli attributi dei sensori di viaggi e ricariche (restano nei dati salvati e nell'export; il tracker dell'auto continua a mostrare la posizione attuale). Quanto già registrato dal database di Home Assistant non viene cancellato.
- La zona casa non viene inviata a OpenStreetMap; dopo un rifiuto o un errore le richieste si fermano per un po'.
- Un errore in notifiche, scadenze o ricerca indirizzi non blocca più carica programmata, bilanciamento e GSE. Nuovo sensore diagnostico «Problema aggiornamento».
- Le notifiche non rallentano più l'aggiornamento (abbandonate dopo 10 secondi senza risposta).
- Meno scritture su disco durante la carica (dopo un arresto brusco si possono perdere gli ultimi minuti) ed elenchi voluminosi esclusi dal database di Home Assistant.

### Pannello, card e configurazione

- ✅ compare solo se il comando riesce, altrimenti viene mostrato l'errore di Home Assistant.
- Con più auto il pannello non prende più dati dalle entità di un'altra: può comparire «—» dove prima c'era un valore.
- Azzeramenti ed eliminazioni chiedono conferma; gli utenti non amministratori non vedono i comandi riservati.
- Card: energia di oggi letta dal sensore giusto (mostrava sempre 0); con dati mancanti compare «—» invece di «unknown» e batteria 0% rossa; funziona anche con Home Assistant in una lingua diversa dall'italiano.
- Spina: letta anche dall'entità mappata in Configura e dai sensori dell'auto; gli stati di errore, sconosciuto e `not_connected` non risultano più «Collegata», `plugged_waiting_for_charge` sì.
- Automazioni: «Riepilogo giornaliero» e «Avviso pronto per partire» agiscono sugli interruttori veri.
- Ricariche: una modifica si può annullare e cambiare pagina non crea più un doppione; totale, ricerca e giorno scelto usano tutto l'archivio esposto (ultime 500 ricariche), non le 30 righe mostrate. In Panoramica «Ultima ricarica» non segue più il filtro della pagina Ricariche.
- Risparmi e Manutenzione: la riga Totale torna, i totali del solo carburante sono indicati come tali, «da installazione» conta solo le ricariche registrate, con il confronto manutenzione spento il bollo non raddoppia più il netto.
- Manutenzione: un modulo vuoto non registra più un intervento da 0 €; un'assicurazione senza data non risulta in scadenza oggi.
- **Rinnova assicurazione** (pannello, servizio e dashboard): i mesi si aggiungono alla scadenza se è futura, altrimenti a oggi. Prima partivano sempre da oggi, anche nelle automazioni.
- Tipi di ricarica e di intervento salvati sempre in italiano, qualunque sia la lingua del pannello: prima, fuori dall'italiano, non venivano riconosciuti nei totali. Quelli già registrati tradotti (es. «Home», «Service») vengono corretti all'avvio e all'importazione; i nomi scritti da te restano invariati.
- Impostazioni: servizio di notifica e preavviso mostrano il valore reale e dove si cambia (prima il campo non aveva effetto). «Esporta CSV» dice che i file finiscono in `config/uconnect_ev_center_export`.
- Senza wallbox, ricariche o letture dell'auto il pannello non mostra più zeri o stime inventate.
- Il pannello si aggiorna al massimo una volta al secondo, non cancella i campi non ancora salvati e non carica font da Google.
- Testi ed URL provenienti da entità e configurazione vengono filtrati prima di essere mostrati; kWh e consumi non compaiono più come valuta; corretti l'orario «07:60» e diversi testi di notifica.
- Cambiare in Configura prezzi, capacità, obiettivo, orari e soglie aggiorna le entità corrispondenti.
- La dashboard generata non viene più riscritta per intero: si aggiorna solo la scheda del pannello, le modifiche fatte a mano restano. Corretta la creazione automatica su Home Assistant 2025.11.
- Tutti i servizi hanno campi guidati e tradotti; rimuovendo l'ultima auto i servizi spariscono.

### Progetto

- Workflow GitHub con permessi minimi e azioni fissate a una versione precisa; la validazione ora esegue i test.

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

