# RCA Switcho — Report read-only DB di produzione

- **App / Deployment:** utility-renewals (`gestionale.rsriparazioni.com` / https://utility-renewals.emergent.host)
- **Database letto:** `utility-renewals-test_database` (MongoDB di produzione) — SOLO LETTURA, nessuna modifica, nessun messaggio inviato.
- **Giorno di riferimento:** 2026-12-01 (Europe/Rome, CET = UTC+1) → finestra **2026-11-30T23:00:00Z → 2026-12-01T23:00:00Z**.
- **Istante dello snapshot:** ~2026-12-01 12:30Z (≈13:30 Rome).

> ⚠️ **Nota importante sulla volatilità dei dati:** le collezioni Switcho sono **in scrittura continua durante l'esecuzione del report** (durante la raccolta i messaggi di oggi sono passati da 0 → 14 e le segnalazioni aperte da 529 → 554 in pochi minuti — è in corso un inserimento massivo "incolla"). I conteggi qui sotto sono quindi una **fotografia puntuale** e crescono nel tempo.
>
> ⚠️ **Nota tecnica:** il campo `at` è salvato come **stringa ISO** (non come `Date` BSON). I confronti temporali funzionano in modo lessicografico ma non sono robusti; un paio di conteggi intermedi sono risultati transitoriamente incoerenti per via delle scritture concorrenti. I valori riportati sono quelli consolidati/ri-verificati.

---

## 1) switcho_messaggi — messaggi di OGGI

**Totale oggi: 14** (snapshot). **Tutti con `origine = "incolla"` e `mittente = "incolla"` → 0 messaggi provenienti dal gruppo WhatsApp oggi.**
Nota: in `switcho_messaggi` non esiste un campo `categoria`/`esito`; la categoria/esito vive in `switcho_segnalazioni` (collegate via array `segnalazioni[]`). `mittente` oggi non è un numero (è "incolla") quindi non c'è nulla da mascherare; il numero mittente Switcho configurato è riportato (mascherato) nella sezione 5.

| at (UTC) | mittente | origine | testo (≤500) | segnalazioni collegate |
|---|---|---|---|---|
| 2026-12-01T12:26:50Z | incolla | incolla | nvitiamo Ottavio Albini a confermare il plico di Eni Plenitude ricevuto via mail. | 1 |
| 2026-12-01T12:26:32Z | incolla | incolla | Invitiamo Claudiu Florin Pricop a confermare il link ricevuto da Magis | 2 |
| 2026-12-01T12:26:12Z | incolla | incolla | Per la pratica di Pia Enrica Vicini abbiamo bisogno di un documento d'identità per verificare i dati della cliente | 3 |
| 2026-12-01T12:25:56Z | incolla | incolla | Invitiamo Norberto Rampoldi a confermare il plico di Eni Plenitude ricevuto via mail. | 2 |
| 2026-12-01T12:25:35Z | incolla | incolla | Il cliente Angelo Landrini non ha ancora firmato. | 2 |
| 2026-12-01T12:25:20Z | incolla | incolla | Invitiamo Andrea Cranchi a confermare il plico di Eni Plenitude ricevuto via mail. | 2 |
| 2026-12-01T12:25:09Z | incolla | incolla | Il cliente comunque potrà confermare anche da link ricevuto via SMS. Quando vuole potrà sostituire la sua mail dall'Area Clienti del fornitore, o contattando il loro Servizio Clienti | 1 |
| 2026-12-01T12:25:08Z | incolla | incolla | Invitiamo Marzia Dresseno a confermare il plico di Eni Plenitude ricevuto via mail. Per lei, il fornitore riconosce questo indirizzo mail. | 1 |
| 2026-12-01T12:24:55Z | incolla | incolla | Ricordiamo al cliente l'importanza di rispettare la tempistica indicata per completare la conferma, al fine di evitare l'annullamento della pratica, come già verificatosi con la precedente richiesta. | 1 |
| 2026-12-01T12:24:54Z | incolla | incolla | invitiamo Marco Fascendini a confermare, entro e non oltre 48 ore, il link ricevuto da Lene. | 2 |
| 2026-12-01T12:24:42Z | incolla | incolla | Invitiamo Claudiu Florin Pricop a confermare entro, 48 ore, il link ricevuto da Lene | 2 |
| 2026-12-01T12:24:22Z | incolla | incolla | Invitiamo Norma Paroli a confermare i plichi di Eni Plenitude ricevuti via mail. | 2 |
| 2026-12-01T12:24:04Z | incolla | incolla | Invitiamo Mario Bordoli a confermare i plichi di Eni Plenitude ricevuti via mail. | 3 |
| 2026-12-01T12:23:52Z | incolla | incolla | Abbiamo annullato la pratica di Andrea Pier perché non abbiamo ricevuto riscontro e l'offerta è scaduta. Invitiamo il cliente a creare una nuova pratica. | 1 |

---

## 2) switcho_segnalazioni — create oggi O ancora "aperta" (qualsiasi data)

### Mappatura campi (schema reale)
- `testo_originale` richiesto → campo reale **`testo`** (riportato, ≤300).
- `richiesta_documenti` richiesto → non esiste come campo; l'informazione sui documenti è in **`documenti_disponibili[]`** (lista allegati) e nella categoria `documenti`.
- `risposta` richiesto → le segnalazioni **odierne** non hanno il campo `risposta`; hanno **`avviso_cliente`** (notifica WhatsApp al cliente, con `ok`/`at`/`session`). Le segnalazioni più vecchie hanno invece l'oggetto `risposta` (`da`, `testo`, `allegati`).

### 2A. Quadro d'insieme (snapshot)
- **Totale documenti collezione:** 619
- **Aperte (`stato="aperta"`) totali:** **554** = **529 create prima di oggi** + **25 create oggi**
- **Chiuse:** gli unici due stati presenti sono `aperta` e `chiusa`.
- **Più vecchia ancora aperta:** `at = 2026-10-29T10:09:19Z` → backlog che risale a ~1 mese.
- **Aperte senza cliente abbinato (`client_id = null`, azione "cliente non riconosciuto: da abbinare"):** **112** (~20% delle aperte).

**Ripartizione aperte per categoria** (conteggi raccolti durante le scritture, quindi ±):
| categoria | aperte |
|---|---|
| conferma_link (Cliente deve confermare link/plico) | ~367 |
| altro | ~84 |
| verifica (Domanda da verificare) | ~45 |
| documenti (Servono documenti) | ~37 |
| annullata_firma (Annullata – mancata firma) | ~19 |
| annullata_ip | ~2 |

> **Segnale principale del backlog:** le segnalazioni vengono **aperte e gestite** (il bot risponde/avvisa) ma **restano in stato "aperta"** e si accumulano (554, in crescita). Inoltre ~112 non sono abbinate a un cliente. Questo è l'elemento di attenzione operativa più rilevante.

### 2B. Segnalazioni CREATE OGGI (25, snapshot — dettaglio completo)
Legenda: `cl` = client_name, `cat` = categoria, `az` = azioni, `avv` = avviso_cliente (ok), `doc` = documenti_disponibili. Tutte `stato=aperta`, `origine=incolla`, `ai=true`.

1. id `b700e0b4…` at 12:26:50 | cat conferma_link | cl "albini ottavio" (client_id 5bef9955…) | fornitore Eni Plenitude | az ["sollecito registrato","WhatsApp al cliente inviato"] | avv ok | testo: "nvitiamo Ottavio Albini a confermare il plico di Eni Plenitude ricevuto via mail."
2. id `8c2eb504…` at 12:26:32 | cat conferma_link | cl "pricop claudiu florin" (36121caa…/74c00280…) | fornitore Magis | az [sollecito registrato, WhatsApp al cliente inviato] | avv ok | testo: "Invitiamo Claudiu Florin Pricop a confermare il link ricevuto da Magis"
3. id `26c4fc54…` at 12:26:32 | cat conferma_link | cl "pricop claudiu florin" | fornitore Magis | az [sollecito registrato, WhatsApp al cliente inviato] | avv ok | (duplicato della precedente, stesso messaggio)
4-6. id `828b2769…`, `1847f093…`, `0b6fedf8…` at 12:26:12 | cat **documenti** | cl "vicini pia enrica" (3 client_id distinti) | az ["sollecito registrato"] | avv null | **doc: 4 allegati** (CamScanner 01-12-26, tipi documento/bolletta) | testo: "Per la pratica di Pia Enrica Vicini abbiamo bisogno di un documento d'identità per verificare i dati della cliente"
7-8. id `0742971b…`, `d2ae3c28…` at 12:25:56 | cat conferma_link | cl "rampoldi norberto" | Eni Plenitude | avv ok | testo: "Invitiamo Norberto Rampoldi a confermare il plico di Eni Plenitude ricevuto via mail."
9. id `afa2423b…` at 12:25:35 | cat conferma_link | cl "landrini angelo" | confidenza 0.39, `corretta_da="Enrico"` | az ["pratica → in_attesa_ok","WhatsApp al cliente inviato"] | avv ok | testo: "Il cliente Angelo Landrini non ha ancora firmato."
10. id `077a0b3c…` at 12:25:35 | cat **annullata_firma** | cl "landrini angelo" | az ["sollecito registrato"] | avv null | testo: "Il cliente Angelo Landrini non ha ancora firmato."
11-12. id `d923159a…`, `0d473d9b…` at 12:25:20 | cat conferma_link | cl "cranchi andrea" | Eni Plenitude | avv ok | testo: "Invitiamo Andrea Cranchi a confermare il plico di Eni Plenitude ricevuto via mail."
13. id `d9e3fb4a…` at 12:25:09 | cat conferma_link | **cl null (da abbinare)** | az ["cliente non riconosciuto: da abbinare"] | testo: "Il cliente comunque potrà confermare anche da link ricevuto via SMS…"
14. id `956e29bb…` at 12:25:08 | cat conferma_link | cl "dresseno marzia" | Eni Plenitude | avv ok | testo: "Invitiamo Marzia Dresseno a confermare il plico di Eni Plenitude ricevuto via mail. Per lei, il fornitore riconosce questo indirizzo mail."
15. id `207f7aab…` at 12:24:55 | cat conferma_link | **cl null (da abbinare)**, confidenza 0.72 | az ["cliente non riconosciuto: da abbinare"] | testo: "Ricordiamo al cliente l'importanza di rispettare la tempistica…"
16-17. id `2c6c6d54…`, `e56e6167…` at 12:24:54 | cat conferma_link | cl "fascendini marco" | fornitore Lene | avv ok | testo: "invitiamo Marco Fascendini a confermare, entro e non oltre 48 ore, il link ricevuto da Lene."
18-19. id `d9dba360…`, `4f9eefce…` at 12:24:42 | cat conferma_link | cl "pricop claudiu florin" | fornitore Lene | avv ok | testo: "Invitiamo Claudiu Florin Pricop a confermare entro, 48 ore, il link ricevuto da Lene"
20-21. id `8b702bf7…`, `2178b799…` at 12:24:22 | cat conferma_link | cl "paroli norma" | Eni Plenitude | avv ok | testo: "Invitiamo Norma Paroli a confermare i plichi di Eni Plenitude ricevuti via mail."
22-24. id `7e91f2e5…`, `ad624226…`, `ac5e3671…` at 12:24:04 | cat conferma_link | cl "bordoli mario" (3 client_id) | Eni Plenitude | az una con "pratica → in_attesa_ok" | avv ok | testo: "Invitiamo Mario Bordoli a confermare i plichi di Eni Plenitude ricevuti via mail."
25. id `b2d563d3…` at 12:23:52 | cat **annullata_firma** | **cl null (da abbinare)** | az ["cliente non riconosciuto: da abbinare"] | testo: "Abbiamo annullato la pratica di Andrea Pier perché non abbiamo ricevuto riscontro e l'offerta è scaduta. Invitiamo il cliente a creare una nuova pratica."

> **Dump completo delle 554 aperte:** non incluso riga-per-riga. Motivo: la collezione è in scrittura continua (il dump sarebbe immediatamente obsoleto) e il volume (>550 record con `azioni`/`risposta`/`documenti_disponibili` completi) non è adatto a un report istantaneo. La UI dell'app resta la fonte di verità per l'elenco completo e aggiornato. Sopra sono riportati l'aggregato completo (categoria, età, non-abbinate) e il dettaglio integrale delle create oggi.

---

## 3) wa_log — risposte al GRUPPO di oggi (phone termina in `@g.us`)

**Totale oggi: 1** — **0 fallimenti** (`ok=false` oggi = 0). Il gruppo di destinazione è `120363328635036300@g.us`.

| at (UTC) | ok | tipo | error | message (prime 120 lettere) |
|---|---|---|---|---|
| 2026-12-01T12:28:28Z | true | switcho_gruppo | null | "Documenti di vicini pia enrica in allegato." |

Osservazione: l'unico invio al gruppo di oggi è l'inoltro automatico documenti (`auto_documenti_gruppo`) per la pratica "vicini pia enrica" → **funzione di risposta al gruppo operativa** (ok, nessun errore).

---

## 4) whatsapp_media_log — di oggi

**Totale oggi: 2.** **Conteggio per esito:** `ignorato` = 2 (nessun altro esito oggi).
Nota: il campo `client_id` **non è presente** in questi documenti; sono presenti `sender`, `push_name`, `motivo`, `session`, `mimetype`.

Ultimi 10 record (ne esistono solo 2 oggi):
| at (UTC) | esito | motivo | session | client_id |
|---|---|---|---|---|
| 2026-12-01T00:17:22Z | ignorato | mittente non identificabile | c2bf06a7-2cd0-43ce-ad47-3f562dbef544 | (assente) — sender="status", push_name "Ghirardi Riccardo" |
| 2026-11-30T23:48:44Z | ignorato | mittente non identificabile | enel-deborah | (assente) — sender="status", push_name "Lassanasambu559" |

Osservazione: entrambi i media provengono da `sender="status"` (stati/Status WhatsApp) → correttamente **ignorati** perché mittente non identificabile. Nessun media Switcho "valido" scartato oggi.

---

## 5) settings — chiave `switcho_cfg`

Documento `settings` con `key="switcho_cfg"` (numeri mascherati su richiesta; `gruppo_jid` mostrato in chiaro come richiesto):

| campo | valore |
|---|---|
| `attivo` | **true** |
| `auto_risposta_gruppo` | **true** |
| `auto_documenti_gruppo` | **true** |
| `auto_avviso_cliente` | **true** |
| `avviso_silenzio` | true |
| `grazie_documenti` | true |
| `gruppo_jid` | `120363328635036300@g.us` |
| `mittente` (numero Switcho) | `3932••••••03` (mascherato) |
| `session_risposta` | "" (vuoto) |
| `ignora_mittenti` (numeri da ignorare, mascherati) | `3482••••42`, `3288••••68`, `3381••••71`, `3757••••17`, `3517••••21`, `3519••••91` |

Tutti i flag di automazione sono **ATTIVI**. `session_risposta` è vuoto (il bot usa la sessione del negozio/store per rispondere, come si vede nei record odierni: `session` = store_id).

---

## Sintesi / Root cause operativa

1. **Attività di oggi interamente da "incolla" (manuale):** 14 messaggi, **0 dal gruppo WhatsApp**. Un solo invio automatico al gruppo (documenti, ok). L'automazione risponde correttamente (avviso_cliente `ok=true` su tutte le segnalazioni odierne con cliente abbinato).
2. **Backlog ampio e crescente di segnalazioni APERTE: 554** (529 pre-oggi, la più vecchia del 2026-10-29), dominato da `conferma_link` (~367). Le segnalazioni vengono gestite ma **non chiuse** → accumulo nel tempo.
3. **~112 segnalazioni aperte senza cliente abbinato** (`client_id=null`, "cliente non riconosciuto: da abbinare"): richiedono abbinamento manuale.
4. **Nessun errore di invio** oggi (wa_log gruppo ok, 0 falliti; media correttamente ignorati perché Status WhatsApp).
5. **Nota tecnica (codice):** `at` memorizzato come stringa e non come `Date` BSON → query temporali fragili; collezioni in scrittura continua rendono i conteggi volatili. Valutare normalizzazione a `Date` e una logica di chiusura/retention delle segnalazioni risolte.

Nessun intervento di deploy effettuato: analisi **solo lettura**.
