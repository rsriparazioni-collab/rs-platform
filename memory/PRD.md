# PRD — Gestionale Utenze Luce & Gas

## Problem statement originale
Gestionale per utenze clienti con rinnovi a 10 mesi (utenza 12 mesi, attivazione 2 mesi dopo la data contratto). Dati: nome, cognome, CF, P.IVA (business), indirizzo, POD, PDR, IBAN, mail, telefono, kW, tipo bolletta (luce/gas), fornitore provenienza (lista mercato libero IT), costi attuali e nuovi (€/kWh o €/Smc + spese fisse), date verifica/cambio, fisso/variabile, privacy firmata, pagato/non pagato (reset a 6 mesi), note, 13 tipologie di lavorazione. Negozi/venditori con pagato/non pagato e reset 6 mesi. Operatori con statistiche lavorazioni mensili. Alert pagamenti negozi. RBAC: admin (Devis) vede tutto, operatore (Deborah) vede tutto, negozio vede solo i suoi clienti. Utente vuole importare i contatti da un Google Sheet esistente (una pagina/tab per negozio).

## Scelte utente
- Auth: email+password con ruoli (accesso secondario rispetto al sito WordPress/Elementor)
- Admin = **Enrico** (email rsriparazioni@gmail.com, nome corretto da Devis a Enrico il 2026-09-07 su preview+produzione+seed; Devis resta venditore esterno)
- Alert anche via email a cambiaora.rs@gmail.com (confermata dall'utente il 2026-09-04)
- Design moderno (slate/azure, Outfit+Inter)
- Import: link Google Sheet condiviso, colonne corrispondenti ai campi, una pagina per negozio

## Architettura
- Backend: FastAPI + MongoDB (motor), JWT Bearer (24h), bcrypt, brute-force lockout 5 tentativi/15 min
- Email: Emergent managed Resend (proxy integrations.emergentagent.com), digest alert giornaliero via cron (.emergent/crons.yml, 07:00 Europe/Rome) + invio manuale admin
- Frontend: React + Tailwind + shadcn, pagine: Login, Dashboard, Clienti, Negozi, Operatori, Utenti
- Logica date: attivazione = contratto +2m, rinnovo = contratto +10m, scadenza = attivazione +12m; pagato_effettivo calcolato dinamicamente (reset a 6 mesi)

## Implementato (2026-09-04)
- Auth completa + seed utenti: admin rsriparazioni@gmail.com, deborah/michael/lorenzo/kevin (@cambiaora.local)
- RBAC server-side su clients/stores/users/operators + route guard frontend
- CRUD clienti con form completo, timeline contratto, storico lavorazioni, mark-paid
- Negozi: card con contratti mese, stato pagamento, paga, aggiungi
- Operatori: statistiche mensili per operatore
- Utenti: creazione, ruoli, assegnazione negozi, can_view_all, reset password, attiva/disattiva/elimina
- Dashboard: KPI, centro alert, breakdown lavorazioni
- Import Google Sheet: pagina singola (link con gid o sheet_name) o tutte le pagine (match nome pagina = nome negozio), mappatura automatica colonne + parser dedicato formato gestionale (2 tabelle affiancate, date seriali Excel, tariffe "0,14 10")
- Login page brandizzata CambiaOra (logo in /app/frontend/public/cambiaora-logo.jpg, gradiente fuchsia/violet/blue)
- IMPORT REALE ESEGUITO (2026-09-04) da foglio 19pEn41GLbJi6iI6BQ7v83idmro4GUoazUwdLGBUuksY: Tirano 14, Sondalo 26, Sondrio 413, Gravedona 17 → totale ~463 clienti
- Email alert corretta: cambiaora.rs@gmail.com (digest verificato, email_id ricevuto)
- Negozio "Ipro" creato (referente Deborah) + tab ipro importato: 8 clienti (2026-09-04)
- Clienti di Devis restano nel negozio Sondrio, gestiti da Deborah (decisione utente); Deborah assegnata come operatrice su tutti i clienti Sondrio + Ipro (431 clienti)
- Allegati documenti/bollette: upload PDF/JPG/PNG/WEBP su object storage (EMERGENT_LLM_KEY), download, soft-delete, "PDF unico" (merge pypdf) — verificato E2E
- WhatsApp: microservizio Node.js Baileys (/app/whatsapp-service, porta 3001, supervisor program "whatsapp"), QR in pagina WhatsApp (admin), invio link privacy dalla scheda cliente + richiesta recensione automatica dopo 5 minuti (coda whatsapp_queue + cron /api/cron/whatsapp-due ogni 5 min)
- Export report Excel stampabile: GET /api/export/clients.xlsx (rispetta permessi ruolo), pulsante "Esporta Excel" in Clienti
- Creazione utenti aperta a tutti i ruoli (solo admin può creare admin); pagina Utenti visibile a tutti, tabella solo admin
- NOTA: wp-login del sito .com è bloccato dal WAF per richieste server-side, MA l'endpoint https://rsriparazioni.com/api/proxy.php (generateOtp + register) è raggiungibile: la privacy viene compilata e inviata in automatico dal gestionale (servizioCategoria=CambiaOra, mappa negozi: tirano/sondalo/sondrio/grosio/gravedona)
- Flusso privacy completo: pulsante "Invia link privacy" → 1) registrazione automatica sul sito con OTP 2) WhatsApp con link .it 3) recensione Google dopo 5 min. Testato E2E con cliente fittizio "TEST GESTIONALE" (DA ELIMINARE dal sistema registrazioni del sito)
- Test: 42/42 pytest backend, E2E frontend verificato (testing agent iterazione 1)

## Credenziali
Vedi /app/memory/test_credentials.md

- Deploy readiness: pino aggiunto a whatsapp-service, [program:whatsapp] spostato in supervisord.conf, CORS da CORS_ORIGINS env, proiezioni MongoDB su list_clients/build_alerts/export — deployment_agent: PASS (2026-09-04)
- Code Quality Report applicato (2026-09-04): auth migrata a cookie httpOnly gu_token (niente localStorage), paid_on inizializzato in effective_pagato, refactor seed_data/parsers/import in helper functions, Clienti.jsx diviso in ClientDetail.jsx, useMemo nav Layout, hook deps sistemati, console.warn craco in dev-only, test aggiornati (44/44 pass incluse 2 nuove verifiche cookie auth)
- Security fix iterazione 2 (2026-09-04): escalation privilegi chiusa su POST /api/users (non-admin solo ruolo negozio, can_view_all forzato false, store_ids limitati ai propri), PATCH /clients con exclude_unset, CORS_ORIGINS esplicito, Utenti.jsx: non-admin senza tabella/select ruolo + info box, titolo a11y su Sheet dettaglio — test 53/53 pass
- DEPLOY ATTIVO su https://utility-renewals.emergent.host (DB produzione con 488 clienti). Schermata bianca /whatsapp dell'utente = cache browser stale dopo redeploy (RCA testing agent iterazione 3, non riproducibile su browser pulito). /api/whatsapp/qr reso robusto (200 con qr null se servizio down). CORS_ORIGINS include preview + emergent.host + gestionale.rsriparazioni.com
- ⚠️ Microservizio WhatsApp (Baileys, porta 3001) NON attivo in produzione: il deploy Emergent non avvia programmi supervisor custom. Scansione QR per ora solo dalla preview; per produzione serve verifica supporto Emergent
- Iterazione 4 (2026-09-05): bug schermata bianca form NON riproducibile (cache utente dopo redeploy); aggiunta protezione dati non salvati su ClientForm (beforeunload + conferma chiusura con baseline snapshot, fix pulsante Annulla); "bomba"/"gravetta" segnalate dall'utente = cognomi reali di clienti nel DB (es. Riccardo Bombace), non errori di testo
- Test aggiornati per dati reali (conteggi dinamici RBAC/dashboard, ricerca multi-campo): 42/42 pass
- INCIDENTE UTENTE: dominio ROOT rsriparazioni.com collegato all'app Emergent invece del sottodominio → il sito WordPress non è toccato, serve ripristino DNS (A record → 81.88.52.225) e custom domain su gestionale.rsriparazioni.com

## Moduli servizi (2026-09-06)
- Nuova collezione `servizi`: riparazione / accessori / vendita / sim / internet / fisso, collegati a client_id (cliente unico multi-servizio)
- Riparazioni: 9 stati lavorazione, foto allegati, prezzo consigliato automatico = (componente + 2€ trasporto + max(minuti,30)×0,22775 + 60€ margine) × 1.22 con ricambio; (30€ + minuti×0,22775) × 1.22 senza ricambio — verificato 149.14 su test
- Telefonia: operatori SIM/Internet/Fisso, ICCID, attivazione, vincolo mesi, scadenza calcolata, report /api/vincoli con countdown
- Permessi: user.sections (energia/riparazioni/telefonia) con gate server-side; ruolo tecnico = tutte le riparazioni; negozio = solo propri store
- Review WhatsApp per negozio: stores.review_link (seed: Tirano, Sondrio, Gravedona, Morbegno — Sondalo/Grosio senza link, refuso utente); coda con message salvato; admin edita link in pagina Negozi
- Privacy automatica anche per servizi (mappa su categorie sito: riparazione→TELEFONIA/Riparazione, sim→SIM, internet/fisso→INTERNET)
- Pagine nuove: Riparazioni.jsx, Telefonia.jsx (tab Servizi+Vincoli), ServizioForm.jsx (picker cliente esistente/nuovo), ServizioDetail.jsx (stato, foto, prezzo, WA); ClientDetail mostra servizi collegati; Dashboard +2 KPI (servizi attivi, vincoli 60gg); Utenti con sezioni + ruolo tecnico; Negozi con review_link editabile
- Verifiche: 53/53 pytest, tecnico vede tutte riparazioni + 403 su sim, vincoli ok, prezzo ok, UI navigabile

## Aggiornamenti (2026-09-06, sessione 2)
- Login con doppio logo: CambiaOra + RS Riparazioni (/app/frontend/public/rs-logo.png), desktop e mobile — verificato con screenshot
- Risposta supporto Emergent su microservizio WhatsApp in produzione: processi supervisor custom NON supportati nel deploy standard; soluzione consigliata = hosting esterno (Railway/Render/VPS) con comunicazione HTTP verso il backend FastAPI, oppure contattare support@emergent.sh con job ID per soluzioni future. QR per ora scansionabile solo dalla preview
- Widget "Scadenze della settimana" in Dashboard: endpoint GET /api/scadenze-settimana (rinnovi energia ≤7gg, vincoli telefonia ≤7gg, riparazioni in stato "pronto"), rispetta sezioni e scoping per ruolo; pannello a 3 colonne con link a Clienti/Telefonia/Riparazioni. Verificato: admin vede 9 rinnovi reali, utente negozio Sondalo correttamente a 0, 53/53 pytest pass

## Mega-blocco Magazzino/Ritiri/Scheda/Premium (2026-09-06, sessione 2)
- Magazzino: collezione `magazzino`, giacenza per negozio (admin/tecnico vedono tutto, negozio solo il proprio), CRUD + movimento carico/scarico, pagina /magazzino
- Riparazioni: campi codice_sblocco_tipo/codice_sblocco (simbolo/pin/password), account_email/account_password dispositivo, operazioni svolte; numero_riparazione progressivo per negozio (contatori in collezione `counters`, default RIP — in attesa formato foglio Google riparazioni privato 1IogWl5...)
- Ricambi da magazzino nella riparazione: POST/DELETE /api/servizi/{id}/ricambi scala/ripristina giacenza
- Scheda riparazione PDF stampabile (fpdf2, logo RS): GET /api/servizi/{id}/scheda
- Ritiri usato: collezione `ritiri`, bolla PDF (template allegato utente) su object storage, numerazione per negozio da foglio Google: M8+ Morbegno, SO7+ Sondrio, G3+ Gravedona, T1 Tirano, SA1 Sondalo, GR1 Grosio (store "Sondrio Grosio" → GR). Pagina /ritiri con download PDF
- Premium: GET /api/clients calcola premium_step (1-3 categorie servizi: energia/telefonia/riparazioni), badge in tabella Clienti
- Verifiche E2E main agent: tutti PASS (M8, RIP1, giacenze, PDF %PDF, premium). Testing agent lanciato per UI + scoping
- Ricambi cross-negozio (2026-09-06): GET /api/magazzino/disponibilita?q= raggruppa per nome e mostra giacenza di TUTTI i negozi (prezzi visibili solo a chi ha accesso al negozio); nel dettaglio riparazione box auto "Compatibili con {dispositivo}" + ricerca con chip per negozio; "Usa" consentito SOLO per articoli del negozio della riparazione (invariante inventario, anche admin → 400 con invito a spostamento manuale). Nuova categoria magazzino "rigenerati" (pezzi rigenerati/usati): prezzo inserito a mano all'assegnazione (prezzo_manuale)
- Testing agent iterazione 6: 10/10 scenari PASS; bug bloccante trovato e risolto in-loop (import PREMIUM_STEPS/Crown mancanti in Clienti.jsx); contatore ritiri Morbegno riallineato a M8 dopo i test (counters: ritiro:<store_id> seq=8)
- WhatsApp MULTI-NUMERO (2026-09-06): service.js riscritto multi-sessione (una sessione Baileys per store_id + "default" fallback; auth per sessione in AUTH_INFO_PATH/<session_id>; /status ritorna lista sessioni, /qr?session=, /pair {session, phone}, /send {session} con fallback a default). Backend: wa_send(session=...) instradato per venditore_id del cliente in privacy/review/queue (queue salva session). Pagina WhatsApp: card per negozio con stato, QR on-demand e pairing code per numero. Pairing code testato su Railway (codice generato OK). Deploy Railway: SUCCESS. Pulizia: negozi "TEST_Negozio" (residui QA) eliminati dal DB. PENDING: utente deve collegare ogni numero di negozio dalla pagina WhatsApp (QR o codice)
- DEPLOY READINESS (2026-09-06): deployment_agent PASS dopo 2 fix — .gitignore non blocca più gli .env (Emergent deploy ne ha bisogno), _seed_clients eseguito solo con ENVIRONMENT=development (niente dati demo in produzione; seed admin/users/stores idempotenti restano attivi). 53/53 pytest OK. Pronto per redeploy produzione: utente preme il pulsante Deploy/Pubblica nella UI Emergent
- NUMERAZIONE RIPARAZIONI ALLINEATA AI FOGLI GOOGLE (2026-09-06): i fogli non hanno numero di protocollo (colonna "numero" = telefono), quindi contatori seedati dal CONTEGGIO righe: Morbegno M109, Sondrio SO33, Gravedona G9, Tirano T7, Sondalo SA13, Grosio GR2 (stessi prefissi dei ritiri). Verificato E2E: nuova riparazione Morbegno → M109 assegnato, contatore resettato dopo test
- IMPORT STORICO RIPARAZIONI (2026-09-06): 167 riparazioni importate dai 6 fogli Google (marker import_state:riparazioni_fogli_v1, idempotente), 158 clienti creati/abbinati (match per telefono o nome+cognome nel negozio; nuovi clienti con lavorazione vuota, import_source="fogli_riparazioni"). NUMERAZIONI SEPARATE: riparazioni R+prefisso (RM109, RSO33, RG9, RT7, RSA13, RGR2), ritiri invariati (M8, SO7, G3, T1, SA1, GR1)
- Campo cliente_contattato (bool) aggiunto a servizi internet/fisso: switch nel form (servizio-contattato-switch) + display nel dettaglio
- Login: loghi ridisegnati — card bianche uguali 176px con alone sfumato emerald/sky (desktop) e 112px (mobile)
- Guida PDF progetto: /app/frontend/public/Guida_Gestionale_CambiaOra_RS.pdf (4 pagine: presentazione, ruoli, tutti i moduli con inserimento+gestione, consigli operativi) — scaricabile da /Guida_Gestionale_CambiaOra_RS.pdf
- Miglioramenti (2026-09-06 sera): alert "Magazzino sotto scorta" in Dashboard (build_alerts + pannello amber, ≤2pz); log invii WhatsApp (collezione wa_log in wa_send, GET /api/whatsapp/log, sezione "Ultimi invii" in pagina WhatsApp); KPI "WhatsApp connessi X/Y" in Dashboard (GET /api/whatsapp/sessions-summary); export Excel magazzino + ritiri (GET /api/magazzino/export, /api/ritiri/export via openpyxl, helper _xlsx_response; downloadBlob aggiunto a lib/api.js, fmtDateTime a constants.js)
- Branding finale (2026-09-06): nuovi loghi ufficiali CambiaOra (con tagline) e RS Riparazioni (con sedi) sostituiti in /frontend/public (RS convertito in PNG via PIL); titolo login "Gestionale RS & CambiaOra: tutto sotto controllo." + descrizione aggiornata allo scope attuale; script rigenerabili: /app/backend/make_guide.py e make_pptx.py
- Presentazione squadra: /app/frontend/public/Presentazione_Gestionale_RS_CambiaOra.pptx (10 slide, python-pptx, colori brand fuchsia/viola)
- CODE QUALITY REVIEW (2026-09-06, iterazione 8 testing agent 6/6 PASS): fix applicati — lambda rinominata in disponibilita_magazzino (shadowing g), catch logout AuthContext ora logga, key React stabili in ServizioDetail (ricambi/compatibili/risultati) e WhatsApp log. NON applicati per falsi positivi confermati anche dal testing agent: 35 hook-deps (import di modulo e callback params non sono deps React), 19 'is vs ==' (erano 'is not None' corretti). Rinviati in backlog: refactor componenti complessi (ServizioDetail/ClientDetail/ServizioForm/ClientForm) e funzioni Python ad alta complessità — zero valore funzionale pre-go-live, da valutare dopo. Progetto PRONTO per deploy.
- VENDITORI + TERMINOLOGIE (2026-09-06 sera): collezione venditori (8 seed: Deborah/Silvio/Bruno→Morbegno, Michael→Tirano, Lorenzo→Sondalo, Seba→Sondrio Grosio, Enrico→Sondrio, Devis→esterno); pagina /operatori riscritta come "Venditori" (card con negozio, tipo, vendite, da_pagare, lista vendite con toggle Pagato via POST /clients/{id}/venditore-pagato); select "Servito da"→"Venduto da" alimentato dai venditori; campo provincia in ClientInput/ClientForm/ClientDetail. Verifiche DB: NESSUNA dicitura Gravetta/Giardini in dati o codice (BOMBACE è un cognome reale) — l'utente vedeva la vecchia UI in cache. Pulizia: 16 utenti TEST_Utente + 3 negozi TEST eliminati. Test: 53/53 pytest, venditori API OK, provincia PASS, toggle pagato PASS
- ITERAZIONE 9 (testing agent): tutto PASS — 8 card venditori con negozi corretti, CRUD venditori OK, vendite Lorenzo=1 con toggle pagato OK, provincia maxLength=2, select venditori popolata. Unico rilievo LOW: overlay ResizeObserver in dev preview (benigno, noto Radix/CRA, assente in produzione) → fix soppressione in index.js (verificato: overlay soppresso). Sidebar rebrandizzata "Gestionale RS & CambiaOra / Tutto sotto controllo"
- TEST FUNZIONALE ENRICO MANGANI (2026-09-06, testing agent iterazione 7): cliente reale + 4 servizi (riparazione RM109, SIM Iliad vincolo 2028, internet Sky Wifi 2030 con cliente_contattato, fisso TIM) — badge Premium step 3 verificato in UI, vincoli OK, privacy registrata sul sito esterno, invio WA fallito by design (nessun numero collegato) e loggato in wa_log; pairing code Railway generato OK (5W7SPVFP). Fix post-report: premium_step aggiunto a GET /api/clients/{id}, 7 negozi TEST residui eliminati (restano i 9 reali). NOTA: privacy + recensione ad Enrico vanno REINVIATE dopo il pairing del numero (l'invio fallito non ha messo in coda la recensione)
- Microservizio WhatsApp pronto per hosting esterno: PORT/bind da env (0.0.0.0), AUTH_INFO_PATH configurabile, API key opzionale (WA_API_KEY, header X-API-Key), Dockerfile + guida /app/whatsapp-service/DEPLOY.md (Railway con volume /data). Backend: WA_SERVICE_URL e WA_SERVICE_KEY da env (default locale in .env). Verificato: servizio riavviato, QR disponibile, status proxato OK
- Record "TEST GESTIONALE": NON presente nel DB del gestionale (cercato in clients/servizi/whatsapp_queue) — esiste solo nel sistema di registrazione del sito rsriparazioni.com, dove il proxy espone solo generateOtp/register (nessuna delete): eliminazione manuale dal pannello admin del sito (utente: "lo facciamo dopo")
- Baileys aggiornato a 7.0.0-rc14 (errore utente "impossibile collegare nuovi dispositivi" con QR valido = protocollo WA rifiutava la vecchia versione). WA_SERVICE_KEY generata (in backend/.env) per futura autenticazione servizio Railway. Account Railway creato dall'utente (2026-09-06), setup da completare insieme
- WHATSAPP COLLEGATO (2026-09-06): account "Cambia Ora Sondrio" (393519460591), messaggio di test inviato e ricevuto dall'utente — canale di invio verificato E2E in preview
- RAILWAY DEPLOY RIUSCITO (2026-09-06): servizio WhatsApp online su https://tranquil-clarity-production-b9ba.up.railway.app (progetto jubilant-elegance, servizio tranquil-clarity). Fix applicati via CLI/API con project token: rootDirectory azzerata (era il blocco del build Railpack), package.json main→service.js + scripts.start, volume /data creato (id 8cf86842), API key attiva (401 senza chiave verificato). backend/.env ora punta WA_SERVICE_URL al dominio Railway. SERVIREBbe eliminare il servizio "rs-platform" (offline, token non autorizzato a cancellarlo — utente può farlo da UI). ULTIMO PASSO: scansione QR del servizio Railway (sessione nuova, salvata su volume) — QR verificato visibile sulla pagina WhatsApp in preview (proxy backend→Railway OK). Dopo la scansione serve REDEPLOY su Emergent per portare WA_SERVICE_URL in produzione. Token Railway progetto: revocabile dopo il collaudo

## Import riparazioni storiche in produzione (2026-09-07)
- ESEGUITO IN PRODUZIONE dopo redeploy: 167 servizi (M108/SO32/SA12/G8/T6/GR1), 158 clienti, 146 pagate, counters allineati. Verificato via API per negozio.
- Causa pagina bianca /whatsapp segnalata da utente: 401 su /auth/me (sessione assente) → l'app non reindirizzava al login. Da migliorare il redirect.

## WhatsApp produzione collegato + rinomina menu (2026-09-07)
- Utente ha fornito i 6 link dei fogli riparazioni (Morbegno 1IogWl5..., Gravedona 1VmPtZ..., Tirano 1lP7mJ..., Grosio 15qcxX..., Sondrio 197nm4..., Sondalo 1LAOpP...)
- Nuovo endpoint POST /api/admin/import-riparazioni-storiche (admin, idempotente con marker import_state:riparazioni_fogli_v1): legge i 6 fogli, matcha clienti per telefono o nome+cognome nel negozio, crea servizi riparazione con numerazione R+prefisso (RM/RSO/RG/RT/RSA/RGR), normalizza stati ("in attesa ricambio..."→attesa_ricambio_carico ecc.), aggiorna i counters
- Testato su preview: risponde correttamente "gia_importato" (marker presente, zero duplicati). Su produzione risponde 404: SERVE REDEPLOY, poi chiamare l'endpoint una volta su gestionale.rsriparazioni.com

## WhatsApp produzione collegato + rinomina menu (2026-09-07)
- Utente ha scansionato il QR su gestionale.rsriparazioni.com/whatsapp: sessione "Cambia Ora Sondrio" (393519460591, id store Sondrio) CONNESSA su Railway — KPI dashboard 1/8
- Primo invio reale E2E in produzione: privacy + recensione a Enrico Mangani (cliente dad9dbe8, tel 3478190825) — privacy registrata sul sito + WA inviato 10:21, recensione inviata 10:34 dopo trigger manuale del cron
- Delay recensione ridotto da 5 a 2 minuti (3 occorrenze timedelta(minutes=5→2) in server.py: privacy cliente, risposta endpoint, privacy servizio)
- NOTA CRON: il secret WEBHOOK_CRON_SECRET in .env ha le VIRGOLETTE — il trigger manuale funziona solo strippando le virgolette; il cron piattaforma (crons.yml, */5min) legge il valore corretto. Authorization: Bearer <secret>, endpoint POST /api/cron/whatsapp-due
- NOTA DATI: un cliente può avere PIÙ UTENZE e più schede (es. Enrico Mangani ha 5 record: 2 privati + 3 aziende in città diverse) — NON deduplicare mai per nome/telefono. Alcune righe del foglio energia hanno telefono="morbegno"/"gravedona" (righe sporche tollerate)
- Menu sidebar rinominato (Layout.jsx): "Ritiri usato"→"Ritiri Telefoni", "Negozi"→"Gestione Negozi", "WhatsApp"→"WHP Collegamento". Gli altri (Dashboard, Clienti, Riparazioni, Telefonia, Magazzino, Venditori, Utenti) confermati OK dall'utente
- Verifiche: 54/54 pytest, recensione nel wa_log, screenshot sidebar OK

## Correzione permessi utenti (2026-09-07)
- Admin rinominato Devis → **Enrico** (l'amministratore è Enrico; Devis resta venditore esterno) su preview+produzione+seed
- **Michael: SOLO Tirano** (rimossi Sondrio e Grosio) su preview+produzione+seed
- **Seba: nuovo account** seba@cambiaora.local / Seba2026!, ruolo negozio, SOLO Grosio — creato su preview+produzione+seed
- Elimininati 10 utenti TEST_Utente residui (9 preview + 1 produzione) e fix test_user_lifecycle: ora cancella l'utente di test a fine run (stessa ricorrenza dei TEST_Negozio)
- Verifiche: Michael vede solo Tirano (23 clienti preview/17 prod), Seba solo Grosio (2/1), 54/54 pytest

## Dominio custom gestionale.rsriparazioni.com (2026-09-07)
- REDEPLOY FATTO dall'utente + migrazione produzione eseguita via POST /api/admin/migra-dati-storici: rinominato Grosio, eliminati Deriu/Devis Freelance, seedati 8 venditori, importati 58 clienti venditore (22 pagati). Verificato: login OK da dominio custom (admin + deborah/michael/lorenzo/kevin 200), dashboard carica, negozi 7 corretti, venditori OK (Devis 35/13, Deborah 20/20, Enrico 3/3)
- DB PRODUZIONE è SEPARATO dalla preview: in produzione mancano ancora storico riparazioni (167), magazzino, ritiri (tutti a 0) — importati solo in preview. Produzione: 487 clienti. DA FARE: portare storico riparazioni in produzione (serve ID foglio riparazioni 1IogWl5... completo)
- WhatsApp produzione: 0/8 connessi, backend raggiunge Railway OK — utente deve scansionare QR da gestionale.rsriparazioni.com/whatsapp

## Dominio custom: setup iniziale (2026-09-07)
- UTENTE HA COLLEGATO IL DOMINIO: HTTPS attivo (SSL provisioning completato), HTTP 301→HTTPS, /api risponde 200 dal dominio custom
- FIX LOGIN: api.js ora usa chiamate SAME-ORIGIN (`window.location.origin/api`) su qualsiasi dominio servito dall'ingress (preview, produzione, dominio custom) — il cookie httpOnly samesite=lax non passava cross-domain (frontend su rsriparazioni.com → API su emergent.host); solo localhost usa REACT_APP_BACKEND_URL. Verificato: login preview OK
- ATTENZIONE: il dominio custom serve il DEPLOY DI PRODUZIONE (DB separato, 488 clienti, dati vecchi: ancora Sondrio Grosio/Deriu/Devis Freelance, /api/venditori 404) — serve REDEPLOY da Emergent per portare codice+fix in produzione
- Nuovo endpoint POST /api/admin/migra-dati-storici (admin, IDEMPOTENTE): rinomina Sondrio Grosio→Grosio, elimina Deriu(+clienti)/Devis Freelance/TEST_Negozio, seeda gli 8 venditori se mancanti, importa colonna venditore dal foglio energia. DOPO IL REDEPLOY: chiamarlo una volta sulla produzione per allineare il DB prod (testato 2 run su preview: OK, no-op su rename/delete)
- migrate_venditori_storico.py resta come script one-shot preview (già eseguito)

## Modello compensi "pagato" (2026-09-07, confermato da utente)
- 3 flussi distinti: Cliente→Struttura (flag `pagato` cliente = incassato dalla struttura), Struttura→Negozio (pulsante "Paga" su Negozi = promemoria compenso GLOBALE versato al negozio), Struttura→Venditore (toggle venditore_pagato per singola vendita). Niente automazioni a blocco, niente storico pagamenti, niente importi in € per ora: solo conteggi. Reset a 6 mesi come già esistente.
- GET /api/stores ora include `clienti_incassati` (clienti con pagato_effettivo=true): card Negozi a 3 colonne con box "Incassati struttura" (verde se >0) — base per la divisione compensi
- GET /api/venditori/{id}/vendite ora include `incassato_struttura` per ogni vendita: nella lista vendite venditore ogni riga mostra "Incassato/Non ancora incassato dalla struttura" + toggle Pagato venditore
- Sottotitolo pagina Negozi aggiornato per spiegare la semantica dei due flag
- Verifiche: 54/54 pytest, API stores/vendite OK (Sondrio 87 incassati, Devis 8/35), screenshot Negozi + Venditori OK

## Pulizia negozi (2026-09-07)
- Negozi attivi definitivi (7): Sondrio, Morbegno, Gravedona, Sondalo, Tirano, Grosio, Ipro
- "Sondrio Grosio" rinominato in "Grosio" (ID invariato: venditore Seba, utente Michael e contatori GR/RGR intatti); seed in server.py e make_guide.py aggiornati
- Eliminati: Deriu (+1 cliente demo Franco Colombo), Devis (Freelance) (0 clienti, Devis resta venditore esterno), 5 TEST_Negozio complessivi
- Nuovo endpoint DELETE /api/stores/{id} (solo admin, 400 se il negozio ha clienti, ripulisce store_ids utenti e store_id venditori); test aggiornati con cleanup automatico TEST_Negozio + nuovo test blocco delete con clienti → 54/54 pytest, DB resta pulito dopo i test
- NOTA RICORRENZA RISOLTA: i TEST_Negozio ricomparivano perché test_list_and_mark_paid_and_create non faceva cleanup; ora il test elimina il negozio creato

## Backlog prioritizzato
- P0: utente deve scansionare il QR WhatsApp (pagina WhatsApp) con il numero 3519460591 per attivare gli invii
- P1: notifiche email ai negozi quando viene registrato il loro compenso
- P1: logica calcolo compensi (energia a rinnovo per Devis/Deborah/Kevin/Bruno; SIM/internet mensile per Michael/Lorenzo/Seba) — da fare dopo aver reso il sistema affidabile
- P1: dominio custom gestionale.rsriparazioni.com → utente deve collegarlo da dashboard Emergent (Deployments → Link domain) + DNS CNAME dal provider
- P2: statistiche avanzate per fornitore/periodo
- P2: sync bidirezionale bolle ritiro → fogli Google

## Import venditore storico (2026-09-07)
- Colonna "venditore" aggiunta dall'utente nel foglio energia (presente solo nel tab Sondrio = primo foglio del documento; Tirano/Sondalo senza colonna)
- server.py: parser import estesi (`_venditore_match`, `_venditori_name_map`, alias davis→devis, debby→deborah; suffisso "pagata"→venditore_pagato=True; nome non riconosciuto→fallback Enrico/Sondrio come da utente; blocco gestionale esteso a 23 colonne; vend_map passato a `_parse_any_csv`/`_parse_gestionale_csv`/`_parse_sheet_csv` e ai call site di `/api/import/google-sheet`)
- Migrazione una tantum `/app/backend/migrate_venditori_storico.py` eseguita: 58 clienti Sondrio aggiornati (match nome+cognome nel negozio), 22 con compenso già pagato. Risultato: Devis 35 vendite/13 da pagare, Deborah 20/20, Enrico 3/3. 28 clienti Sondrio senza venditore nel foglio restano non assegnati (corretto)
- Verifiche: 53/53 pytest, GET /api/venditori e /venditori/{id}/vendite OK, screenshot pagina Venditori OK

## Prossimi task
1. Utente scansiona QR WhatsApp → test invio privacy + recensione su cliente reale
2. Utente elimina il record di test "TEST GESTIONALE" dal sistema registrazioni del sito

## 2026-09-07 — Riparazioni: date, ritiro collegato, error boundary
- Aggiunti campi `data_ingresso` / `data_lavorazione` / `data_uscita` alle riparazioni (auto-compilati al cambio stato: in_lavorazione→lavorazione, consegnato→uscita; modificabili nel form). Visibili in tabella e dettaglio.
- Pulsante "Ritira telefono" nel dettaglio riparazione: crea bolla ritiro (POST /ritiri con `servizio_id`) precompilata con cliente e dispositivo; la riparazione mostra badge "Ritiro Mx" e pulsante download bolla. Eliminando il ritiro il collegamento viene rimosso.
- Aggiunto `ErrorBoundary` globale (App.js): ricarica automatica su ChunkLoadError (schermata bianca post-deploy) e pulsante "Ricarica la pagina" su errori JS.
- Nota: cambio stato riparazione verificato funzionante lato API e UI; la "schermata bianca" segnalata è riconducibile a cache JS vecchia in produzione.
- Bolla ritiro: se creata da una riparazione, il PDF riporta "Riparazione collegata N. RMx - dispositivo" e nota recupero dati (campi `riparazione_numero`/`riparazione_dispositivo` sul ritiro).
- Dashboard: pannello "Tempi di riparazione per negozio" (`stats.tempi_riparazione`): media giorni ingresso→uscita su riparazioni chiuse con data_uscita, aperte e aperte >7gg. Le riparazioni storiche importate non hanno data_uscita → la media si costruisce dalle nuove.
- Avvisi riparazioni ferme: campo `telefono_avvisi` sul negozio (form Gestione Negozi). Cron `riparazioni-ferme` (8:30 Europe/Rome, `.emergent/crons.yml`) → `POST /api/cron/riparazioni-ferme` → invia via WhatsApp (sessione del negozio) l'elenco riparazioni aperte da >7gg. Endpoint `GET /api/riparazioni-ferme` (pannello in Dashboard) e `POST /api/riparazioni-ferme/invia-ora` (admin). Nota: in preview nessuna sessione WA connessa → invio fallisce (atteso); in prod funziona per i negozi collegati.
- Ritiri Telefoni: colonna "Riparazione" con link `/riparazioni?apri=<servizio_id>` che apre direttamente la scheda.
- Avviso "pronto" al cliente: quando una riparazione passa a stato `pronto` (PATCH /servizi) viene inviato in background un WhatsApp al cliente (sessione del negozio) con `PRONTO_MSG`; salvati `pronto_msg_sent_at` / `pronto_msg_error`. Reinvio manuale: `POST /servizi/{id}/whatsapp/pronto`. Badge e pulsante nel dettaglio riparazione.
- Testi WhatsApp per negozio: campi store `msg_privacy/msg_pronto/msg_recensione/msg_promemoria` (vuoto = default `MSG_DEFAULTS`), placeholder {nome}{dispositivo}{numero}{negozio}{link}; editor in Gestione Negozi (`StoreMessaggiEditor.jsx`), `GET /api/messaggi-default`.
- Recensione riparazioni: NON più dopo privacy; accodata (2 min) quando stato → `consegnato` (`accoda_recensione_riparazione`), salta se cliente `no_recensioni` o negozio senza review_link. Blacklist: `POST /clients/{id}/blacklist-recensioni {no_recensioni}` (rimuove anche recensioni in coda); pulsante/badge nel dettaglio riparazione.
- Promemoria ritiro: nel cron 8:30 (`invia_promemoria_ritiro`) per riparazioni `pronto` con `pronto_msg_sent_at` > 7gg e senza `promemoria_msg_sent_at`.
- Registro WhatsApp: `wa_send` logga `tipo` (privacy/recensione/pronto/promemoria/avviso_negozio) e `client_id`; `GET /clients/{id}/whatsapp-log` (match per client_id o telefono) mostrato in ClientDetail (`WhatsAppLog.jsx`) con esito ed errore.
- Blacklist da anagrafica: pulsante/badge in ClientDetail; filtro "Solo blacklist recensioni" in Clienti (`GET /clients?no_recensioni=1`).
- Registro WA: `wa_log` ha `id`, `servizio_id`; `GET /servizi/{id}/whatsapp-log` (in ServizioDetail); `POST /whatsapp-log/{id}/resend` reinvia messaggi falliti (segna `resent_at`, aggiorna i flag *_msg_sent_at). Componente `WhatsAppLog` generico con prop `url`.
- Fix pagina bianca/"removeChild" in produzione: causa = Google Translate di Chrome che riscrive il DOM React. `index.html` ora ha `lang="it" translate="no"` + meta `google notranslate`; ErrorBoundary riconosce l'errore, ricarica una volta e mostra istruzioni per disattivare la traduzione.

## 2026-09-09 — Negozio/Venduto da, privacy automatica, Telefonia Mobile/Fisso
- ClientForm: "Negozio" mostra solo il nome negozio; "Venduto da (a chi va il compenso)" = "Negozio (compenso al negozio)" oppure un venditore (solo nome). operatore_id vuoto = compenso al negozio.
- Privacy automatica: `POST /clients` invia in background il WhatsApp privacy a ogni nuovo cliente con telefono (`privacy_automatica_nuovo_cliente` → `invia_privacy_cliente`). Recensione accodata dopo privacy solo se non blacklist e origine != riparazione (campo `origine` su ClientInput; ServizioForm lo passa).
- Telefonia: tab Mobile (sim) / Fisso (internet, fisso) / Vincoli in scadenza / Da proporre (`GET /telefonia/proposte`: clienti con mobile senza fisso e/o senza energia). Operatori: mobile WINDTRE VERY TIM KENA FASTWEB HO ILIAD LYCA DIGI ENEL; fisso EOLO WINDTRE FASTWEB ILIAD ENEL. Vincolo 0-999 mesi.
- Avviso scadenza vincolo: `scadenza_offerta()` (vincolo>0 → attivazione+mesi; vincolo 0 → anniversario annuale). `invia_avvisi_vincolo` nel cron 8:30 invia 30 gg prima (`msg_vincolo` / `msg_offerta_annuale`, placeholder {nome} {cognome}), una volta per scadenza (`vincolo_msg_sent_for`). `POST /telefonia/avvisi-vincolo/invia-ora` (admin). Testi personalizzabili in Gestione Negozi.
- Avviso rinnovo energia: `invia_avvisi_rinnovo_energia` (cron 8:30) invia `msg_rinnovo_energia` quando data_scadenza (attivazione+12m) è entro 60 gg, una volta per scadenza (`rinnovo_msg_sent_for`). `POST /energia/avvisi-rinnovo/invia-ora` (admin).
- INCIDENTE 09/09/2026: test in preview ha inviato 12 messaggi rinnovo reali a 10 clienti (sessione Sondrio condivisa). Mitigazioni: `WA_DRY_RUN=1` nel backend/.env di preview (wa_send non invia, logga dry-run); `RINNOVI_GIA_AVVISATI` in `/admin/migra-dati-storici` marca quei clienti in prod per evitare doppio invio → eseguire l'endpoint dopo il deploy.
- Avviso anti-truffa energia: `invia_avvisi_truffe` (cron 8:30) invia `msg_truffe` una volta (`truffe_msg_sent_at`) ai clienti con contratto energia attivato da 10–40 giorni. `POST /energia/avvisi-truffe/invia-ora` (admin). Testo per negozio in Gestione Negozi (formattazione WhatsApp *grassetto* _corsivo_).
- Calendario WhatsApp automatici: `GET /clients/{id}/messaggi-previsti` (truffe, rinnovo energia, vincolo/offerta annuale per ogni servizio telefonia) con stato previsto/inviato/saltato; componente `MessaggiPrevisti.jsx` in ClientDetail.
- 2FA TOTP (Google/Microsoft Authenticator): pyotp + qrcode, segreti cifrati Fernet (`TOTP_ENCRYPTION_KEY` in backend/.env — DEVE essere presente anche in produzione). Login: se `totp_enabled` → `{mfa_required, mfa_token(5 min)}` → `POST /auth/login/mfa {mfa_token, code}`. Endpoint: `/auth/2fa/enroll`, `/auth/2fa/enroll/confirm` (8 recovery code hash bcrypt, monouso), `/auth/2fa/disable {password, code}`, `/auth/2fa/status`, admin `POST /users/{id}/2fa/reset`. Anti-replay timecode, lockout 5 tentativi/15 min. Pagina `/sicurezza` per ogni utente; badge/reset in Utenti.
- 2FA OBBLIGATORIA per tutti: `get_current_user` → 403 (header X-MFA-Setup-Required) se `totp_enabled` false, eccetto `/auth/me`, `/auth/logout`, `/auth/2fa/*`; frontend `Protected` reindirizza a /sicurezza. In preview l'admin è enrollato (segreto in test_credentials.md); in prod tutti dovranno attivarla al primo login post-deploy.
- Registro Accessi GDPR: middleware `audit_middleware` logga in `audit_log` (view scheda cliente/servizio/ritiro, create/update/delete, export/import, login MFA, logout, modifiche 2FA) con utente, IP, label. `GET /audit-log` (admin, filtri q/user_id/action/entity/dal/al). Pagina `/registro-accessi` con export CSV.
- Prezzo riparazione batteria: `tipo_ricambio` ("altro"|"batteria") su servizio. Batteria = costo + 2€ trasporto + minuti reali×0,22775 (senza minimo 30) + 20€ margine, ×1,22. Altro ricambio = costo+2+max(min,30)×0,22775+60, ×1,22. Select "Tipo ricambio" nel form.
- Segreti dispositivo cifrati: `codice_sblocco`/`account_password` salvati solo come `*_enc` (Fernet, chiave TOTP_ENCRYPTION_KEY), mai restituiti nelle API (solo `has_*`). `GET /servizi/{id}/segreti` decifra (audit action `view_segreti`). Alla consegna/non riparabile → `$unset` + `segreti_cancellati_at`. Migrazione automatica allo startup (`migra_segreti_in_chiaro`). In edit, campo vuoto = mantieni.
- Prezzo finale: `prezzo_finale` su servizio; `costi` (componente+2, lavoro) e `margine_reale` = prezzo_finale/1.22 − costi in serialize. Form: input prezzo finale + margine live; dettaglio PrezzoCard con margine; tabella e PDF scheda usano prezzo finale se presente.
- Export GDPR cliente (solo admin): `GET /clients/{id}/gdpr-export` → PDF art. 15 (anagrafica, consensi, energia, servizi, ritiri, allegati, WA inviati, accessi del personale); pulsante in ClientDetail; audit action export.
- Margini per negozio (solo admin): `GET /dashboard/margini-negozi?mese=YYYY-MM` → incasso/costi/margine netto IVA per negozio (riparazioni con data_uscita o created_at nel mese, stati consegnato/pronto/in_lavorazione); pannello in Dashboard.
- Anonimizzazione GDPR (admin): `POST /clients/{id}/anonimizza` → cancella dati personali cliente (nome→"Anonimo GDPR-xxxx"), allegati (anche da storage), wa_log/coda, campi sensibili servizi/ritiri; mantiene servizi/importi/date. Idempotente (400 se già fatto). Pulsante "Anonimizza (GDPR)" in ClientDetail con conferma testuale.
- Margini negozi: parametro `mese`, confronto con mese precedente (`margine_precedente`, `delta`, `totale_precedente`); selettore mese in Dashboard (admin).
- Retention GDPR automatica: `pulizia_retention_gdpr` nel cron 8:30 anonimizza clienti con created_at < 5 anni (e >= 2000, per ignorare date anomale) senza contratto/servizi/ritiri/attività negli ultimi 5 anni e senza riparazioni aperte; log in cron_log job `retention-gdpr`. `GET /admin/retention-anteprima`. Nota: in preview un record con created_at anno "0206" (dato importato errato) è stato anonimizzato durante il test → aggiunto filtro >= 2000.
- Grafico margini 12 mesi (admin): `GET /dashboard/margini-12-mesi` → barre impilate per negozio (`MarginiChart.jsx`, recharts) in Dashboard.
- Portali operatori: collezione `portali` {sezione energia|mobile|fisso|riparazioni, operatore (UPPER), nome, url, note}; CRUD `/portali` (admin), pagina `/portali`. Dopo POST servizio/cliente il frontend mostra toast "Prossimo passo: inserisci su X" con azione "Apri portale". `PortaleBox` in ServizioDetail/ClientDetail (apri + flag `portale_inserito_at/_da` via `POST /servizi|clients/{id}/portale-inserito`). `GET /portali/da-inserire` → pannello Dashboard.
- Portali seedati (`PORTALI_SEED`, idempotente allo startup se collezione vuota): Kolme (WINDTRE mobile/fisso, VERY), Kena (solo avviso app), HO, DIGI, ILIAD, FASTWEB (+ flag "CARICATO SU JOY" con link, campo `portale_extra_at/_da`), EOLO, LYCA, energia "*" CambiaOra primo passo + ENEL, riparazioni "*" fornitori ricambi (SIFAR, MobileSentrix, New Best, El Hope, New Net, 5G) e telefoni (Phone Click, MIWO, CDR). Operatore "*" = mostrato per tutta la sezione.
## 2026-09-10 — Sezione Password (password manager)
- Collezione `passwords` {id, servizio, titolo, username, password_enc, url, contenuto_enc, store_ids, import_gid}. password/contenuto cifrati Fernet (TOTP_ENCRYPTION_KEY), mai restituiti nella lista (solo has_*). `GET /passwords/{id}/reveal` decifra (audit view_segreti, entity password).
- Permessi: admin CRUD completo e sceglie `store_ids` (vuoto = solo admin); altri ruoli vedono in sola lettura solo le voci con un loro store_id.
- Import: `POST /passwords/import-sheet {sheet_url, force}` legge tutte le pagine (nome pagina = servizio, contenuto testuale cifrato), idempotente (marker import_state passwords_sheet:<id>). ESEGUITO in preview: 52 voci dal foglio 1ibvEaSK... (tutte admin-only: l'admin assegna i negozi a mano). Da rieseguire in produzione dopo il deploy (pulsante "Importa da Google Sheet").
- Pagina `/password` (PasswordManager.jsx, nav per tutti i ruoli): card con mostra/nascondi + copia, ricerca, form con checkbox negozi. Testing agent iterazione 10: tutto PASS (backend 5/5 + UI admin/negozio).
- Divisione per negozio (2026-09-13): `POST /passwords/dividi-per-negozio` (admin, idempotente via `split_done`) spezza il contenuto importato per righe che citano un negozio (Morbegno/Sondrio/Gravedona/Tirano/Sondalo/Grosio/Ipro + Colico/Somaggia) → scheda "Servizio – Negozio" con store_ids; Colico/Somaggia → `user_ids=[Deborah]`; righe senza negozio → scheda "generale" admin-only. Nuovo campo `user_ids` (utenti singoli autorizzati) in scope e form. Eseguito in preview: 52 voci → 119 schede (151 totali). In produzione: Importa → poi "Dividi per negozio".
- Avviso JOY al negozio (2026-09-13): il WhatsApp mattutino 8:30 (`invia_avvisi_riparazioni_ferme`) include anche i contratti Fastweb non ancora caricati su JOY da >3gg (`flag_scaduti_items({},3)` raggruppati per store); inviato se ci sono riparazioni ferme O contratti JOY pendenti; report cron_log con campo `joy`.
- Filtro tipo servizio in Clienti (2026-09-13): select "Tutti i tipi / Luce / Gas / Rip / Mob / Fis" → `GET /clients?tipo_servizio=` filtra su `tipi_servizi` (sostituisce il vecchio filtro tipo_bolletta lato UI).
- Colonna "Tipo" in Clienti (2026-09-13): `tipi_servizi` calcolato in GET /clients (luce/gas se energia, rip, mob, fis dai servizi collegati); badge multipli in Clienti.jsx (`TIPI_SERVIZI`).
## 2026-09-13 — Flusso "Ritirato" (ritiro da riparazione → rigenerati → vendita)
- Scheda riparazione: box verde + pulsante **Ritirato** (`servizio-ritirato-button`, anche in fondo rinominato). Dialog `RitiroDaRiparazione`: prezzo ritiro default 0 (unico importo in bolla), `costo_ricambi` (precompilato da ricambi_usati/costo_componente, NON in bolla), upload documenti (PDF/JPG/PNG/WEBP) uniti in coda alla bolla, checkbox "carica come rigenerato".
- Backend: `RitiroInput.costo_ricambi/crea_rigenerato`; create_ritiro crea articolo `magazzino` categoria rigenerati (qta 1, prezzo_acquisto = ritiro+ricambi, imei, ritiro_id/numero, servizio_id) e salva `magazzino_id` sul ritiro. `POST /ritiri/{id}/documenti` (multipart `files`) → merge con pymupdf, nuova versione `ritiri/<numero>_vN.pdf`, campo `documenti[]`. `POST /magazzino/{id}/vendi {prezzo_vendita}` (solo rigenerati, qta≥1) → `vendite_rigenerati` con margine = prezzo/1.22 − costo, scala giacenza. `GET /rigenerati/venduti?mese=`. `margini_negozi` include `rigenerati`/`margine_rigenerati` (sommati nel margine e nel mese prec.).
- Frontend: Ritiri.jsx pulsante "Allega documenti" + badge doc./rigenerato; Magazzino.jsx tasto "Venduto" + dialog + pannello `RigeneratiVenduti.jsx`; Dashboard colonna "Rigenerati". Testing agent iterazione 11: tutto PASS (backend 5/5 + UI E2E).
## 2026-09-14 — Taratura prezzi v2 + parser Sifar (iter 17 PASS)
- `REGOLE_PREZZI_DEFAULT` v2 (14 regole, `REGOLE_VERSIONE=2` reseed automatico): display iPhone OLED (40€, +95%), display_compatibile iPhone (40€, +115%), Samsung service pack (45€, +0%), altri Android (35€, +10%), batteria (42€, 0%), connettore (30€, +10%), fotocamera/audio (35€, +10%), vetro_camera (18€, +10%), vetro_posteriore, altro, software, prezzi fissi vetro_temperato 10 / pellicola 20 / cover 15 (min=max). `SPESE_SPEDIZIONE_PEZZO=2.5` sommata al costo ricambio (anche in costi_riparazione e nel frontend). Verificato su 14 prezzi reali forniti dall'utente (tutti entro ±10€).
- `parse_sifar_text`: parser dedicato richieste d'ordine/fatture Sifar (codice, descrizione multi-riga, brand/modello da path `apple/iphone-11`, qty, prezzo cad., qualità compatibile/premium/originale, tipologia). Listino cerca anche modello/brand. Importati 5 ordini (nov 2024–dic 2025) → 39 righe in `listino`. PDF conservati in `/app/memory/fatture/`.
- Utente: ignorare le note d'ordine (scheda/negozio); nessuna gestione garanzia richiesta.

## 2026-09-14 — Regole prezzi riparazioni + listino fornitori + bolla PDF (iter 16 PASS)
- `regole_prezzi` (seed `REGOLE_PREZZI_DEFAULT`, cache `_REGOLE_CACHE`): tipologia (display/batteria/connettore/vetro_posteriore/fotocamera/altro/software) × marca (apple/samsung/altri/*), manodopera, ricarico%, min/max. `GET/PUT /regole-prezzi`. `calcola_prezzo_riparazione` usa la regola (round 5€, fascia), fallback vecchia formula. Marca da dispositivo (`marca_dispositivo`). Frontend replica in `ServizioForm.jsx` (`prezzoConsigliato/regolaPer`), select tipo ricambio esteso.
- Listino fornitori: `POST /listino/parse-fattura` (PDF → pymupdf → `parse_fattura_text`: codice, descrizione, prezzo unitario netto, tipologia/marca stimate), `POST /listino` (upsert per codice+fornitore), `GET /listino?q`, `DELETE`. Pagina admin `/prezzi` (`PrezziRiparazioni.jsx`: tab Regole con simulatore, tab Listino con upload/revisione). Nel form riparazione ricerca listino → riempie costo. Sifar.it non espone prezzi pubblici (serve login): listino alimentato dalle fatture PDF.
- Bolla ritiro PDF: sezioni Dati cliente (nome, cognome, CF, n. documento), Articolo (marca, modello o articolo), IMEI, prezzo ritiro, data ritiro, n. allegati, riparazione collegata, dichiarazione, luogo/data, firme; `RitiroInput.marca/modello` + campi nel dialog Ritirato (precompilati dal dispositivo). Documenti uniti in coda (già esistente).
- IN ATTESA UTENTE: esempi di prezzi finiti praticati per tarare le regole; fatture Sifar PDF da caricare.

## 2026-09-14 — Esito contatto / Da richiamare (iter 15 PASS)
- Collection `followup` {target_type client|servizio|store, target_id, motivo rinnovo|vincolo|riparazione_pronta|pagamento|altro, esito non_risponde|richiamare|contattato|non_interessato|chiuso, richiamare_il, note, aperto, store_id, label, telefono, user_name}. `POST /followup` (chiude i precedenti aperti stesso target+motivo), `GET /followup?target_type&target_id` (storico), `GET /followup/da-richiamare` (aperti, flag scaduto/oggi, scope negozio). `attach_followups` aggiunge `ultimo_contatto` a scadenze-settimana (rinnovi/vincoli/pronte) e alerts (rinnovi/pagamenti).
- UI: `ContattoDialog.jsx` (esiti, data +1/+2/+7g, note, storico), `ContattoButton`/`ContattoBadge` su ogni riga scadenze/alert in Dashboard, pannello `DaRichiamare.jsx` in Dashboard (rosso in ritardo, ambra oggi, tel: link).

## 2026-09-14 — Correzioni code review (iter 14 PASS)
- Segreto TOTP admin rimosso da test/tool → `TEST_ADMIN_TOTP_SECRET` in backend/.env, caricato da `tests/conftest.py`. Dashboard useEffect deps `[user.role]`; key stabile lista file RitiroDaRiparazione; `REMARK_PLUGINS` costante; rimossa var inutilizzata in `/alerts`. Verificati con eslint react-hooks (1 solo warning reale, corretto) e ruff (nessuna variabile indefinita). Non fatti (rischio regressione, backlog P2): refactor `server.py` in router, split ServizioDetail/ServizioForm/ClientDetail. Test legacy pre-2FA (backend_test.py, test_rbac_scoping.py, test_privilege_escalation.py) non gestiscono MFA: da aggiornare o rimuovere.

## 2026-09-14 — Sync fogli Google + Formazione
- `POST /admin/sync-fogli {dry_run, energia, riparazioni}` (admin): import incrementale ripetibile. Energia: tab per negozio con alias `ENERGY_TAB_ALIAS` (CAMBIAORA→Sondrio, KEVIN→Gravedona), match esistenti per (nome,cognome,tipo,pod/pdr) → POD → nome loose → token; dedupe righe duplicate del foglio; aggiorna solo campi non vuoti che differiscono (`SYNC_CLIENT_FIELDS`), pagato/privacy solo a True, operatore solo se esplicito. Riparazioni: match per `sheet_key` o (modello, data)+token nome; aggiorna stato/problema/note/pagato solo se non modificate in app. Eseguito in preview: energia 11 nuovi + 16 aggiornati, riparazioni 34 nuove. DA RIFARE IN PRODUZIONE dopo il deploy.
- Pulsante **Sincronizza fogli Google** (Clienti, admin; `SyncFogliDialog.jsx`): anteprima dry-run per negozio (nuovi/aggiornati/campi/esempi) → "Conferma e importa". Screenshot reali (dati offuscati con blur) in `frontend/public/formazione/*.jpg` generati da `backend/tools_screenshot_formazione.py` (BASE_URL env, playwright); campo `immagine` su voci formazione (slide + manuale, selezionabile nel form, incluso nei PDF).
- Sezione **Formazione** (`/formazione`, tutti i ruoli; `Formazione.jsx`): tab Presentazione (SlideViewer), Manuale (indice + markdown react-markdown+remark-gfm), Servizi & Operatori. CRUD admin (`/formazione`), PDF per sezione (`/formazione/pdf?sezione=`), ripristina default. Pubblico senza login: `/formazione/presentazione` + `/api/public/formazione/presentazione(.pdf)`. Seed `formazione_seed.py` (13 slide, 13 capitoli, 5 servizi + 9 operatori) allo startup se vuota. Testing agent iter 13: PASS.

## 2026-09-13 — Regressione completa (testing agent iterazione 12)
- Backend 58/58 pytest (`backend/tests/test_regression_iter12.py`): auth 2FA, dashboard, clienti (CRUD/filtri/GDPR/export), servizi (riparazioni, sim, internet, segreti), magazzino, ritiri, whatsapp+cron (dry run), portali, password, audit log. Frontend: tutte le 14 pagine caricano senza errori. Nessun bug trovato.
- Promemoria JOY: `GET /portali/flag-scaduti?giorni=3` → servizi telefonia con operatore che ha `flag_label` (Fastweb/JOY) senza `portale_extra_at` e creati da >3gg; pannello ambra in Dashboard con "Apri JOY".

## 2026-09-16 — Elimina cliente per tutti i ruoli
- `DELETE /clients/{id}` ora aperto a tutti i ruoli con `client_scope_filter` (negozio solo propri clienti, 404 fuori scope); tasto "Elimina" in ClientDetail visibile a tutti (era solo admin → Debora non lo vedeva). Verificato: Michael scope Tirano OK / Sondrio negato; UI tasto visibile.
- "Sessione non commerciale" segnalata dall'utente: NON riguarda il gestionale (confermato).

## 2026-09-17 — Canali WhatsApp energia: CambiaOra vs ENEL
- Campo cliente `gestione` ("cambiaora" default | "enel"), select "Gestione (canale WhatsApp)" in ClientForm, badge in ClientDetail.
- `wa_session_cliente(c)`: energia CambiaOra → SEMPRE sessione negozio Sondrio (3519460591) per qualsiasi negozio; ENEL → sessione `enel-deborah` (card "ENEL – Deborah" in WHP Collegamento, da collegare via QR) oppure sessione Gravedona se il cliente è del negozio Gravedona. Usata per privacy, recensione (coda), rinnovo energia, anti-truffa. Riparazioni/telefonia restano dal negozio.
- Testi ENEL: `ENEL_REVIEW_MSG` (Morbegno/Gravedona con link Google forniti dall'utente), `ENEL_TRUFFE_MSG`. Flusso automatico invariato: privacy alla creazione → recensione dopo 2 min → anti-truffa 10–40gg dal cron.
- Verificato in dry-run: Morbegno ENEL→enel-deborah, Gravedona ENEL→Gravedona, Tirano CambiaOra→Sondrio; testi recensione corretti. sessions-summary totale = negozi+2.
- DA FARE UTENTE: collegare "ENEL – Deborah" e "Gravedona" dalla pagina WHP Collegamento in produzione (dopo redeploy).

## 2026-09-17 — Tipo cliente 3 livelli + WHP Collegamento per tutti
- `tipo_cliente`: privato | ditta_individuale | societa (legacy "business" trattato come società). Validazione server (`valida_tipo_cliente`): business → P.IVA obbligatoria; ditta individuale → anche CF obbligatorio; privato → P.IVA svuotata. Filtro `GET /clients?tipo_cliente=privato|business|ditta_individuale|societa`. UI: select nel form (label Cognome/Ragione sociale dinamica, P.IVA 11 cifre), badge in lista e dettaglio, filtro "Privati e Business" in Clienti. Testato via API (400/200/filtri) + screenshot form.
- WHP Collegamento visibile a tutti i ruoli: `/whatsapp/status|qr|pair` con `get_current_user` + `wa_sessions_allowed` (admin/can_view_all → tutte; negozio → solo store_ids, 403 altrimenti). Card default/ENEL-Deborah e log invii solo per admin/can_view_all (log solo admin). Nav + route aperti a admin/operatore/negozio/tecnico.

## 2026-09-17 — Fix recensioni WhatsApp non inviate
- RCA: le recensioni sono in `whatsapp_queue` e venivano inviate SOLO dal cron piattaforma `POST /api/cron/whatsapp-due` (*/5 min). In preview il cron non chiamava l'endpoint (7 chiamate totali nei log, tutte manuali; item in coda dal 14/09 mai inviato). In produzione non verificabile ma stesso rischio (secret con virgolette in .env → 401).
- Fix: `whatsapp_queue_loop()` avviato allo startup (asyncio task, ogni 60s chiama `process_whatsapp_queue`, `cron_log` job `whatsapp-queue-loop` con `last_run`). Il cron piattaforma resta come ridondanza. Verificato: item in coda inviato dal loop entro 75s.
- DEPLOY CHECK (2026-09-17): deployment_agent PASS. BLOCKER TROVATO E RISOLTO dal main agent: `WA_DRY_RUN=1` in backend/.env sarebbe stato copiato in produzione dal deploy → NESSUN WhatsApp reale in prod (probabile causa delle recensioni mancanti dopo il 09/09). Ora il dry-run è un flag nel DB (`settings.key=wa_dry_run`, cache 30s), attivo SOLO nel DB preview; endpoint admin `GET/PUT /whatsapp/dry-run` + banner/toggle nella pagina WhatsApp. Rimosso WA_DRY_RUN dal .env.

## 2026-09-17 — Coda WhatsApp in Dashboard + testi ENEL modificabili
- "Recensioni non partono" (2ª segnalazione): PRODUZIONE ha ancora il codice vecchio (`/api/whatsapp/dry-run` → 404 su gestionale.rsriparazioni.com): il fix loop coda + rimozione WA_DRY_RUN NON è ancora deployato → serve REDEPLOY. In preview la coda è vuota e il loop gira ogni 60s.
- `GET /whatsapp/coda-stato` (admin/can_view_all): in_coda, prossimo_invio, inviati/falliti 24h, ultimo ok/errore, ultimo_giro_coda, dry_run → pannello `CodaWhatsApp.jsx` in Dashboard (badge "Invio automatico attivo/NON attivo" se loop <5 min, "MODALITÀ TEST").
- Testi ENEL modificabili: `settings.key=msg_enel` {recensione_deborah, recensione_gravedona, truffe}; `GET/PUT /messaggi-enel` (admin, con defaults); `MessaggiEnelEditor.jsx` in Gestione Negozi (admin) con "Ripristina standard". `review_msg_cliente`/truffe leggono dal DB.

## 2026-09-17 — Sessione più sicura (a+b confermato dall'utente)
- Segnalazione "entrato senza chiedermi nulla" = cookie sessione 24h ancora valido (login sempre password+TOTP, nessun bypass). Ora: cookie `gu_token` di SESSIONE (senza max_age → scade alla chiusura del browser), token con `exp` = 30 min di inattività (refresh scorrevole: nuovo cookie emesso dal middleware se il token ha >60s, stesso `login_at`), limite assoluto 8h da `login_at` (401 "Sessione scaduta"). Costanti `SESSION_INATTIVITA_MIN/SESSION_MAX_ORE/SESSION_REFRESH_DOPO_SEC`. Bearer resta per i test (nessun refresh). Verificato: cookie senza Max-Age, 401 inattività, 401 >8h, refresh cookie 200.
- Pagina Utenti mostra già badge "2FA attiva/off" per utente (verificabile in produzione dall'admin).

## 2026-09-17 — Fix perdita dati in modifica, indirizzo completo, fornitori custom, "Aggiungi al cliente" (iter 18 PASS)
- BUG ROOT CAUSE "non salva indirizzo/IBAN/note/date": la matita nella lista apriva ClientForm con la riga proiettata (senza quei campi) e il PATCH li azzerava. Fix: ClientForm in edit carica SEMPRE `GET /clients/{id}`.
- Indirizzo: nuovi campi `civico`, `cap`, `comune` (+ indirizzo, provincia) in ClientInput/form/dettaglio (`detail-indirizzo`).
- Fornitori energia custom: collezione `fornitori`, `POST /fornitori {nome}` (tutti i ruoli, idempotente case-insensitive), `GET /meta` suppliers = SUPPLIERS + custom. UI: `FornitoreSelect` con "+ Nuovo" su fornitore provenienza e nuovo fornitore.
- Cliente multi-servizio: `GET /clients/{id}/collegati` (altre utenze stesso CF/P.IVA/telefono, scope ruolo). ClientDetail: sezione "Altre utenze della stessa persona" + blocco "Aggiungi al cliente" (Utenza Gas/Luce → ClientForm `prefill` anagrafica; Riparazione/SIM/Internet → ServizioForm `presetClient`; Ritiro → `/ritiri?cliente=<id>` apre form precompilato).
- 2026-09-18 Sessione: inattività portata a 120 min (`SESSION_INATTIVITA_MIN=120`), max 8h invariato. Causa "butta fuori mentre inserisco": il rinnovo scorrevole avveniva solo alle chiamate API. Aggiunto heartbeat in AuthContext: con attività utente (mouse/tastiera/touch/scroll) chiama GET /auth/me ogni 5 min → cookie rinnovato; chi lavora non esce mai (fino alle 8h).
- 2026-09-22 Bozza automatica ClientForm: ogni modifica salvata in localStorage (`client_form_draft:nuovo` o `:<id>`); riaprendo il form compare banner "Bozza non salvata trovata" con Ripristina/Scarta (`client-draft-banner/-restore/-discard`); la bozza si cancella al salvataggio o quando il form torna uguale alla base.

## 2026-09-22 — Filiera riparazioni: pronto/pronto_ritiro, Bruno tecnico, barcode, Sondalo review
- Sondalo `review_link` = https://g.page/r/CejKGszQrX1BECE/review (impostato in preview via PATCH; in prod farlo da Gestione Negozi o rifare PATCH).
- Nuovo stato riparazione `pronto_ritiro` ("Pronto da ritirare (in negozio)"): invia al CLIENTE msg_pronto dal WhatsApp del negozio della riparazione (`pronto_msg_sent_at`), promemoria 7gg ora solo su pronto_ritiro. Stato `pronto` ("Pronto (in laboratorio)") ora avvisa SOLO il negozio su `telefono_avvisi` (`invia_avviso_pronto_negozio`, flag `pronto_negozio_sent_at/_error`), non il cliente. Scadenze-settimana/margini/tempi includono entrambi.
- Utente Bruno seed: bruno@cambiaora.local / Bruno2026!, ruolo tecnico, sezione riparazioni, store Morbegno (tecnico vede tutte le riparazioni + magazzino). Messaggi riparazioni Morbegno partono dal WhatsApp collegato alla card Morbegno (= numero di Bruno da collegare).
- Magazzino: campo `barcode` (form + badge in lista), ricerca `q` su nome o barcode.
- 2026-09-22 Recensione a 5 secondi: `REVIEW_DELAY_SEC=5` (privacy cliente, privacy servizio, consegna riparazione); `programma_svuota_coda()` (asyncio task, 6s) svuota la coda subito senza attendere il giro da 60s. Verificato: privacy 10:26:09 → recensione 10:26:15. Numero tecnico/laboratorio Bruno 3522891840 salvato come `telefono_avvisi` del negozio Morbegno (referente "Bruno (tecnico/laboratorio)") — riceve gli avvisi "pronto in laboratorio", riparazioni ferme, JOY. In produzione: rifare da Gestione Negozi → Morbegno.
- 2026-09-22 Vista CambiaOra/ENEL per Deborah: switch a 3 tasti "Tutti | CambiaOra | ENEL" con conteggi in testa a Clienti (`gestione-switch`, `gestione-tab-*`), scelta ricordata in localStorage (`clienti_gestione`); `GET /clients?gestione=cambiaora|enel`, `GET /clients/conteggio-gestione`; badge ENEL sulle righe in vista "Tutti".

## 2026-09-23 — Logica ENEL (ufficio utenze dirette) vs CambiaOra (progetto energia)
- CHIARIMENTO UTENTE: "ENEL" = ufficio che gestisce utenze dirette del fornitore Enel; NON confondere con cliente CambiaOra proveniente da Enel (quello è solo `fornitore_provenienza`). Cliente ENEL è "solo ENEL".
- `enel_operazione` (swa, voltura, voltura_swa, subentro, allaccio, prima_attivazione, altro) obbligatoria nel form quando gestione=ENEL; badge lista/scheda "ENEL · SWA".
- BLOCCO: PATCH /clients non può portare un ENEL a cambiaora (400). Sblocco solo via `POST /clients/{id}/sposta-gestione {gestione, motivo, enel_operazione}` (admin/operatore/can_view_all, motivo obbligatorio, storico `spostamenti_gestione[]` + riga lavorazioni_log). Tasto scheda "Sblocca → CambiaOra" / "Sposta a ENEL" (`detail-sposta-gestione-button`) con prompt motivo. Select gestione disabilitata in modifica di un ENEL.
- Badge grigio "da Enel (fornitore precedente)" su clienti CambiaOra con fornitore_provenienza Enel per distinguerli.
- 2026-09-23 Sessione "laboratorio" (Bruno 3522891840) separata dal negozio Morbegno: `wa_session_servizio(svc)` → riparazioni di Morbegno usano `laboratorio` (pronto cliente, avviso negozio, promemoria, recensione consegna, privacy servizio); telefonia/energia di Morbegno e clienti generici usano la card Morbegno (numero del negozio). Card "Laboratorio – Bruno (tecnico)" in WHP Collegamento visibile ad admin/can_view_all e al ruolo tecnico (che può collegarla). sessions-summary totale = negozi+3.
- 2026-09-23 QR laboratorio bloccato: sessione "laboratorio" su Railway in stato connected=false/has_qr=false (probabile richiesta codice abbinamento fallita → socket senza QR); le altre nuove sessioni generano QR regolarmente. Fix: `POST /reset {session}` nel microservizio (`whatsapp-service/service.js`: logout, cancella auth dir, re-init), `POST /api/whatsapp/reset` (501 se Railway non aggiornato), tasto "Reimposta collegamento" su ogni card WHP + hint dopo 20s. RICHIEDE REDEPLOY del servizio Railway dalla cartella whatsapp-service (l'utente).

## 2026-09-24 — Sezione VENDITE + regime IVA magazzino + password modificabili (A ok / B a / C a)
- `backend/vendite.py` (router incluso in api_router): collezione `vendite` {store_id, client_id|cliente_nome, categoria (telefono_nuovo|telefono_rigenerato|telefono_usato|pc|router|accessori|stampanti|altro), regime_iva (iva22|art36|art17, forzato iva22 se non usato/rigenerato), articolo, marca, modello, imei, magazzino_item_id (scala giacenza; rigenerati → stato venduto/margine), quantita, prezzo, costo, pagamento, numero_fattura, data_vendita, note}. Endpoint: GET/POST /vendite, GET /vendite/{id}, PATCH, DELETE (ripristina giacenza), GET /vendite/meta, GET /vendite/stats (per categoria/IVA, margine), POST /vendite/import-sheet {sheet_url, gids{gid:negozio}} idempotente (`import_key`): righe VENDUTO=Si → vendita telefono_usato art36 (costo=valore ritiro, prezzo=valore venduto, fattura); IN VENDITA → magazzino rigenerati condizione usato art36. Scope come magazzino (admin/tecnico/can_view_all tutto, negozio i suoi).
- Registro 2026 importato in preview (Morbegno gid 1195285320, Sondrio 1042530783, Gravedona 1560914735): 12 vendite + 12 articoli. In produzione: tasto "Importa registro 2026" (admin/Deborah) nella pagina Vendite.
- Magazzino: `condizione` (nuovo|rigenerato|usato) e `regime_iva` (form, badge, filtro, `GET /magazzino?regime_iva=&condizione=`); ritiro da riparazione crea rigenerato usato art36.
- UI: pagina /vendite (KPI, filtri, tabella, dettaglio con "Aggiungi al cliente": Riparazione/SIM/Internet via ServizioForm, Ritiro → /ritiri?cliente=, Scheda cliente → /clienti?apri=<id>), `VenditaForm` (cliente esistente / nuovo al volo / nome libero; articolo da magazzino con autocompilazione). Nav "Vendite" per tutti i ruoli. ClientDetail: tasto "Vendita" → /vendite?cliente=<id>. Clienti.jsx supporta `?apri=<id>`.
- Password: PATCH /passwords/{id} aperto a chi vede la voce (store_ids modificabili solo dall'admin); DELETE solo admin; matita visibile a tutti.
- Google Drive per bolle ritiro: utente ha scelto "a" (procedere) → DA FARE: integration_expert Google Drive + chiedere credenziali OAuth all'utente.
- Railway /reset: l'utente deve fare "Save to GitHub" → Railway ridistribuisce whatsapp-service.
- 2026-09-24 Sezioni clienti: tab "Tutti | CambiaOra | ENEL | Riparazioni | Telefonia | Vendite | Ritiri | ★ Premium" con conteggi (`GET /clients/conteggio-sezioni`, `GET /clients?sezione=`; `sezione_filter()`): cambiaora = energia non-ENEL (data_contratto/pod/pdr/fornitore), riparazioni/telefonia da servizi, vendite da vendite.client_id, ritiri da ritiri.client_id, premium = energia+telefonia+riparazioni (step 3). Iter 19 testing agent PASS (Vendite/IVA/password).

## 2026-09-24 — Report mensile ritiri per commercialista + numerazione annuale + stato ritiro
- `backend/report_ritiri.py` (router): numerazione ritiri annuale `M01/2026` (counter `ritiro:{store}:{anno}`; nel 2026 continua dal contatore esistente, dal 2027 riparte da 01) in `next_numero`. Campo ritiro `stato` (ritirato|in_vendita|venduto|pezzi_ricambio|uso_interno) + `numero_fattura` + `stato_log`; `PATCH /ritiri/{id}/stato` (venduto richiede fattura); aggiornato automaticamente da Vendite (magazzino item con ritiro_id → venduto + n. fattura) e da vendi_rigenerato.
- Report: `GET /ritiri/report-mensile?store_id&anno&mese&formato=pdf|zip` (PDF fpdf2 landscape + ZIP con report e bolle/documenti), `POST /ritiri/report-mensile/invia {store_id, anno, mese, email_extra}`, `GET /ritiri/report-mensile/log`, `POST /cron/report-ritiri-mensile` (cron `0 6 1 * *` in crons.yml, mese precedente, idempotente per negozio/mese via `report_ritiri_log`). Email (servizio email Emergent già configurato) con tabella inline + link pubblici `GET /api/public/report/{token}` validi 30 giorni (`report_download`). Destinatari: `stores.email_commercialista` (più email separate da virgola) — impostati: Morbegno+Gravedona info@paghesas.it, Sondrio marisa@ncservizi.it, Tirano spazioeneltirano@gmail.com, Sondalo rsriparazionisondalo@gmail.com (in produzione da rifare in Gestione Negozi). UI: select Stato nella lista Ritiri, tasto "Report commercialista" (admin/ufficio) con Scarica PDF / ZIP / Invia ora; campo Email commercialista in Gestione Negozi.
- Verificato: SA02/2026, stato venduto 400 senza fattura, PDF/ZIP 200, email inviata a ALERT_EMAIL di test, link pubblico 200.
- 2026-09-24 Import ritiri dai fogli 2026: `POST /ritiri/import-sheet {sheet_url, gids{gid:negozio}}` (admin/ufficio, idempotente `import_key`): numero foglio M1→M01/2026, stato da colonna VENDUTO (Si→venduto+fattura, IN VENDITA, PEZZI RICAMBIO, PER USO INTERNO, vuoto→ritirato), bolla PDF generata, collega magazzino/vendite importati (stesso import_key), aggiorna counter annuale (prossimo numero = max+1). Numeri ripetuti per più dispositivi → suffisso -2, -3. Eseguito in preview: 31 ritiri (M 9, SO 20, G 2). In produzione rifare via API/UI dopo deploy (documenti li carica l'utente).

## 2026-09-24 — Test invio report ritiri (API)
- POST /ritiri/report-mensile/invia Morbegno 06/2026 → inviato=true a info@paghesas.it (email_commercialista preview!) + rsriparazioni@gmail.com; 3 ritiri (M06/M07/M08), link PDF+ZIP pubblici verificati (200, ZIP con 3 bolle). NOTA: in preview Morbegno ha la mail reale della commercialista → test futuri partono anche a lei.

## 2026-09-24 — Google Drive + anteprima report + copia dati cliente (iter 20 PASS)
- `backend/google_drive.py`: OAuth web (GOOGLE_CLIENT_ID/SECRET in .env, redirect dinamico https://<host>/api/google-drive/callback), refresh token cifrato Fernet in `settings.key=google_drive` (collegamento unico aziendale, solo admin). Upload automatico bolla (+documenti uniti) in `Gestionale RS/Ritiri/<Negozio>/<Anno>` alla creazione ritiro e all allegato documenti (campi `drive_file_id/drive_link`); report mensile PDF+ZIP in `Gestionale RS/Report commercialista/<Negozio>`. Endpoint: status/connect/callback/disconnect/sync-ritiri. UI `GoogleDriveCard.jsx` in Ritiri (admin: Collega/Scollega/Carica mancanti; badge Drive per riga). DA FARE UTENTE: cliccare "Collega Google Drive" con l account aziendale (preview e poi produzione). Redirect URI registrati: preview + gestionale.rsriparazioni.com.
- `GET /ritiri/report-mensile/anteprima?anno&mese` → per negozio ritiri/valore/senza_documenti/inviato_at/righe; card cliccabili + tabella nel dialog Report commercialista.
- `CopiaDatiButton.jsx` (nome, cognome, CF, P.IVA, tel, email, indirizzo, POD/PDR/IBAN) accanto ad Apri portale in PortaleBox (cliente + servizio via client_contacts esteso).
- Email commercialista SVUOTATE in preview (7 negozi) per evitare invii reali durante i test; in produzione restano. Report test giugno Morbegno rinviato solo a rsriparazioni@gmail.com. Documenti caricati dall utente NON in preview (0 ritiri con documenti) → probabilmente in produzione.

## 2026-09-25 — Magazzino ricambi strutturato (iter 21 PASS backend 10/10 + frontend)
- `backend/magazzino_ricambi.py`: tipologie fisse (11), `POST /servizi/{id}/ricambi/ordina` (crea articolo se assente, giacenza negativa, in_ordine, servizio→attesa_ricambio_carico), `POST /magazzino/{id}/arrivo` (+qty, se ≥0 toglie in_ordine, riparazioni→in_lavorazione), `GET /magazzino/da-ordinare`, `GET /magazzino/tipologie`. server.py: campi marca/modello/tipologia, nome auto-composto, ricerca multi-parola su nome/marca/modello/barcode, filtri tipologia/marca/in_ordine, movimento +1 su in_ordine = arrivo; `usa_ricambio` ora permette altro negozio (uso.da_store_id) e invia avviso (collezione `notifiche` + WA a telefono_avvisi del negozio sorgente).
- Frontend: Magazzino.jsx (form tipologia/marca/modello, filtri, badge In ordine, Carica arrivo, card DaOrdinare.jsx), ServizioDetail (Usa da <negozio>, OrdinaRicambio.jsx "Usa e metti in ordine", badge In ordine/da altro negozio).
- WhatsApp Morbegno: Railway aggiornato (Root Directory=whatsapp-service, Dockerfile senza yarn.lock obbligatorio), /reset OK, pairing code generato (7DAF1K2F) — l utente non ha ancora confermato il collegamento (status sessione Morbegno assente).

## 2026-09-25 — Campanella avvisi (self-test screenshot OK)
- `GET /notifiche` (scope: admin/tecnico/can_view_all tutti, negozio solo propri store), `POST /notifiche/{id}/letta`, `POST /notifiche/leggi-tutte`. Notifiche ricambio arricchite (titolo, servizio_id, item_id, da_store_id, tipo=ricambio_richiesto).
- `NotificheBell.jsx` in Layout (desktop fisso in alto a destra + header mobile), polling 60s, badge non lette, segna letto singolo/tutti, click apre /riparazioni?apri=<servizio_id>.

## 2026-09-25 — WhatsApp pairing: patch companion_reg_refresh
- Da fine luglio 2026 WhatsApp invia `companion_reg_refresh` dopo la scansione QR: Baileys rc14 non lo gestisce → "Impossibile collegare il dispositivo" (issue #2737, PR #2765 non ancora rilasciata). Patch applicata in `whatsapp-service/service.js`: su `sock.ws` listener `CB:notification,type:companion_reg_refresh` → ruota `creds.advSecretKey`, saveCreds, aggiorna 4° campo del QR. Richiede Save to GitHub → redeploy Railway. Morbegno 3286363327 collegato (sessione prod id c2bf06a7 ≠ id preview). Gravedona 3288995568: codici G46VG8KQ/ANPNPFZB falliti col messaggio "impossibile collegare".

## 2026-09-25 — Fix 2FA login (Tirano/Kevin in produzione)
- Causa probabile: anti-replay troppo rigido (`current <= totp_last_timecode`) → con account condiviso nel negozio o telefono con orologio sfasato il 2° accesso nella stessa finestra dava "Codice non valido"; 5 errori → blocco 15 min per utente. Fix in `verify_totp_or_recovery`: accetta finestra ±1, rifiuta solo lo STESSO codice già usato (`totp_used_timecodes`). Admin reset 2FA ora azzera anche il lockout mfa. Testato: corrente 200, replay 401, prev/next 200. Richiede redeploy produzione.

## 2026-09-25 — KPI Team (backend kpi.py + Registro rapido + Proposte)
- `kpi.py`: 33 voci (aree generale/energia/telefonia/internet/chiamate/riparazioni, fonte auto/manuale/mista). `attivita` (registro rapido: POST/GET/DELETE), `GET /kpi?anno&mese&user_id` griglia giorno×voce, `/kpi/riepilogo`, `/kpi/utenti`, `/kpi/export` xlsx (un foglio per operatore, formato come i fogli Google). Auto: clients created_by (utenze, ENEL op.), lavorazioni_log cambio_effettuato (switch), servizi sim/fisso/internet created_by, riparazioni (tecnico=tutte, negozio=proprio store), vendite created_by, followup esiti, clienti serviti = distinct client per giorno (audit_log+attivita+vendite+followup).
- Frontend: `RegistroRapido.jsx` in cima alla Dashboard (tab area, tap +1, cliente opzionale, MNP con operatore, lista oggi con annulla), pagina `/kpi` (card riepilogo, griglia, export), `ProposteButton.jsx` (Eolo/telefono proposto, passato a Deborah/Silvio) nel PortaleBox cliente. Nav "KPI Team".
- Utente Silvio creato (silvio@cambiaora.local / Silvio2026!, negozio Morbegno).

## 2026-09-25 — Promemoria KPI 18:30 + confronto mese precedente
- `kpi.py`: `promemoria_registro()` (utenti negozio/operatore/tecnico senza attività oggi → WA al `users.telefono` o fallback `stores.telefono_avvisi`; log in cron_log job promemoria-registro), `POST /kpi/promemoria/invia-ora` (admin), cron `POST /cron/promemoria-registro` (WEBHOOK_CRON_SECRET) in `.emergent/crons.yml` "30 18 * * 1-6" Europe/Rome. `/kpi/riepilogo` ora include prev_totale_mese/prev_clienti_serviti/prev_label e top[].prev.
- Utenti: nuovo campo `telefono` (UserCreate/UserUpdate/serialize_user), input inline in Utenti.jsx (onBlur PATCH). Kpi.jsx: badge delta verde/rosso/grigio (kpi-delta-*), frecce sulle top voci, bottone "Promemoria ora" (admin). Silvio telefono=3286363327 impostato in preview. Deborah/Michael/Lorenzo/Kevin/Seba senza numero → admin deve inserirli in Utenti.

## 2026-09-25 — Formazione aggiornata + moduli + know-how
- `formazione_seed.py`: 18 slide (+5: Vendite, Ritiri/commercialista, Magazzino ricambi, KPI Team, Avvisi/scorciatoie), 17 capitoli manuale (aggiornati Magazzino, WhatsApp pairing, Admin; nuovi Vendite/IVA, Ritiri+report+Drive, KPI/Registro rapido, Campanella/Copia dati), nuova sezione **knowhow** (10 capitoli: analisi bolletta, ENEL vs CambiaOra, script/obiezioni, MNP, Eolo, preventivi/garanzia, usato, accoglienza/privacy, reclami, chiusura giornata), servizi +Vendite.
- Backend: `formazione_moduli` (GET/POST/PATCH/DELETE /formazione/moduli) → sezioni custom (id mod_xxx) valide per voci e PDF; `POST /formazione/aggiorna-default` (inserisce voci nuove, aggiorna quelle mai modificate da admin — eseguito in preview: 20 nuove, 40 aggiornate). PDF titolo dinamico per moduli.
- Frontend Formazione.jsx: tab Know-how, tab dinamici per moduli, bottoni "Aggiorna contenuti" e "Nuovo modulo" (admin), modifica/elimina modulo, categorie vendite/kpi/vendita.

## 2026-09-25 — KPI strutturati (SIM per operatore, fisso per operatore, tipi riparazione)
- Servizio: nuovi campi `tipo_attivazione` (sim: nuovo|mnp|cambio_offerta, select obbligatoria in ServizioForm) e `esito_riparazione` (normale|garanzia|ricambio_usato|scheda_madre|non_riparabile|preventivo_rifiutato; select in ServizioDetail "Tipo riparazione (KPI)", auto=non_riparabile quando stato → non_riparabile). NOTA: PATCH /servizi richiede client_id+tipo nel body.
- kpi.py: voci dinamiche `sim_nuova:<OP>`, `sim_mnp:<OP>`, `fisso:<OP>` (flag dettaglio, non sommate nel totale), voci riparazioni rip_normale/garanzia/ricambio_usato/scheda_madre/non_riparabile/preventivo_rifiutato + rip_senza_tipo (chiuse senza tipo → da compilare). Rimosse voci manuali sim/fisso/garanzia/eolo_venduto/internet_altro dal Registro rapido; ProposteButton ha anche chiamata Eolo / ENEL eco.

## 2026-09-25 — Presentazione riscritta (18 slide complete)
- SLIDES riordinate/aggiornate: Benvenuti, Accesso (campanella), Dashboard e Registro rapido, Clienti (copia dati/proposta), Energia ENEL+CambiaOra, Riparazioni (tipo KPI, ricambi in ordine), Magazzino ricambi, Ritirato→Rigenerati, Ritiri e commercialista, Vendite, Telefonia (tipo attivazione per operatore), WhatsApp (codice 8 caratteri), **KPI Team**, **Registro rapido e Proposte**, Password, GDPR, Formazione e know-how, Primo giorno. aggiorna-default ora aggiorna anche ordine e rimuove slide seed obsolete non modificate (eseguito: 4 nuove, 56 aggiornate, 4 rimosse). PDF pubblico OK.

## 2026-09-25 — Data inizio KPI
- `settings.key=kpi_start` (default 2026-10-01): tutti i conteggi (auto, manuali, clienti serviti) prima di quella data = 0; mesi precedenti mostrano banner kpi-prima-inizio. `GET/PUT /kpi/inizio` (admin). Settembre ora a 0 per tutti (Bruno 93→0 come richiesto).

## 2026-09-25 — Obiettivi mensili KPI
- `kpi_obiettivi` {user_id, voce (anche "fisso:WIND3"/"sim_mnp:ILIAD"), target, anno/mese (null = ogni mese)}. Endpoint GET /kpi/obiettivi?anno&mese&user_id (attuale+pct), POST (admin, upsert), DELETE. /kpi/riepilogo include obiettivi[] per card.
- Frontend: `ObiettiviDialog.jsx` (bottone "Obiettivi" admin in KPI: scegli dipendente, voce per area, operatore telefonico opzionale, target, ogni mese/solo questo mese), `BarraObiettivo` (verde ≥100%, giallo ≥60%, rosso) nelle card riepilogo e box dettaglio operatore. Esempio in preview: Silvio → Fisso WIND3 5, Eolo proposto 10.

## 2026-09-25 — KPI tecnico (Bruno) solo riparazioni + bonus
- Ruolo `tecnico` → calcola_kpi restituisce solo area riparazioni (`solo_riparazioni`), totale_mese = `rip_fatte` (nuova voce auto: riparazioni chiuse escluse non_riparabile/preventivo_rifiutato). Export/card/griglia coerenti. Registro rapido nascosto ai tecnici.
- Obiettivi: campo `bonus` (€) → `bonus_maturato` quando attuale ≥ target; badge "Bonus maturato X €" nelle barre. Dialog filtra le voci per ruolo (tecnico = solo riparazioni). Esempio preview: Bruno → rip_fatte 80/mese, bonus 150 €.

## 2026-09-25 — Avvisi obiettivi (complimenti + metà mese)
- `kpi.controlla_obiettivi()`: per ogni obiettivo del mese → WA "complimenti" al raggiungimento (una volta, con bonus) e dal 15 promemoria se pct<40 (una volta); tracking in `kpi_obiettivi_notifiche` {user_id,voce,anno,mese,raggiunto_at,promemoria_at}; copia in campanella (`notifiche` tipo obiettivo_*). Cron `POST /cron/obiettivi` 19:00 Europe/Rome in crons.yml; admin `POST /kpi/obiettivi/controlla-ora?meta_mese=true` + bottone "Avvisi obiettivi ora". Testato dry-run: 3 promemoria + 1 raggiunto, seconda esecuzione 0 (idempotente).

## 2026-09-27 — Password admin + reset password via email
- Password admin rsriparazioni@gmail.com → **EnricoRS@26** (PATCH users + ADMIN_PASSWORD in .env). Seed admin ora NON sovrascrive più la password ad ogni avvio (solo se manca hash). ⚠ In produzione aggiornare la variabile ADMIN_PASSWORD (o la password resta quella impostata via UI, non viene più riallineata).
- `POST /auth/forgot-password` (rate limit 5/15min per IP, risposta neutra, token urlsafe 32 → sha256 in `password_reset_tokens` TTL 1h, email Resend con link {FRONTEND_URL}/reset-password?token=), `POST /auth/reset-password` (min 8 char, single-use, azzera lockout, audit). Frontend `ResetPassword.jsx` (/reset-password) + link "Password dimenticata?" in Login.

## 2026-09-27 – Backup dati + pacchetto server locale (offline)
- `backend/backup.py`: GET /api/admin/backup (info), GET /api/admin/backup/export (ZIP JSON di tutte le collezioni), POST /api/admin/backup/run, GET /api/admin/backup/download/{file}. Loop automatico ogni 24h in startup (conserva ultimi 7 in `backend/backups/`, env BACKUP_DIR).
- `backend/import_backup.py`: ripristino ZIP nel DB (MONGO_URL/DB_NAME), richiede `--conferma`.
- Frontend: `components/BackupCard.jsx` in pagina Sicurezza (solo admin).
- `deploy-locale/`: docker-compose (mongo+backend+nginx frontend su :8080), Dockerfile, nginx.conf, .env.example, README in italiano. Nuovo env `COOKIE_SECURE=false` per uso su http LAN.
- Limiti offline: WhatsApp/Drive/email non funzionano; allegati object-storage non inclusi nel backup; nessuna sincronizzazione automatica cloud<->locale.
- Backlog P2: notifiche email compensi venditori; calcolo € compensi; sync bidirezionale fogli Google bolle ritiro; refactor server.py monolitico.

## 2026-09-27 – Modulo Compensi (admin) + Per Ipro + avviso backup scaduto
- `backend/compensi.py`: regole (`compensi_regole`: destinatario store/user, voce fisso_mensile|cambiaora|sim|internet|fisso|enel, per_unita/forfait, operatore_tel (lista con virgola), tipo_attivazione, provenienza_in/not_in, enel_voci, soglia + conteggio_globale, solo_incassato, mesi_pagamento, e_gara, valido_da/a). Calcolo GET /api/compensi/calcolo?anno&mese&per_pagamento. Trattenute per store (stores.trattenuta_pct/trattenuta_iva; seed Tirano/Sondalo 15 no IVA, Grosio 15+IVA). Gare: `compensi_gare_pagate` (POST /compensi/gare/pagata). Plafond: `plafond_movimenti` + ricariche SIM scalate (store senza carichi -> globale). Seed 13 regole con importi a 0 da compilare (WindTre/Very extra MNP +35 Iliad/CoopVoce/Poste, +15 altri, soglia 15 globale).
- Per Ipro: flag `per_ipro` su clients/servizi (POST /clients|servizi/{id}/per-ipro), permesso users.can_assign_ipro (Deborah seed true, admin sempre), UI PerIproButton in dettaglio cliente/servizio, switch in Utenti.
- Servizi SIM: nuovi campi provenienza_operatore, ricarica_iniziale, costo_sim (ServizioForm).
- Backup: notifica campanella `backup_scaduto` (solo_admin) se ultimo backup >48h; scope notifiche non-admin esclude solo_admin.
- Frontend: pagina /compensi (tabs Calcolo, Regole e gare, Trattenute, Plafond), nav admin.
- Test: iteration_23 (12/12 pytest backend + frontend OK dopo fix doppio conteggio ricariche).
- IN ATTESA UTENTE: Sync scrittura Fogli Google bolle ritiro (serve link foglio + colonne; richiede scope Sheets su OAuth Drive).
- Regole compensi Kena/Iliad/Ho/Fastweb ancora da definire dall'utente (seed a 0 €).

## 2026-09-27 – Import CSV ricariche (tab "Ricariche (CSV)" in Compensi)
- `backend/ricariche.py`: POST /api/ricariche/import (CSV ; del portale, idempotente su colonna #), GET /api/ricariche/riepilogo?anno&mese (totali per negozio/utente/operatore, fallite, mapping), PUT /api/ricariche/mapping. Collezioni `ricariche`, `ricariche_mapping` (utente portale -> store, auto-guess dal nome), `ricariche_import_log`.
- Plafond e "ricariche da richiedere" nei compensi usano i dati CSV importati quando presenti (fallback ai campi SIM). "System" = ricariche contestuali alle attivazioni, non assegnate di default.
- Test: import file reale 383 righe (lug-set 2026), settembre 97 ricariche = 1.351 €; re-import 0 duplicati; UI verificata via screenshot.

## 2026-09-27 – Regolamento Gara WindTre/Very (tab "Gara WindTre" in Compensi)
- `backend/gara_windtre.py`: tariffe (settings `_id=gara_windtre_tariffe`, default TARIFFE_DEFAULT: soglie fisso 1/3/8/17 consumer+PIVA per categoria, FTTC consumer=FTTH-22, convergente +30, WT mobile 5/18/38 canone<=/>9.99, tied, PIVA +15, Very 5/10/15/35, extra MNP rete>=15: +35 top (Iliad/CoopVoce/Poste/Tiscali) / +20 altri, NO MNP=0). GET/PUT /api/gara-windtre/tariffe, GET /api/gara-windtre/calcolo?anno&mese, POST /api/gara-windtre/premio (premio totale mese -> quota negozio/inseritore proporzionale).
- Servizi: nuovi campi categoria_prodotto, convergente, tied, esito_attivazione (form mostra i campi quando operatore WINDTRE/VERY). P.IVA da clients.tipo_cliente != privato.
- Compensi: riga "gara_windtre" per negozio (venditore_id) e inseritore (operatore_id/created_by); regole seed WindTre/Very generiche disattivate.
- Test iteration_24: 6/6 backend + frontend OK.

## 2026-09-27 – Trasferimenti tra negozi (scarico magazzino cross-store + report fattura)
- Verifica esistente: riparazioni scalano da magazzino (anche altro negozio, con avviso); vendite scalano se collegate a articolo magazzino; servizi tipo "accessori/vendita" (campo prodotto libero) NON scalano: usare modulo Vendite.
- `backend/trasferimenti.py`: collezione `trasferimenti` {da_store_id, a_store_id, item_id, nome, quantita, prezzo_unitario (=prezzo_acquisto), regime_iva, origine riparazione|vendita, servizio_id/vendita_id, in_ordine, fatturato, numero_fattura, mese}. Registrato da usa_ricambio (server.py), ordina_ricambio con nuovo `da_store_id` (ordine a carico del cedente: giacenza negativa + in_ordine + notifica), create_vendita cross-store. Annullato con rimozione ricambio / delete vendita; in_ordine chiuso da /magazzino/{id}/arrivo.
- API: GET /api/magazzino/trasferimenti?anno&mese&da_store&a_store&solo_da_fatturare (coppie con imponibile/IVA/totale), GET .../export (xlsx), POST .../{id}/fatturato, PATCH .../{id} (prezzo/regime, solo non fatturati).
- UI: Magazzino → box "Trasferimenti tra negozi" (TrasferimentiNegozi.jsx); dettaglio riparazione → "Ordina da {negozio}" per articoli esauriti.
- Test iteration_25: 6/6 backend + frontend OK.

## 2026-09-28 – Vendita con scarico (servizi accessori/vendita)
- ServizioInput: `magazzino_item_id`, `quantita`. create_servizio (tipo accessori/vendita) → scarica_articolo_servizio: scala giacenza (errore se insufficiente), autocompila prodotto, salva magazzino_nome/magazzino_store_id, registra trasferimento se articolo di altro negozio. delete_servizio ripristina giacenza e annulla trasferimento. In PATCH il collegamento non è modificabile.
- ServizioForm: ricerca "Articolo di magazzino (scarico automatico)" via /magazzino/disponibilita, selezione con quantità; ServizioDetail badge "Scaricato da magazzino ×N".
- Test: curl end-to-end OK (scarico 2 pz, trasferimento Morbegno→Sondrio, giacenza insufficiente 400, delete ripristina), screenshot form OK.

## 2026-09-28 – Scheda cliente → tutti i servizi + ricambio dal magazzino nel form riparazione
- ClientDetail: pulsanti "Aggiungi al cliente" ora includono Riparazione, SIM, Internet, Telefono fisso, Accessori, Ritiro, Vendita (cliente precompilato).
- ServizioForm (riparazione, solo creazione): campo "Ricambio dal magazzino" (ricerca /magazzino/disponibilita con prezzo_acquisto): selezione imposta con_ricambio/tipo/costo; al salvataggio chiama POST /servizi/{id}/ricambi (se disponibile) oppure /ricambi/ordina con da_store_id (se esaurito / altro negozio).
- Verificato via UI: creazione riparazione da scheda cliente con scarico ricambio Morbegno→Sondrio.

## 2026-09-28 – Fix avviso "pronto in laboratorio" al negozio
- Causa: negozi (es. Tirano) senza `telefono_avvisi` → invio silenziosamente saltato (solo pronto_negozio_error nel DB, non visibile).
- Fix server.py: `telefono_avvisi_store()` fallback telefono_avvisi → telefono → numero del WhatsApp collegato del negozio (da WA_SERVICE /status); invio dalla sessione `laboratorio` se connessa (altrimenti sessione negozio); notifica a campanella `riparazione_pronta` sempre creata per il negozio; nuovo POST /servizi/{id}/whatsapp/pronto-negozio (reinvio) + badge errore/reinvia e "Negozio avvisato" in ServizioDetail.
- Test dry-run: pronto→WA a 393890564763 (Tirano) da sessione laboratorio + campanella; pronto_ritiro→cliente da sessione Tirano; consegnato→recensione. Sessioni WA collegate verificate via /status (Tirano, laboratorio, Morbegno, Gravedona…).

## 2026-09-28 – Pannello "Stato invii WhatsApp" in Dashboard
- GET /api/whatsapp/stato-invii?giorni=7 (scoped per utente via wa_sessions_allowed): per sessione/negozio inviati/falliti, ultimi 5 messaggi, ultimi 3 errori, stato collegamento (da WA_SERVICE /status), flag dry_run e servizio_ok.
- `components/StatoInviiWhatsApp.jsx` in Dashboard (tutti i ruoli, ognuno vede i propri negozi). Pallino verde/rosso = sessione collegata; "da ricollegare" se non connessa.
- Nota: la sessione WhatsApp "RS MORBEGNO" ha id c2bf06a7-… diverso dallo store id Morbegno (348642fd-…) → stato "sconosciuto" e gli invii con session=store id Morbegno dipendono dal fallback del microservizio. Da verificare/ricollegare Morbegno da WHP Collegamento.

## 2026-09-28 – Report laboratorio (cosa devono pagare i negozi)
- update_servizio: log cambi stato riparazione in `stato_log` [{stato, at, user_id, user_name}] e attribuzione `lavorato_da_id/lavorato_da/lavorato_at` al primo utente che mette in_lavorazione/pronto (da ora in avanti; le riparazioni vecchie sono "non attribuite").
- `backend/report_laboratorio.py`: GET /api/riparazioni/report-laboratorio?anno&mese&tecnico_id&includi_non_attribuite&min_manodopera=15 (+ /export xlsx). Per negozio: n riparazioni, con ricambio (costo_componente + 2,50 spedizione oppure ricambi magazzino) vs solo manodopera (minuti×0,22775, min 30 min; solo-manodopera min 15 €), centri di costo ricambi/manodopera, totale. Accesso admin/tecnico/can_view_all.
- UI: Riparazioni → pulsante "Report laboratorio" (ReportLaboratorio.jsx).

## 2026-09-28 – Stati clienti coerenti (riparazioni/telefonia vs energia)
- Bug: cliente creato da Riparazioni/Telefonia riceveva lavorazione "da_quotare" e gestione "cambiaora" (stati energia). Causa: default ClientInput (lavorazione da_quotare, gestione cambiaora, tipo_bolletta luce).
- Fix server.py: `cliente_energia(c)` (enel/data_contratto/pod/pdr/fornitore/nuovo_fornitore oppure origine non riparazione/telefonia). create_client: se non energia → lavorazione "" e gestione riparazioni|telefonia; log "cliente_inserito". Migrazione startup `migra_stati_clienti_non_energia` (origine riparazione/telefonia + da_quotare senza dati energia).
- list_clients: `stato_servizio` (ultimo servizio: tipo+stato) per clienti non energia. UI Clienti: colonna Lavorazione mostra "Riparazione: In lavorazione" / "SIM: Attiva" ecc., "Nessuna pratica energia" se nulla; Pagato "-" per non energia. ClientDetail badge "Nessuna pratica luce/gas".

## 2026-09-28 – Fix canali WhatsApp Gravedona + "Mappa invii"
- Bug: `wa_session_cliente` mandava privacy/recensione dei clienti riparazioni/telefonia dal numero CambiaOra (Sondrio) con testo CambiaOra. Fix: clienti non energia → sessione del negozio (laboratorio per riparazioni Morbegno) e testo recensione del negozio (msg_recensione + review_link). ENEL Gravedona → sessione Gravedona; CambiaOra → Sondrio (voluto).
- GET /api/whatsapp/mappa-invii: per negozio elenco flussi → sessione (nome/numero/connessa) → anteprima testo, con problemi (sessione non collegata, review_link/telefono_avvisi mancanti). UI: Dashboard → Stato invii → "Chi invia cosa" (MappaInviiWhatsApp.jsx).
- Test dry-run Gravedona: privacy/pronto/recensione riparazione, privacy/recensione telefonia, privacy/recensione ENEL da Gravedona; CambiaOra da Sondrio.

## 2026-09-30 – Addebito laboratorio nei compensi + minuti base + chi ha comprato il ricambio
- report_laboratorio.calcola: `minuti_minimi` (default 10, param) → manodopera = max(minuti, minuti_minimi)×0,22775; solo manodopera min 15 €. `ricambio_acquistato_da` (nuovo campo servizio: negozio|laboratorio, vuoto=auto: ricambio da magazzino Morbegno → laboratorio, altro magazzino → negozio, ricambio manuale → laboratorio). Addebito ricambio solo se acquistato dal laboratorio. Export xlsx con colonne nuove.
- `addebiti_negozi(mese)` → compensi.calcola aggiunge riga "Addebito laboratorio" (voce addebito_laboratorio, totale negativo) per negozio ≠ Morbegno; netto = lordo − trattenuta − IVA − addebito (addebito fuori dalla base % trattenuta). UI CompensiCalcolo mostra "Laboratorio −€".
- ServizioForm: select "Ricambio acquistato da" quando con_ricambio. ReportLaboratorio: input "Minuti base", colonna acquistato da, minuti → calcolati.

## 2026-09-30 – Fascicolo cliente PDF + Report Compensi PDF
- /clients/{id}/attachments/merged ora genera "Fascicolo": copertina anagrafica (telefono, CF, POD/PDR, fornitori, stato, negozio, privacy, elenco allegati) + tutti gli allegati PDF e immagini (immagini convertite in pagina A4). Pulsante in ClientDetail "Fascicolo PDF (dati + documenti)"; sezione rinominata "Documenti e bollette (allegati)" con upload PDF/immagine.
- GET /api/compensi/report-pdf?anno&mese&per_pagamento&dest_id= → PDF una pagina per destinatario (righe, lordo, trattenuta, IVA, addebito laboratorio, gare in attesa, ricariche/SIM, netto). Bottoni "PDF tutti" e "PDF" per destinatario in CompensiCalcolo. Testo sanificato latin-1.

## Corrispettivi & Contabilità (2026-09-30)
- Nuovo modulo `backend/contabilita.py` (router `/api/contabilita/*`), pagina `/contabilita` (tab Corrispettivi, Punto di pareggio, Report fatturato, Invii e impostazioni) — componenti in `frontend/src/components/contabilita/`
- Corrispettivi giornalieri per negozio (riparazioni, merce, art.74, fatture con n°/pagamento, contanti, POS, versati, IVA 22% scorporata) + spese cassa/prima nota; PDF mensile (fpdf2, landscape)
- Invii: WhatsApp alle 20:30 (cron `corrispettivi-giornalieri`) un messaggio per numero destinatario con tutti i negozi che lo hanno impostato, dal WhatsApp del negozio (default 3792773557 per Morbegno/Gravedona/Sondrio); email il 1° del mese alle 6:30 (cron `corrispettivi-mensile`) con link PDF (60gg) — mittente via servizio Emergent con from_name/reply_to = mail configurata (Sondrio→marisa@ncservizi.it da amministrazioners.gruppo@gmail.com; Morbegno/Gravedona→info@paghesas.it da rscontabilita@gmail.com). Scelta utente: NO SMTP Gmail reale
- Permessi: negozio vede solo i propri store; admin vede completo solo negozi con `condividi_admin` (default Morbegno/Gravedona/Sondrio), gli altri solo badge attivo/ultimo inserimento. Config per negozio in `contabilita_config`
- PDP: voci libere per negozio (precaricate dai fogli; set diverso per Sondrio), valori mensili in `pdp`, corrispettivi negozio inseriti automaticamente nelle entrate. Report annuale: fatturato per mese ENEL/Altro vs anno precedente (corrispettivi + entrate PDP), valori storici manuali in `fatturato_storico`
- Test: iteration_26 — 20/20 backend PASS, frontend E2E PASS. Dati di test ripuliti
- Backlog: import automatico storico 2025/2026 dai fogli Google del report; notifiche email compensi venditori (P2); refactor server.py (P2)
- (2026-09-30) Import storico fatturato dai fogli Google: `POST /api/contabilita/report/importa-fogli` (admin) legge le 3 schede del foglio 1CkU75t1… (Sondrio gid 0, Morbegno gid 1406738088 con split ENEL/ALTRO, Gravedona gid 1680449865) e fa upsert in `fatturato_storico` (fonte foglio_google). Pulsante "Importa storico dai fogli Google" nel tab Report (solo admin). Eseguito in preview: 21 mesi × 3 negozi (2025 + gen–set 2026), totali verificati identici ai fogli. Da rieseguire in produzione dopo il deploy (un click). Tirano non ha una scheda storico.
- (2026-09-30) Import corrispettivi giornalieri dai fogli Google: `backend/contabilita_import.py` (parser generico: blocchi per negozio da colonna RIP., mese/anno dall'intestazione, numeri IT/US, spese prima nota) + `POST /api/contabilita/corrispettivi/importa-fogli` (admin, pulsante "Importa dai fogli Google" nel tab Corrispettivi). Fogli: 1lOiXb… (11 schede ott25–set26 Morbegno+Gravedona), 1gMi8p… (20 schede gen25–set26 Sondrio). Eseguito in preview: 765 giorni + 124 spese, 0 errori; totali verificati (Morbegno set-26 10.261 = foglio). Giorni inseriti a mano NON vengono sovrascritti (fonte foglio_google). Report annuale: lo storico prevale finché corrispettivi+PDP live non lo superano (per Sondrio i corrispettivi di cassa sono solo una parte del fatturato). Da rieseguire in produzione con un click.
- (2026-09-30) Contabilità: pulsante admin "Nuovo negozio" (`POST /api/contabilita/negozi`: crea store + contabilita_config con wa_numero/email/condividi in un colpo, nome duplicato → 400) e blocco "Confronto negozi" nel tab Report (`GET /api/contabilita/report/confronto?anno=`: grafico a barre affiancate + tabella 12 mesi per i negozi condivisi). Test iteration_27 frontend PASS.
- (2026-09-30) Confronto negozi: aggiunta riga "Guadagno netto PDP" per negozio (entrate − uscite del Punto di pareggio per mese, totale annuo; "·" se PDP non compilato). API `report/confronto` ritorna pdp_risultato/pdp_uscite per mese e pdp_tot. Verificato via curl (Morbegno set-26: 10.261+1.400−5.800 = 5.861).
- (2026-09-30) PDP: le spese fisse si ereditano automaticamente dal mese più recente compilato quando il mese nuovo non ha ancora un documento (`ereditato_da` in GET /pdp); banner in UI con pulsante "Conferma per <mese>" (salva i valori). Solo la categoria spese_fisse viene copiata; semifisse/fornitori/entrate partono vuote. Verificato via curl (Gravedona ago→set/nov).
- (2026-09-30) Regola utente: TOTALE corrispettivo = contanti + POS + fatture (più fatture per giorno). `scontrini` = riparazioni+merce+art74 mostrato come quadratura con incassato (contanti+POS) nel dialog. Colonne tabella/PDF riordinate: Contanti, POS, Totale. Verificato via curl (90+60+80+20 = 250).
- (2026-09-30) PDP ristrutturato per CENTRI DI COSTO (`pdp_centri`: default "Morbegno + Gravedona" e "Sondrio", altri negozi singoli; editor admin nel tab PDP, `GET/PUT /pdp/centri`). pdp/pdp_voci ora keyed su `centro_id`; corrispettivi di tutti i negozi del centro entrano in automatico. Seed agosto 2026 dal foglio PDP (SEED_PDP in contabilita.py) per Morbegno+Gravedona — i fornitori del foglio sono ambigui ("reale mese prec"), valori da far verificare all'utente. Confronto negozi: riga PDP per centro, solo mesi compilati. Report annuale non usa più le entrate PDP (solo storico/corrispettivi).
- Riporto contanti mese precedente (`corrispettivi_mese.riporto`, PUT `/corrispettivi/{store}/{anno}/{mese}/riporto`, importato dal foglio: numero in colonna contanti sopra l'intestazione). da_versare = riporto + contanti − spese − versati. Verificato = foglio Morbegno set-26 (833 + 2840 − 1742,40 = 1930,60; − 1900 versati = 30,60).
- (2026-09-30) Riporto automatico: GET corrispettivi ritorna `riporto_proposto` (= riporto + contanti − spese − versati del mese precedente) e `riporto_proposto_mese`; banner ambra "Usa X" nel blocco versamenti salva il riporto con un click (solo se diverso dal riporto attuale). Verificato: ott-26 Morbegno propone 30,60 (saldo set); set propone 832,93 vs 833 del foglio.
- (2026-09-30) Riporto AUTOMATICO: se il mese non ha riporto manuale (`riporto_fonte` ≠ manuale), riporto = non versato del mese precedente (riporto+contanti−spese−versati, solo se >0); badge "automatico" in UI, DELETE `/riporto` torna all'auto. Cron `corrispettivi-fine-mese` (18:00 ogni giorno, agisce solo l'ultimo giorno del mese; `avviso_fine_mese`): WhatsApp al `telefono_avvisi` del negozio dalla sua sessione con "Non hai ancora versato X, verrà riportata su <mese succ.>". Endpoint admin di test `POST /corrispettivi/avviso-fine-mese?giorno=`. In preview Sondrio/Gravedona non hanno telefono_avvisi → errore loggato.
- (2026-09-30) Fatture Agenzia Entrate nel PDP: `backend/fatture_ade.py` (router `/api/contabilita/pdp/fatture`): POST `/importa?centro_id&anno&mese&direzione=emesse|ricevute` (CSV ;/,/tab o XLSX, header riconosciuto per parole chiave: tipo/numero/data/denominazione/imponibile/imposta/totale; note di credito TD04/TD08 negative; dedupe per hash), GET lista+totali, DELETE singola / svuota. Collezione `fatture_ade` {centro_id, anno, mese, direzione, ...}. PDP: entrate "Fatture emesse (AdE)" e fornitori "Fatture ricevute (AdE)" automatiche. UI blocco "Fatture Agenzia Entrate" nel tab PDP (upload, totali, dettaglio collassabile). Verificato via curl con CSV di esempio (2.818,73 netto, duplicati 3/3).
- (2026-09-30) Fornitori da fatture: `_ricevute_per_fornitore` in contabilita.py raggruppa le fatture ricevute AdE per controparte e le abbina alle voci fornitori per token (Sifar, Enel, Eolo, Iliad, Nexi, DHL…); valore voce = manuale + fatture (badge "fatture X + manuale" in UI); le non abbinate finiscono nella riga automatica "Fatture ricevute non abbinate (AdE)" (ade_non_abbinate nel payload). Verificato con CSV: Enel 5.595,02, Eolo 2.293,60, Sifar 255,66; "associazione station one" non abbinata.
- Analisi strategica AI: `backend/pdp_analisi.py` (router `/api/contabilita/pdp/analisi` GET cache / POST genera) usa emergentintegrations LlmChat openai gpt-5.4 con EMERGENT_LLM_KEY (già in .env); prompt in italiano con dati PDP mese, 12 mesi precedenti compilati, fatturato per negozio vs AP; salva in `pdp_analisi`. UI `PdpAnalisi.jsx` (react-markdown, no plugin typography → classi arbitrarie). Testato: risposta coerente (~10s). Avvertenza fiscale in UI.
- (2026-09-30) Accessi contabilità: in `contabilita.py` `_is_admin` = solo role admin (can_view_all NON basta più); `_miei_store(user)` usa l'override `users.contabilita_store_ids` se presente, altrimenti store_ids. Admin: GET `/contabilita/utenti`, PATCH `/contabilita/utenti/{id}` {contabilita_store_ids|null}. UI "Chi vede i corrispettivi" nel tab Impostazioni (chip per negozio, Ripristina). Deborah (operatore, can_view_all) → contabilita_store_ids=[Morbegno] impostato in preview; DA RIFARE IN PRODUZIONE con un click.
- (2026-10-01) BUG PROD "riparazione pronta" Sondrio non inviata: RCA deployer → servizi creati senza `venditore_id` (admin/operatore senza scelta negozio) → sessione WA "default" inesistente. Fix server.py: (1) create_servizio: venditore_id vuoto → negozio del cliente, poi primo store dell'utente; (2) `wa_session_servizio`: senza negozio usa quello del cliente e lo salva sul servizio (log warning); (3) reinvio da wa_log con session "default" ri-risolve la sessione dal servizio; (4) invia_avviso_pronto usa la sessione risolta anche per il template del negozio. Testato in preview (sessione abbe8ad2 Sondrio, ok=True). Messaggi già falliti in prod: reinviabili da Dashboard → Stato invii WhatsApp (ora usano la sessione giusta). Doc RCA: /app/deployer-agent-docs/RCA_477cd1c1-….MD
- (2026-10-01) VENDITA SU ORDINAZIONE: `backend/vendite_ordine.py` (apri_ordine: crea articolo magazzino se manca, giacenza -qta, in_ordine, etichetta "Vendita Cognome Nome", servizio stato `in_ordine` con acconto/ordine_fornitore/ordine_at; `arrivato(item_id)` agganciato in magazzino_ricambi.arrivo_ricambio → servizi vendita in_ordine → `pronto_ritiro` + WhatsApp "ordine_arrivato" dal negozio con saldo; `consegna` via POST /servizi/{id}/consegna-ordine → consegnato+pagato). ServizioInput: da_ordinare, acconto, ordine_fornitore, ordine_articolo. UI: VenditaOrdineBox (form), VenditaOrdineStato (dettaglio), DaOrdinare mostra anche vendite e fornitore; Clienti: pulsante Vendita apre ServizioForm (non più /vendite), righe servizi collegati cliccabili → ServizioDetail. Test iteration_28/29.
- (2026-10-01) FIRMA BOLLE RITIRO: `backend/firma_ritiro.py`. Telefono cliente OBBLIGATORIO (≥9 cifre) su POST /ritiri; `firma_negozio` = nome utente loggato stampato nel PDF sotto "Firma negozio"; alla creazione WhatsApp al cliente (dal negozio, tipo firma_ritiro) con link pubblico FRONTEND_URL/firma/<token> + OTP 6 cifre (30 min). Firma: (a) pagina pubblica /firma/:token (canvas) → POST /api/public/firma/{token} {firma_png} → PNG su object storage, PDF rigenerato con immagine firma + nota di firma elettronica; (b) OTP in negozio → POST /ritiri/{id}/firma-otp {codice}; reinvio POST /ritiri/{id}/firma-reinvia. Bolla rigenerata e riunita ai documenti già allegati. UI Ritiri: campo telefono, allegati subito nel form di creazione (upload dopo POST), badge "firma in attesa/firmata (OTP|link)", pulsanti OTP e reinvia. RitiroDaRiparazione: campo telefono. Test backend end-to-end OK (test_firma.py).


## 2026-10-01 — Allegati documenti su cliente (Ritiri + Clienti)
- Ritiri: se la bolla viene creata senza cliente in anagrafica, il backend crea il cliente al volo (origine 'ritiro'); i documenti caricati sulla bolla vengono copiati anche negli allegati del cliente (visibili in ClientDetail, riutilizzabili).
- Clienti: nel form Nuovo/Modifica cliente è possibile allegare documenti (PDF/JPG/PNG/WEBP) che vengono caricati su /clients/{id}/attachments dopo il salvataggio.
- Testato: backend via curl (creazione ritiro senza client_id → cliente + allegato), UI form Clienti via screenshot.

## 2026-10-01 — Sync Fogli Ritiri + Scanner documento + Totale giornata corrispettivi
- Fogli Google ritiri (google_drive.py): per ogni negozio viene creato "Ritiri <Negozio>" in Drive `Gestionale RS/Ritiri/<Negozio>`, una scheda per anno, 15 colonne; riga upsert per N. bolla ad ogni creazione/documenti/firma/cambio stato (hook in carica_ritiro_su_drive e report_ritiri.aggiorna_stato_ritiro). Endpoint: POST /api/google-drive/riallinea-fogli-ritiri (admin), GET /api/google-drive/fogli-ritiri. Pulsante "Riallinea fogli" + link ai fogli nella GoogleDriveCard (pagina Ritiri). Usa lo scope drive.file già autorizzato (Sheets API su file creati dall'app). Testato con mock (/tmp/test_sheet.py); in preview Drive non è collegato.
- Scanner documento: tasto "Fotografa documento" (input capture=environment) in ClientDetail, ClientForm e form Ritiri.
- Corrispettivi: totale giornata = (contanti+POS se inseriti, altrimenti scontrini) + fatture (fix "non vedo il totale" quando non si inseriscono contanti/POS); card "Incassato oggi"; colonna Totale sempre mostrata.

## 2026-10-01 — Riuso documenti ritiri, Alert quadratura, Non riscosso
- Ritiri: scelto un cliente in anagrafica, il form mostra i suoi allegati con tasto "Allega alla bolla" (POST /api/ritiri/{id}/documenti-da-cliente {attachment_ids}); avviso se il documento ha più di 5 anni. Caricando documenti nuovi, checkbox "Sostituisci" (default ON) marca is_deleted i vecchi allegati origine 'ritiro' del cliente (param Form `sostituisci` su POST /ritiri/{id}/documenti).
- Corrispettivi: nuovo campo `non_riscosso` + `non_riscosso_note` (es. saldo telefono operatore compensato da cessione credito). quadratura_diff = scontrini − (contanti+POS) − non_riscosso; totale = (contanti+POS+non_riscosso se inseriti, altrimenti scontrini) + fatture. Al PUT, se |diff| ≥ 1€ e incasso>0 → WhatsApp immediato al negozio (telefono_avvisi, tipo corrispettivi_quadratura). Colonna "Non riscosso" e ⚠ in tabella; riga nel WA giornaliero.

## 2026-10-01 — Corrispettivi: totale = scontrinato
- Rimossa la logica 'incassato oppure scontrini': totale giornata/mese = scontrini (riparazioni+merce+art74) + fatture. Il Non riscosso è una voce separata (campo nel dialog giorno, colonna in tabella, card nei totali mese, riga nel PDF/WA) e rientra solo nella quadratura: scontrini = contanti + POS + non riscosso.

## 2026-10-02 — Fallback interno invii corrispettivi
- RCA deployer: lo scheduler piattaforma NON ha invocato /api/cron/corrispettivi-giornalieri il 1/10 (nessuna chiamata nei log prod; secret presente). Aggiunto `contabilita.invii_programmati_loop()` (avviato allo startup): ogni 5 min, dopo le 20:30 Roma invia il WA giornaliero se manca il log `wa_giornaliero` del giorno (i log degli invii manuali per singolo negozio hanno `solo_store` e non bloccano); dalle 18:00 dell'ultimo giorno del mese invia l'avviso fine mese se manca `wa_fine_mese`. Il cron piattaforma resta attivo come primario (idempotente grazie al log).

## 2026-10-02 — Fix input importi con virgola (Contabilità)
- Causa 'non riscosso resta 0': il componente `Num` (shared.jsx) era `type=number` e scartava la virgola italiana (771,81 → vuoto → 0). Ora `type=text inputMode=decimal`, accetta virgola e punto (convertita in punto, max 2 decimali). Vale per tutti gli importi dei corrispettivi.

## 2026-10-02 — Date default oggi + documenti in ogni form cliente
- ServizioForm: data_attivazione (telefonia) e ClientForm: data_contratto precompilate con la data odierna (modificabili).
- Nuovo componente `DocumentiPicker.jsx` (file + fotocamera) con helper `uploadDocumenti(files,{clientId,servizioId})`; usato in ClientForm, ServizioForm (riparazione/telefonia: allegati salvati sul cliente E sul servizio), VenditaForm (sul cliente). Ritiri mantiene il suo form (riuso/sostituzione).

## 2026-10-02 — Documenti nel dettaglio servizio
- ServizioDetail: upload multiplo + 'Fotografa documento' nella card allegati; i file vengono salvati sul servizio E sulla scheda cliente (uploadDocumenti). Nuova sotto-sezione 'Documenti sulla scheda cliente' (lista scaricabile da /clients/{id}/attachments).

## 2026-10-03 — Accesso contabilità Deborah (prod)
- In produzione Deborah non aveva `contabilita_store_ids` (il fix precedente era solo dato in preview). Aggiunto `contabilita.seed_accessi()` allo startup: ACCESSI_DEFAULT {deborah@cambiaora.local: [morbegno]} impostato se manca l'override. Modificabile da admin in Contabilità → Invii e impostazioni → Accessi.

## 2026-10-03 — Orario WA corrispettivi → 19:00
- crons.yml corrispettivi-giornalieri '0 19 * * *' (Europe/Rome); fallback interno invii_programmati_loop ≥ 19:00; etichette UI aggiornate.

## 2026-10-05 — Vendite: stati Ordinato/Arrivato/Ritirato + Pagato/Da pagare + WA
- vendite.py: `stato` (ordinato|arrivato|consegnato), `pagato`, `acconto`, `fornitore`, `stato_log`. Nuova categoria `telefono_ricondizionato` (IVA 22%); IVA_DEFAULT telefono_usato→art36, altri→iva22 (auto nel form, modificabile per usato).
- Ordinato: crea/usa articolo magazzino, quantità −1 con in_ordine, WA MSG_ORDINATO dal negozio (session=store_id). POST /api/vendite/{id}/stato {stato,pagato,numero_fattura}: →arrivato: magazzino +1 (torna a 0, in_ordine False) + WA MSG_ARRIVATO (con saldo se da pagare); →consegnato: pagato, recensione in coda (accoda_recensione_vendita in server.py, session negozio, rispetta no_recensioni/review_link). Delete ripristina.
- UI: VenditaForm box "Stato della vendita" (chip), Pagato/Da pagare, acconto, fornitore; telefono obbligatorio per nuovo cliente; cliente in anagrafica obbligatorio per ordinato/arrivato. Vendite.jsx: colonna Stato + badge Da pagare, pannello Avanzamento nel dettaglio (Arrivato / Ritirato e pagato / Ritirato da pagare / Segna pagato), esiti WA.
- Testato via API end-to-end (mag −1→0, WA ordinato/arrivato dal negozio Sondrio, consegnato) + smoke UI.

## 2026-10-05 — Magazzino: telefoni ordinati per i clienti
- /api/magazzino/da-ordinare arricchito con tipo_ordine (vendita|ricambio), cliente, telefono, prezzo/acconto (dal registro vendite `ordinato` o dai servizi `in_ordine`). POST /magazzino/{id}/arrivo ora chiama anche vendite.arrivato_da_magazzino → vendita Arrivato + WA cliente. DaOrdinare.jsx diviso in 'Telefoni ordinati per i clienti' (tasto Arrivato rapido) e 'Ricambi da ordinare'.

## 2026-10-05 — Utenze energia multiple per cliente
- Modello già esistente: ogni utenza = un record `clients` (compenso per utenza), collegati per CF/P.IVA/telefono (/clients/{id}/collegati, ora con indirizzo/civico/comune). Aggiunto: badge 'N luce · M gas' in lista Clienti (campo `utenze` calcolato in GET /clients), pulsanti 'Utenza Luce' e 'Utenza Gas' sempre disponibili in 'Aggiungi al cliente', titolo 'Nuova utenza … · cliente' con hint e campo indirizzo evidenziato (indirizzi diversi per utenza), sezione 'Altre utenze energia di questo cliente' con indirizzo.

## 2026-10-05 — Lista Clienti per persona
- GET /clients restituisce `persona_key` (CF/P.IVA/telefono) e `indirizzo`. Clienti.jsx: toggle 'Per persona (N)' / 'Per utenza (N)' (default per persona), raggruppa client-side, riga principale con chevron espandi e badge '2 luce · +1', sotto-righe viola con tipo/POD-PDR/indirizzo.

## 2026-10-05 — Vendite: campo Fornitore sempre visibile
- VenditaForm: box 'Stato della vendita' visibile anche in modifica (chip disabilitati), campo 'Ordinato da (fornitore)' sempre presente (obbligatorio se Ordinato) con datalist da /meta `fornitori_magazzino` (distinct magazzino+vendite). PATCH vendita aggiorna il fornitore anche sull'articolo di magazzino. Dettaglio vendita mostra 'Fornitore (ordinato da)'.

## 2026-10-05 — Promemoria ordini fermi
- vendite.avvisi_ordini_fermi(): ogni mattina (cron riparazioni-ferme 8:30) WA al numero avvisi del negozio con i telefoni `ordinato` da ≥5 giorni (ORDINE_FERMO_GIORNI), raggruppati per negozio, ripetuto ogni 5 giorni (avviso_ordine_fermo_at); log contabilita_log tipo ordini_fermi. Test /tmp/test_ordini_fermi.py.

## 2026-10-05 — Cliente multi-contatto + 'Dopo il salvataggio aggiungi…'
- ClientInput: telefoni_extra[], email_extra[] (form: campi separati da virgola; ricerca /clients?q anche su extra; mostrati in ClientDetail).
- ClientForm (solo Nuovo cliente): riquadro chip Luce/Gas/SIM/Internet/Fisso/Riparazione/Accessori/Vendita/Ritiro → prop onAggiungi(tipo, clienteSalvato); Clienti.jsx apre subito il form corrispondente (nuova utenza prefill, ServizioForm, /vendite?cliente=, /ritiri?cliente=). Script login preview: /app/memory/login_preview.sh.

## 2026-10-05 — Scheda cliente ovunque
- Nuovo `ClienteLink.jsx`: nome cliente cliccabile → /clienti?apri=<id> (Clienti.jsx apre ClientDetail con 'Aggiungi al cliente'). Usato nelle liste Riparazioni, Telefonia (mobile/fisso), Vendite, nel dettaglio vendita e nel titolo di ServizioDetail.

## 2026-10-05 — Uso utenza + stato 'Ricambio arrivato'
- Clienti energia: campo `uso_utenza` (residenza|non_residenza|business) con chip nel form (sezione indirizzo) e nel dettaglio.
- Riparazioni: nuovo stato `ricambio_arrivato` (RIP_STATI backend/frontend, STATI_RIP_APERTI, label). Al passaggio (manuale via PATCH o automatico dal carico arrivo in Magazzino per riparazioni in attesa ricambio) parte il WA al cliente dal negozio: MSG_RICAMBIO_ARRIVATO 'Ciao {nome}! Il ricambio del tuo {dispositivo} è arrivato: passa o contattaci per la riparazione. Buona giornata!'; esito in ricambio_msg_sent_at/_error con badge in ServizioDetail.

## 2026-10-05 — Avviso manuale 'arrivato / disponibile in negozio'
- POST /api/clients/{id}/whatsapp/disponibile {articolo, saldo?}: WA dal negozio del cliente (MSG_DISPONIBILE), per qualsiasi cliente; bottone 'Avvisa: arrivato / disponibile in negozio' nella card WhatsApp di ClientDetail (prompt articolo).
- POST /api/vendite/{id}/whatsapp/arrivato: invia/reinvia MSG_ARRIVATO in qualsiasi stato; bottone nel dettaglio vendita.

## 2026-10-07 — WhatsApp personalizzato dalla scheda cliente
- Backend: POST /api/clients/{id}/whatsapp/custom (message, phone opzionale tra telefono/telefoni_extra; segnaposto {nome}; sessione WA del negozio del cliente; log wa_log tipo "custom"); GET stesso path = ultimi 5 invii custom.
- Frontend: WaCustomDialog.jsx + tasto "Scrivi WhatsApp" (wa-custom-button) in ClientDetail; messaggio precompilato "Ciao {nome}, ", scelta destinatario, storico ultimi 5. Testato con testing_agent (iteration_30) OK.
- Backlog P1: refactor server.py / ClientForm.jsx / ServizioDetail.jsx. P2: email automatiche compensi venditori.

## 2026-10-07 — Vendite: stato modificabile + cliente obbligatorio
- Dettaglio vendita: box stato sempre visibile; possibile anche tornare indietro (consegnato→arrivato/ordinato, con ripristino magazzino se torna a ordinato). Backend POST /vendite/{id}/stato non blocca più i passi indietro.
- Nuova vendita richiede sempre client_id (rimosso "nome cliente libero"); backend 400 se manca. Import da foglio invariato.

## 2026-10-07 — Vendite: collega cliente a vendite senza scheda
- POST /api/vendite/{id}/cliente {client_id}: aggiorna client_id/client_name/client_telefono.
- AssegnaClienteDialog.jsx: ricerca cliente esistente o creazione al volo (nome precompilato da cliente_nome). Tasto nel dettaglio vendita (vendita-assegna-cliente-main) + badge "senza scheda" in lista.

## 2026-10-07 — WA "Invito bollette" (Centro Alert, 20 gg)
- Clienti in alert rinnovo da >=20 gg (giorni_al_rinnovo <= 25, >= -30), lavorazione non rinnovato/cambio_effettuato, con telefono, 1 invio per scadenza (bollette_msg_sent_for), dedupe per telefono. Template msg_bollette per negozio (Negozi -> Messaggi).
- Endpoint: GET /energia/avvisi-bollette/anteprima, POST /energia/avvisi-bollette/invia-ora (admin). Cron: webhook /cron (whatsapp) + loop interno avvisi_bollette_loop ore 10 Italia.
- UI: Dashboard Centro Alert tasto "WA bollette (N)" con lista e conferma (AvvisiBolletteButton.jsx); voce in messaggi-previsti cliente.
- Dopo invio WA bollette: lavorazione -> "richieste_bollette" (su tutte le utenze con stesso telefono/contratto); Centro Alert mostra badge "WA bollette <data>" (campo bollette_msg_sent_at in /alerts rinnovi).
- Clienti: filtro toggle "WA bollette inviato" (?bollette_inviato=1) + badge data invio in lista.

## 2026-10-07 — Clienti <-> Vendite collegati
- list_clients include db.vendite: tag "rip", stato_servizio tipo "vendita_ordine" (stato/articolo/pagato), vendita_fornitore/vendita_articolo (colonna Fornitore).
- GET /clients/{id}/servizi aggiunge le vendite come tipo "vendita_ordine"; ClientDetail le mostra e le apre in /vendite?apri=<id>.
- Dettaglio vendita: tasto "Ritira l'usato" -> /ritiri?cliente=<id>&negozio=<store_id> (Ritiri.jsx precompila cliente + negozio della vendita).
- Permuta: RitiroInput.vendita_id -> la vendita riceve permuta_ritiro_id/numero/articolo/valore; saldo WA e "Totale da incassare" nel dettaglio = prezzo*q - acconto - permuta. Lista vendite mostra "permuta -X". Dopo la bolla si torna a /vendite?apri=<id>.
- Vendite stati: label "arrivato" = "In attesa di ritiro"; flusso guidato nel dettaglio: Ordinato -> (solo) Arrivato/avvisa -> In attesa di ritiro -> Ritirato pagato / da pagare; nessun salto automatico a Ritirato.
- Sollecito ritiro: vendite.sollecita_ritiri_in_attesa (stato arrivato, arrivato_at > 7gg, ripetuto ogni 7gg, campo wa_sollecito_ritiro_sent_at), nel cron webhook + loop interno ore 10. POST /vendite/sollecita-ritiri (admin) per invio manuale.

## 2026-10-08 — Corrispettivi: fatture POS/contanti scalate nella quadratura
- _norm: fatture_pos/fatture_contanti, pos_scontrini=pos-fatture_pos, contanti_scontrini=contanti-fatture_contanti; quadratura_diff = scontrini - contanti_scontrini - pos_scontrini - non_riscosso. Contanti/POS restano lordi (da versare include fatture contanti). Totali mese includono fatture_pos/fatture_contanti; GiornoDialog e riepilogo aggiornati.
- (Invertito su richiesta) Contanti/POS inseriti = solo scontrini (campi contanti_inseriti/pos_inseriti); contanti/pos finali = inseriti + fatture pagate contanti/POS. Docs legacy (senza *_inseriti, es. import fogli) trattati come lordi. _norm idempotente.

## 2026-10-09 — Clienti <-> Ritiri collegati
- list_clients include db.ritiri: tag "ritiro" (filtro tipo_servizio=ritiro), stato_servizio tipo "ritiro" (articolo, bolla, firma_stato). GET /clients/{id}/servizi aggiunge i ritiri; ClientDetail li elenca e apre /ritiri?apri=<id> (riga evidenziata + ricerca su n. bolla). Nuovo GET /ritiri/{id}.
- Fix 2026-10-09: _norm tratta SEMPRE contanti/pos salvati come "solo scontrini" (anche docs legacy senza *_inseriti) e somma le fatture; verificato con caso Morbegno 08/10 (fattura 183 contanti) -> diff 0.

## 2026-10-14 — Punto di pareggio completo
- _pdp_calcolo: include spese_cassa (prima nota + import fogli) raggruppate per motivo come costi fissi; incasso {incassato, contanti, pos, non_riscosso, iva}; break_even {costi_fissi, costi_variabili(fornitori), mdc, mdc_pct, bep_fatturato=fissi/(mdc/fatturato), bep_motivo, margine_sicurezza, bep_giorno, media_giorno, proiezione}. GET /pdp/trend (6 mesi).
- PdpDashboard.jsx: KPI fatturato/incassato/spese/utile, box BEP con formula, grafico trend. PuntoPareggio: riga auto "Spese contanti prima nota" in semi-fisse, calcolo live.

## 2026-10-14 — Verifica corrispettivi telematici AdE
- backend/corrispettivi_ade.py: import CSV/XLSX/ZIP/XML (POST /contabilita/corrispettivi-ade/importa), abbinamento matricola RT -> negozio (GET/PUT /matricole, collection rt_matricole), collection corrispettivi_ade (chiave matricola+data). confronto_mese iniettato in GET /contabilita/corrispettivi (confronto_ade + ade_totale/ade_diff per riga): confronta scontrini (rip+merce+art74) con AdE.
- CorrispettiviAde.jsx nel tab Corrispettivi + colonna "AdE" in tabella.

## 2026-10-14 — Ricerca/KPI/Magazzino/Portali
- Ricerca clienti per parole (ogni parola in nome|cognome|cf|tel|email|piva).
- GET /attivita/mese: totali mese per voce + obiettivi -> RegistroRapido mostra oggi + mese/target con barra e badge "Il tuo <mese>".
- Servizi accessori/vendita: obbligo magazzino_item_id o non_a_magazzino (400 altrimenti). SIM: picker "SIM dal magazzino" (categoria sim) con scarico. Ritiri: rigenerato sempre creato (checkbox rimossa).
- KPI: voci pellicola/cover/cavo_caricatore automatiche da servizi accessori scaricati (_voce_accessorio per parole chiave).
- Portali: apriPortaleDopoSalvataggio -> evento portale:apri -> PortaleDialogHost (App.js) con tasto grande "Apri portale".

## 2026-10-14 — Sotto scorta + barcode vendita
- magazzino.scorta_minima (default accessori 2, sim 3); controlla_sotto_scorta(item_id) dopo ogni scarico (servizi + vendite): WA al telefono_avvisi del negozio, tipo magazzino_sotto_scorta, una volta (sotto_scorta_avvisato_at, reset quando torna sopra soglia). Badge "sotto scorta" in Magazzino, campo soglia nel form.
- GET /magazzino/barcode/{codice}?store_id=: articolo con giacenza>0; ServizioForm accessori: digitando/scansionando 8-14 cifre nel campo ricerca seleziona automaticamente l'articolo.

## 2026-10-14 — Scadenze energia su 12 mesi
- compute_dates: data_scadenza = contratto + 12 mesi; data_rinnovo (ricontatto) = scadenza - 2 mesi; giorni_alla_scadenza aggiunto. Prima: scadenza = attivazione(+2m)+12m = +14m.
- Etichette aggiornate (Clienti, Dashboard, ClientDetail, export, digest email con colonna scadenza). WA rinnovo (60 gg prima della scadenza) ora coincide col ricontatto.

## 2026-10-14 — Import PDP dai fogli Google
- backend/pdp_import.py: SHEET_PDP + GIDS_PDP (gen-ott 2026). Per tab: riepilogo per negozio -> pdp.valori (entrate Eolo/Energia/Telefonia/Pacchi, fisse, semi-fisse) per centro; fatture attive/passive -> fatture_ade (hash dedupe, fonte foglio_google); corrispettivi RT -> corrispettivi_ade + rt_matricole auto. POST /contabilita/pdp/importa-fogli (admin), tasto "Importa dai fogli Google" nel tab PDP.
- _pdp_calcolo: se ci sono fatture emesse, le voci entrate manuali NON si sommano (gia comprese); fornitori abbinati AdE sostituiscono il manuale (niente doppio conteggio). entrate_info nel payload.

## 2026-10-14 — Schede automatiche + report differenze import PDP
- pdp_import.scopri_schede(): legge htmlview del foglio e riconosce tab tipo nov26/DIC26/gen27 (>=2026-01); unione con GIDS_PDP fissi. esito[].nuova_scheda.
- _confronto(): per mese righe {voce, foglio, gestionale, diff, ok}: corrispettivi per negozio, voci spese/entrate, totali fatture emesse/ricevute. Endpoint passa _mese_dati.
- Frontend: PdpImportReport.jsx (dialog, righe rosse se diff) aperto dopo "Importa dai fogli Google".

## 2026-10-14 — Import notturno PDP + giorni discordanti
- Cron pdp-fogli-notte (02:00 Europe/Rome) -> POST /api/cron/pdp-fogli-notte -> contabilita.import_pdp_notturno(): import, confronto, stato in pdp_import_stato{id:ultimo,chiavi}, WA a NUMERO_AMMINISTRAZIONE solo per differenze nuove (tipo pdp_import_notturno).
- Righe "Corrispettivi <negozio>" del confronto hanno store_id + giorni[{data,scontrini,foglio,diff}]; PdpImportReport espande la riga al click.

## 2026-10-14 — Correzione rapida giorno + allineamento dal foglio
- POST /contabilita/pdp/allinea-giorni {store_id, giorni:[{data,foglio}]}: crea SOLO i giorni vuoti (merce=contanti=totale RT, nota "Compilato dal foglio Google", fonte foglio_google), salta esistenti.
- PdpImportReport: matita per giorno -> GiornoDialogLoader carica la riga e apre GiornoDialog; tasto "Usa il valore del foglio (N giorni mancanti)"; onChanged ricarica PDP e rilancia import per aggiornare il report.

## 2026-10-16 — Ordine ricambio completo + visibilita magazzino
- GET /magazzino e /magazzino/export: lettura aperta a tutti i ruoli (scrittura resta limitata al proprio negozio via magazzino_scope). /magazzino/disponibilita restituisce barcode.
- OrdinaInput: barcode, fornitore, prezzo_acquisto, prezzo_vendita, soglia_minima; ricerca articolo prima per barcode poi marca/modello; completa i campi vuoti di un articolo esistente.
- OrdinaRicambio.jsx: campo barcode (autocompila da disponibilita), fornitore/prezzi/soglia; al submit cerca altri negozi con giacenza>0 e propone "Si, prendi da X" / "No, ordina comunque".

## 2026-10-16 — Tracciamento consegna trasferimenti
- trasferimenti.registra: stato_consegna=da_consegnare, portato_da, pagato=false. PATCH /magazzino/trasferimenti/{id}/consegna {portato_da, stato_consegna(da_consegnare|in_viaggio|arrivato), pagato, note_consegna} -> partito_at/consegnato_at/pagato_at/pagato_da. Coppie: non_pagato, da_consegnare. Export con colonne Portato da/Consegna/Arrivato il/Pagato.
- TrasferimentoConsegna.jsx dentro TrasferimentiNegozi: badge stato, "Parte con…" (chi lo porta) -> In viaggio -> Arrivato; toggle Pagato/Non pagato indipendente dalla fattura.

## 2026-10-17 — Ricambi multipli e articolo nuovo alla creazione riparazione
- Verifica: prima solo 1 ricambio esistente collegabile dal form. Ora RicambiForm.jsx: lista ricambi multipla (RicambiScelti), riga "Ricambio non in magazzino: crealo" (barcode, tipologia, marca, descrizione, fornitore, prezzi, qta) -> al salvataggio collegaRicambi: esistente disponibile -> /ricambi; esaurito o nuovo -> /ricambi/ordina (giacenza negativa, in ordine).

## 2026-10-17 — Arrivo di tutti i ricambi
- magazzino_ricambi: _aggiorna_servizio_arrivo -> stato ricambio_arrivato + avviso WA cliente SOLO quando nessun ricambio resta in ordine (prima scattava al primo pezzo). /magazzino/{id}/arrivo ritorna riparazioni_in_attesa_altri_pezzi. Nuovo POST /servizi/{id}/ricambi/arrivo-tutti: carica tutti i pezzi in ordine, trasferimenti.arrivato, stato+avviso.
- ServizioDetail: box "Arrivati tutti: carica e avvisa il cliente" quando ci sono ricambi in ordine; badge "Arrivato gg/mm".

## 2026-10-18 — FASE 1 IVA (audit + modulo)
- Causa radice IVA assente: (a) unica IVA = stima 22% in _norm su scontrini+fatture manuali, mostrata solo come sottotitolo PDP; (b) fatture_ade e corrispettivi_ade salvano imposta ma totali_mese proietta solo totale -> IVA reale mai aggregata; (c) nessuna sezione/UI IVA; (d) fatture manuali nei corrispettivi contate a 22% anche se esenti (doppio conteggio con fatture_ade).
- Fix: _norm iva = solo (riparazioni+merce)*22/122. Nuovo backend/iva.py: GET/PUT /contabilita/iva, PUT /iva/config (periodicita), GET /iva/anno. Collezioni nuove: iva_periodi {centro_id,anno,mese,credito_precedente,iva_foglio,saldo_calcolato,note}, iva_config {centro_id,periodicita}. Vendite: RT AdE (certo) / RT parziale+stima / scontrini 22% (stima); art74 fuori campo; fatture per aliquota implicita (22/10/5/4/0/mista); detraibilita art.19-bis1 via REGOLE_DETRAIBILITA (telefonia 50%, carburanti 40%) segnalate; credito precedente manuale o riporto automatico da saldo negativo; scadenza F24 mensile/trimestrale(+1%).
- pdp_import legge cella "IVA" del foglio -> iva_periodi.iva_foglio, confrontata col saldo.
- Frontend: tab IVA (IvaDashboard.jsx) con badge certo/stima/mancante, aliquote, dati mancanti, documenti da controllare.
- FASI 2-6 (import Excel AdE con anteprima, collegamento chiusure, PDP netto IVA per negozio/azienda + obiettivi/previsioni, pianificazione fiscale) IN ATTESA conferma utente.

## 2026-10-18 — IVA completa (punti 1-6 utente) — TESTATA (pytest 11/11 backend/tests/test_iter33_iva.py + UI)
- _norm: iva=None (nessuna stima); totali includono "scontrini". PDF/email corrispettivi senza colonna IVA.
- fatture_ade: totali_mese con imponibile/imposta/note_credito per direzione; natura_iva (N1-N7 -> esclusa/non_soggetta/non_imponibile/esente/regime_margine/reverse_charge/iva_altro_stato; forfettario; da_verificare se IVA 0 senza natura); riconcilia_manuali (numero, poi importo); /anteprima (colonne, duplicati per hash, fuori mese, note) + /conferma (solo non duplicate) + PATCH /{id}/natura.
- iva.py: corrispettivi SOLO RT AdE, giorni senza RT = non_determinabile_lordo (mai stimati/azzerati), copertura per negozio, aliquote RT (da XML Riepilogo se presenti), reverse charge segnalato, note di credito, rettifiche manuali, periodicita non assunta (scadenza None finche non impostata). certezza certo/incompleto/mancante.
- _pdp_calcolo: entrate = scontrini + fatture AdE + fatture chiusure NON riconciliate; payload iva{determinabile, ricavi_netti...}, fatture_manuali, ade_dettaglio.
- Frontend: IvaDashboard (anche compatto dentro PDP), AdeAnteprima dialog, PuntoPareggio chiavi entrate dinamiche.
- Residui settembre 2026: 7 gg RT mancanti per negozio (Morbegno 2.250, Gravedona 249 lordi), 5 gg discordanti, 2 fatture chiusure senza AdE (1.977), 7 doc natura da verificare, foglio IVA 2.589,27 vs calcolo 2.449,25.
- Fasi 5-6 (PDP netto IVA per negozio/azienda, obiettivi, previsioni; pianificazione fiscale imposte/liquidita) ANCORA DA FARE; parametri fiscali da chiedere all utente.

## 2026-10-18 — Fasi 5-6 + RT mancanti
- backend/fiscale.py: GET /contabilita/fiscale (piano: reddito YTD/previsione, imposte per regime ditta_individuale[IRPEF scaglioni+addizionali+INPS commercianti] / srls[IRES+IRAP], acconti 40/60 metodo storico se imposte_anno_prec, scadenze 30/06 30/11 INPS 16/02-05-08-11 IVA 16 mese succ, liquidita mensile, simulazione ricavi_pct/costi_pct), PUT /fiscale/config (fiscale_config), GET /fiscale/negozi (PDP per negozio+azienda: lordi, netti IVA solo se RT certo, fissi/variabili ripartiti pro quota, MDC, BEP, obiettivo, YTD, previsione), PUT /fiscale/obiettivi (pdp_obiettivi). Default regime: morbegno+gravedona=ditta individuale (Enrico Mangani), altri (Sondrio)=srls; parametri da_verificare finche non confermati.
- corrispettivi_ade /importa ritorna giorni_caricati; IvaDashboard: upload XML/ZIP RT per negozio sui giorni mancanti.
- Frontend: tab Pianificazione fiscale (PianoFiscale.jsx), PdpNegozi.jsx dentro PDP.

## 2026-10-19 — Tasto grande "Crea ricambio a magazzino (−1, in ordine)" in creazione, MODIFICA (ServizioForm isEdit -> collegaRicambi su PATCH) e dettaglio riparazione; piu ricambi per riparazione.

## 2026-10-19 — Alert scadenze fiscali + Export commercialista
- fiscale.alert_scadenze(): cron scadenze-fiscali 08:00 -> POST /api/cron/scadenze-fiscali; WA a NUMERO_AMMINISTRAZIONE per scadenze a +7 gg, dedupe in fiscale_alert_log (key centro|data|voce).
- GET /contabilita/fiscale/export-commercialista?centro_id&anno&mese -> xlsx 6 fogli (Riepilogo IVA, Fatture emesse, Fatture ricevute, Corrispettivi RT vs chiusure, Differenze da riconciliare, Punto di pareggio). Tasto "Excel commercialista" nel tab IVA.

## 2026-10-19 — Report inserimenti mensili
- backend/report_inserimenti.py: GET /report/inserimenti?mesi&store_id&user_id (servizi per tipo, vendite, ritiri, utenze luce/gas, nuovi clienti -> per lavorazione/negozio/persona × mese + dettaglio negozio×persona; scope negozio per ruoli non admin) + /export xlsx 4 fogli. UI: ReportInserimenti.jsx in fondo alla pagina KPI Team (solo chi vede tutti).

## 2026-10-26 — Incentivi RS (modulo completo, in BOZZA solo admin) — TESTATO (iteration_34: 14/16 backend poi 2 fix verificati; frontend OK)
- Backend `backend/incentivi.py` (/api/incentivi/*): config versionata con log, provvigioni previste→confermate ("In pagamento" nel mese fattura), storni compensati mese successivo (fondo mai negativo), import foglio Google storico (dedupe, tot settembre 4485 = foglio), Carica gara EOLO (foto → gpt-5.4 vision → tabella soglie, verificato sul volantino ottobre), calcolo fondo/gettoni/classifica/premi/ex aequo, estratti conto negozi esterni e SRLS (trattenuta 15%, compensazioni, pagato), simulazione via override (nulla salvato), chiusura/riapertura mese, export Excel 5 fogli, entità per negozio con data (tasto cambia entità), /mio per partecipanti quando online.
- Frontend `pages/Incentivi.jsx` + `components/incentivi/*` (nav solo admin), `IncentiviMio` nei KPI (visibile solo se online e partecipante). Tasto "Vai online"/"Torna in bozza".
- Regole concordate: vedi `/app/memory/incentivi_rs_ragionamento.md`. Default: gettone 25 lordi, EOLO 50% fondo, premi 50/30/20, coef riparazioni 50%, fattore costo datore 1,45.
- Backlog: contratto/regolamento per i ragazzi; parametri fiscali da confermare con consulente; dati preview senza EOLO/riparazioni reali (in produzione si popolano).

## 2026-10-26 (bis) — Incentivi RS: regolamento PDF, storico foglio, WhatsApp lunedì, spese PDP — TESTATO (curl + PDF renderizzato + screenshot)
- GET /api/incentivi/regolamento.pdf (fpdf, 1 pagina, firme partecipanti) — tasto in tab Regole.
- Importate schede foglio: 2026-05 (1630) 06 (2333) 07 (2945) 08 (7220) 09 (3140) 10 (4485) = TOTALE foglio. Scheda = mese di liquidazione (gid 66717898 = ottobre). Config `persona_negozio` (Gravedona→Kevin) attribuisce righe foglio senza venditore.
- Cron `incentivi-classifica` lunedì 9:00 → POST /api/incentivi/cron/classifica (solo se online; barra fondo vs miglior mese ultimi 6); tasto "Invia classifica WhatsApp ora". Testato in dry-run (wa_log).
- PDP: `incentivi.spese_pdp()` in contabilita._pdp_calcolo → "Compensi EOLO negozi esterni (pagati)" nel centro ditta (Morbegno+Gravedona), "Compensi CambiaOra negozi esterni (pagati)" nel centro SRLS (Sondrio), solo quando spuntato pagato nel mese.

## 2026-10-26 (ter) — Incentivi: riparazioni reali, checklist Vai online, telefoni; PDP fatture non sdoppiate — TESTATO (curl + screenshot)
- Riparazioni in classifica: stati pronto/pronto_ritiro/consegnato, attribuite a `lavorato_da_id` (fallback operatore/created_by), margine = prezzo_finale/importo − costo_componente (o ricambi_usati). Verificato con record temporaneo Bruno.
- PDP: fatture scritte nelle chiusure NON sommate se per il mese esistono fatture AdE (sono le stesse) → settembre M+G da 28.443,52 a 26.466,52 (−1.977 = 2 fatture senza numero). Nota visibile in PuntoPareggio (`fatture_manuali.nota`).
- Telefoni utenti: Silvio 3519924497, Bruno 3519657558, Kevin 3404812263, Deborah 3492799464.
- Checklist Vai online (GET /incentivi/checklist, POST /online con mese_partenza/forza): partecipanti ≥2, regolamento generato dopo ultima modifica regole, telefoni, mese di partenza, soglie EOLO del mese. /mio blocca mesi prima della partenza. mese_partenza impostato 2026-11.

## 2026-10-26 (quater) — Firma digitale regolamento, confronto foglio↔PDP, fattura intercompany — TESTATO (curl + PDF + screenshot)
- Firma: POST /incentivi/firme/invia (link WhatsApp /firma-regolamento/{token} per partecipante, versione = config.updated_at), GET /incentivi/firme, public GET/POST /incentivi/public/firma-regolamento/{token}; pagina `pages/FirmaRegolamento.jsx` (regole + canvas). Firme nel PDF regolamento; checklist voce "firme". Test: Bruno firmato (preview, dry-run WA).
- Confronto foglio: `pdp_foglio_totali` salvato all'import fogli (entrate = corrispettivi+emesse, uscite = spese+ricevute); PDP risponde `foglio` con diff (banner in PuntoPareggio) e report/confronto riga "Entrate: foglio vs PDP" per ogni mese (ConfrontoNegozi). Settembre: PDP 26.466,52 vs foglio 23.904,52 (+2.562 = corrispettivi 10.717 vs 8.155).
- Intercompany: GET /incentivi/intercompany(.pdf)?mese= → contratti energia di negozi SRLS lavorati da personale ditta (operatore/created_by con store ditta o ruolo operatore) × energia_lavorazione. Tasto in tab Estratti conto.
- Soglie novembre: richiede la foto del volantino dall'utente (tab Gara EOLO).

## 2026-10-26 (quinquies) — Giorni corrispettivi nel banner, riepilogo fine mese, sollecito firme, soglie nov — TESTATO (curl, cron con secret, wa_log dry-run)
- BUG FIX `pdp_import.num()`: i float del gestionale venivano letti come formato italiano (160.0 → 1600): corretto; ora i giorni discordanti sono reali (settembre M+G: 23 giorni = esattamente +2.562 € diff).
- `pdp_foglio_totali.giorni_diff` salvato all'import; banner PuntoPareggio con dettaglio espandibile (giorno/negozio/diff; rosso = manca nel gestionale, grigio = solo gestionale).
- Cron `incentivi-riepilogo-mese` (1º del mese 8:00) → WA a 3792773557 con fondo/classifica/premi del mese chiuso + tasto manuale "Riepilogo mese ad amministrazione". Cron `incentivi-sollecito-firme` (10:00, dopo 3 gg, max 3). `_check_cron` condiviso.
- Soglie EOLO salvate 2026-10 (dal volantino) e copiate su 2026-11 (nota "copiata da ottobre"): checklist verde tranne firme. Gare pagate a 90 gg: le soglie di ottobre servono per i contratti di ottobre, liquidati a gennaio.

## 2026-10-26 (sexies) — Compila giorni rossi, storico soglie EOLO, premio squadra — TESTATO (curl + screenshot)
- POST /contabilita/pdp/allinea-foglio {centro_id, anno, mese}: compila i giorni presenti nel foglio e assenti nel gestionale (merce = totale RT, contanti +=), anche se esiste un doc con solo fatture; `giorni_diff` include store_id. Tasto nel banner PDP (admin). Test: 4 giorni Gravedona settembre compilati.
- GET /incentivi/soglie/storico + POST /incentivi/soglie/copia?da&a; SoglieInput.copiata_da. Tabella storico in tab Gara EOLO (originale/copiata/nessuna, EOLO n/€, gare €).
- Premio squadra: config `bonus_squadra_pct` (default 20): se fondo mese > miglior fondo dei 6 mesi precedenti → bonus = pct × min(eccedenza, quota azienda sull'eccedenza) diviso in parti uguali tra partecipanti con valore>0 (autofinanziato dalla quota azienda, mai dal fondo). In calcolo `bonus_squadra`, classifica `bonus_squadra`, costi `bonus_squadra_lordi`, regolamento §5. Test agosto override 50%: fondo 1.706 vs best 646 → bonus 530 a Kevin.
- Firme reali: inviare solo dopo publish e Vai online (richiesta utente).

## 2026-10-26 (septies) — Correzioni da verifica utente
- Energia: provvigione alla ditta = 25 € (SRLS incassa 50 da CambiaOra/ENEL): config energia_importo 25. ATTENZIONE aperta: gettone 25 lordi (costo ~36) > 25 provvigione → ogni contratto energia in perdita per la ditta; proposto gettone energia separato/ridotto (decisione utente).
- Intercompany SRLS→ditta: ora include anche i contratti dei negozi della ditta (25 €) oltre alle pratiche di Sondrio lavorate (25 €), con colonna motivo.
- Deborah assegnata al negozio Morbegno (store_ids) → classifica mostra Morbegno per Silvio/Bruno/Deborah. Silvio presente in classifica (4 partecipanti).
- Clienti: POST /clients/{id}/mark-unpaid + tasto "Rimetti non pagato" (ClientDetail) per annullare un pagato errato.

## 2026-10-26 (octies) — Gettone energia separato + collegamento Compensi↔Incentivi — TESTATO (curl)
- Config `gettone_energia_lordo` (default 10 €; EOLO resta 25). Classifica/costi usano gettoni per fonte; regolamento §2 aggiornato. Test: 1 EOLO 150 + 1 energia 25 → gettoni 35 €, fondo 56,88, risultato azienda +83.
- Collegamento Compensi: estratti conto usano `stores.trattenuta_pct` (sezione Compensi → Negozi) se impostata, altrimenti default incentivi; "In pagamento" mostra per ogni contratto energia se è "incassato" (stessa logica effective_pagato di Compensi) + tasto "Seleziona solo incassati".

## 2026-10-27 — Avviso "Pronto da ritirare" al cliente parte dal numero del negozio
- `invia_avviso_pronto` (server.py) usa la sessione WhatsApp del negozio (es. Morbegno 3286363327), non più quella del laboratorio. Avviso al negozio, privacy, recensione e promemoria restano invariati (laboratorio). Mappa invii aggiornata. Verificato via /api/whatsapp/mappa-invii.

## 2026-10-27 — Sezione "Riepilogo Lavorazioni" (energia ENEL+CambiaOra) — TESTATA (iteration_35: 11/11 backend + UI ok)
- Backend `/app/backend/lavorazioni.py`: /api/lavorazioni/riepilogo (3 colonne + contatori per negozio + verifica esito >30gg + agenda), presa-in-carico, reinserisci (annullato/problema_tecnico → da_quotare, contatore reinserimenti, log), agenda personale CRUD, accesso/addetti (settings.lavorazioni_cfg.addetti; admin sempre), cron /api/cron/riepilogo-lavorazioni 08:00 lun-sab (WhatsApp agli addetti con telefono).
- Nuovo stato lavorazione `annullato` (backend + constants.js). Clienti anonimizzati GDPR esclusi.
- Frontend: /lavorazioni (pages/RiepilogoLavorazioni.jsx + components/lavorazioni/*), nav "Riepilogo Lavorazioni" visibile solo ad admin e addetti. Deborah seedata come addetta.
- 2026-10-27 (bis): Nota rapida dalla colonna (POST /api/lavorazioni/{id}/nota → lavorazioni_log status "nota", ultima nota mostrata sulla pratica) + Storico settimanale pratiche chiuse per negozio/operatore (GET /api/lavorazioni/storico-settimanale?settimane=N). Testato via curl + screenshot.

## 2026-10-27 (ter) — "Da ricordare" + Auguri di compleanno — TESTATO (iteration_36 + fix verificati)
- Backend `/app/backend/ricordi.py`: ricordi per cliente (collezione client_ricordi, CRUD + /api/ricordi/preview per le liste), compleanni (data_nascita o estratta dal codice fiscale), cron /api/cron/auguri-compleanno 09:00 (WhatsApp dal numero del negozio, una volta l'anno per persona anche con più utenze, esclusi blacklist/senza telefono/anonimizzati), /api/ricordi/compleanni(+stato, invia-ora admin). Nuovo msg_compleanno per negozio (MSG_DEFAULTS + StoreMessaggiEditor). ClientInput.data_nascita.
- Frontend: RicordiBox nella scheda cliente, RicordiLine nelle liste Clienti/Riparazioni/Telefonia/Riepilogo Lavorazioni (evento ricordi-changed), CompleanniBox in Dashboard, campo data di nascita nel form cliente.
- 2026-10-28: Verifica "Pronto da ritirare": aggiunta `wa_sessione_negozio(store)` (server.py) — usa la sessione del negozio se connessa, altrimenti la sessione WhatsApp connessa il cui nome contiene il nome del negozio (es. "RS MORBEGNO" → 3286363327). Salvato `pronto_msg_session` sul servizio. Test e2e in preview ok (dry-run).
- 2026-10-28 (bis): Laboratorio (Bruno) invia SOLO l'avviso "pronta in laboratorio" ai negozi. Tutti i messaggi ai clienti (privacy, pronto, recensione, promemoria) partono dal negozio che ha inserito, Morbegno compreso (wa_session_servizio/wa_session_cliente → wa_sessione_negozio). Mappa invii aggiornata. Test e2e ok.

## 2026-10-28 (ter) — Integrazione Switcho (gruppo WhatsApp CambiaOra) — TESTATA (iteration_37: 11/11 backend + UI)
- Backend `/app/backend/switcho.py`: webhook POST /api/whatsapp/inbox (X-Webhook-Secret = WEBHOOK_CRON_SECRET, filtro gruppo/mittente, dedup message_id), POST /api/switcho/incolla (testo copiato dal gruppo), classificazione Jev (`jev.py`, typesafe-sdk, fallback regole) in annullata_ip/annullata_firma/conferma_link/documenti/verifica/altro, abbinamento cliente per cognome+nome tra pratiche CambiaOra ultimi 400 gg, fornitore da lista, azioni: lavorazione → annullato / in_attesa_ok / attesa_documenti + log "Switcho: …"; conferma_link → WhatsApp al cliente dal suo negozio (msg_conferma_link per negozio, max 1 ogni 20h). Segnalazioni (switcho_segnalazioni): abbina/categoria/chiudi/avvisa-cliente/rispondi (testo+allegati al gruppo dal numero Sondrio, richiede microservizio aggiornato), config (switcho_cfg) + snippet Baileys.
- Allegati cliente con `tipo` (bolletta/documento/altro) + select in ClientDetail.
- Frontend: SwitchoBox + SwitchoConfigDialog nel Riepilogo Lavorazioni.
- DA FARE lato Railway (utente): aggiungere lo snippet al microservizio (inoltro messaggi gruppo + invio a gruppi/allegati), impostare CRM_URL e CRM_WEBHOOK_SECRET, inserire l'ID gruppo nella config.
- 2026-10-28 (quater): Promemoria 48h Switcho (switcho.promemoria_conferma_link, cron /api/cron/switcho-48h 09:30 lun-sab → agenda addetti + WhatsApp, una volta per segnalazione); hint + conferma "salvare senza documenti?" nel form cliente CambiaOra; badge "senza documenti"/"N doc" nel Riepilogo Lavorazioni. Testati (script + screenshot).
- 2026-10-28 (quinquies): Switcho — tasto "Chiedi documenti al cliente" (POST /switcho/segnalazioni/{id}/richiedi-documenti, msg_bollette dal negozio del cliente) + chiusura automatica segnalazioni quando la pratica va a cambio_effettuato/rinnovato (switcho.chiudi_per_pratica da update_client). Testati via curl.
- 2026-10-28 (sexies): whatsapp-service/service.js aggiornato: inoltro messaggi gruppi a {CRM_URL}/api/whatsapp/inbox (env CRM_URL, CRM_WEBHOOK_SECRET), /send verso gruppi @g.us e con media base64, GET /groups. Backend GET /api/switcho/gruppi + tasto "Trova gruppi" nel dialogo config. Da fare utente: Save to GitHub → Railway variables → deploy.

## 2026-10-28 (septies) — Verifica contabilità ago-ott 2026 (iteration_38: 17/18 backend, UI ok) + fix
- Fix: spese cassa coincidenti (importo+ditta) con fattura AdE ricevuta escluse dal PDP (campo spese_cassa_in_fattura, mostrato in PuntoPareggio); voce fornitore manuale = fattura AdE non abbinata segnalata (possibili_doppi).
- Fix: storico Sondrio leggeva la colonna "2026" (totali aziendali) del foglio gid=0 → ora modo "colonna:sondrio corr" (anno corrente); docs 2026 Sondrio ricreati (gen-lug 565…1600).
- Fix: race condition (request id) in Corrispettivi/PuntoPareggio/IvaDashboard/ReportAnnuale; log "Email undefined" in Impostazioni.
- Anomalie dati da sistemare dall'utente: ottobre M+G senza corrispettivi nel gestionale (34 giorni rossi, foglio 8.904,90); Phoneclik 689 manuale = DISTRO' 689 AdE (agosto); 2 fatture in chiusura sett. (1.107 Gravedona 28/09, 870 Morbegno 07/09) senza AdE; Sondrio senza spese fisse/fatture AdE nel PDP; Sondrio non ha un foglio Google proprio (foglio totali = zeri).

## 2026-10-28 (octies) — Contabilità: ottobre compilato, spese fisse Sondrio, alias fornitori, Fatture estere
- Ottobre M+G: 34 giorni compilati dal foglio (21 Morbegno, 13 Gravedona) → entrate 19.403, risultato -4.586.
- PDP Sondrio: ott. Affitti 505, Utenze 300, Stipendi 0, "Compenso amministratore" 0; nov. Affitti 518,13 (dicembre eredita).
- Alias fornitori (settings.fornitori_alias): GET/PUT /api/contabilita/alias-fornitori; usato in _ricevute_per_fornitore e nel dedup spese cassa; tasto "È la stessa ditta: collega" nei possibili doppi del PDP.
- Fatture estere `/app/backend/estere.py` (collezione fatture_estere): tipi ue_rc/ebay (reverse charge 22% integrata, saldo 0) ed extra_ue (IVA dogana); CRUD /api/estere, /fattura/{id}, /fattura/{id}/inviata, riepilogo-commercialista (testo), config telefono (settings.estere_cfg = 3478190825). Nel PDP voce "Fatture estere (reverse charge / dogana)". Cron promemoria-estere giorno 1, 10, 28 (08:30) → WhatsApp all'amministratore. Tab "Fatture estere" (admin) in Contabilità. Testato via curl + screenshot.
- Backlog: estratti conto bancari (5 conti: ditta Intesa POS, Intesa 2, myPOS, Nexi; SRLS Intesa, Nexi) con riconciliazione POS senza doppioni e report mensile commercialisti; scadenzario F24; cassa reale vs teorica; magazzino valorizzato; accantonamenti; chiusura mese con checklist; export formato commercialista.

## 2026-10-28 (nonies) — Banche & commercialisti + allegati estere — TESTATO (iteration_39 + fix verificati)
- `/app/backend/banche.py`: 6 conti fissi (CONTI_DEFAULT: ditta Intesa POS/Intesa 2/myPOS/Nexi; SRLS Intesa/Nexi), upload CSV/XLSX con riconoscimento automatico colonne (data, importo o dare/avere, descrizione), dedup hash per movimento (contro caricamenti precedenti; ripetizioni nello stesso file conservate), estratto_id per eliminazione sicura; GET /banche/riconciliazione?entita=ditta|srls: POS chiusure vs transazioni POS vs accrediti banca per giorno (ok True/False/None), uscite banca ↔ fatture AdE ricevute; movimenti; DELETE estratti/{id}.
- `/app/backend/report_commercialista.py`: report mensile HTML per centro (PDP, AdE, fatture senza AdE, estere, riconciliazione POS, avvisi), anteprima, invio email (send_email), config destinatari per centro + invio_automatico (settings.commercialisti_cfg), validazione email; cron /api/cron/report-commercialisti 1° del mese 08:00; log in contabilita_invii.
- Estere: upload/download/rimozione allegato (object storage path estere/{id}/…), elimina fattura rimuove l'oggetto.
- Frontend: tab "Banche & commercialisti" (Banche.jsx), colonna Allegato in FattureEstere.
- NOTA: il parser estratti è generico; con i file reali Intesa/Nexi/myPOS potrebbe servire un aggiustamento colonne. Email commercialisti: da inserire dall'utente.
- 2026-10-28 (bis): parser PDF myPOS (Payment +, Fee −, Request money saltato) — settembre 769,10/12,28 ok. Riconciliazione mostra "di cui myPOS" per giorno/totale: le chiusure POS NON includono myPOS (diff = esattamente myPOS) → chiedere all'utente come registrano myPOS. 29/09 chiusure 3.002 vs 302 da verificare.
- Scadenze affitto mensili inserite (giorno 5): Morbegno 700, Gravedona 600 (centro morbegno+gravedona), Sondrio 518,13, dal 11/2026.
- `chiusura_mese.py` + `ChiusuraMese.jsx` (tab admin "Chiusura mese"): 7 voci (corrispettivi giorni mancanti no domenica, fatture AdE, estratti per conto via estratti_caricati, riconciliazione POS, estere inviate, scadenze pagate, report commercialista inviato – opzionale a mese in corso); "Vai →" porta alla tab giusta.
- 2026-10-28 (ter): corretta chiusura Morbegno 29/09 POS 2980→280 (totale/incassato 530; backup in corrispettivi_storico). myPOS = POS DHL (flag `dhl` nel conto): escluso dal confronto chiusure; parser salva anche "trasferimento a DHL" (−); riconciliazione restituisce blocco `dhl` {incassato, trasferito_dhl, commissioni, saldo deve essere 0} mostrato in Banche. Settembre: 21/25 giorni ok; restano 02 (−15), 03 (+159), 12 (+15 senza chiusura), 24 (+30).
- 2026-10-28 (quater): `POST /estere/leggi-pdf` (gpt-5.4 via emergentintegrations, testo pymupdf o immagine pagina) → anteprima campi + attachment pending agganciato al salvataggio (`attachment_id`). Banche: `fatture_pagamenti` (contanti/carta/altro, link spesa_cassa) — riconciliazione suggerisce spesa contanti con stesso importo, pulsanti "Conferma contanti/Carta", annulla; report commercialista ha sezioni "pagate fuori banca" e "senza pagamento individuato".
- 2026-10-28 (quinquies): riconciliazione fatture cerca il pagamento anche nei 2 mesi successivi (movimenti che coincidono con fatture del proprio mese restano riservati; flag `mese_dopo`); indizio banca per nome fornitore (importo diverso); suggerimento contanti approssimato (±1 €, fornitore nel motivo). Pagamento "altro" con nota libera. Cron: il 2 del mese (dentro scadenze-fiscali 08:00) WhatsApp admin con voci rosse chiusura mese precedente (`chiusura_mese.promemoria_mese_precedente`, log key chiusura-promemoria-YYYY-MM). Settembre: Station One 634,40 confermata contanti; restano 11 da classificare dall'utente.
- 2026-10-29: Switcho inbox — causa probabile mancato avviso: WhatsApp manda i membri dei gruppi come LID (…@lid) → il controllo "mittente" scartava tutto in silenzio. Fix: service.js invia sender_pn (participantPn/participantAlt), sender_is_lid, push_name; backend accetta tutti i membri se gruppo_jid è configurato, altrimenti verifica il numero; ogni messaggio (ok o ignorato con motivo) finisce in `switcho_inbox_log` e si vede nel dialog Impostazioni Switcho ("Diagnostica ricezione", GET /switcho/inbox-log). Richiede redeploy del microservizio su Railway + impostare l'ID gruppo.
- 2026-10-29 (bis): filtro "solo richieste Switcho": service.js risolve LID→numero (lidMapping.getPNForLID) e scarta i messaggi dei nostri negozi (numeri/LID delle sessioni collegate); backend: cfg `ignora_mittenti` (numeri/LID/nomi), scarta "mittente nostro" e "mittente non Switcho" quando il numero è noto; LID non risolto accettato solo se gruppo configurato. UI: campo "Da ignorare" + tasto Ignora nella diagnostica. Test: 5 casi ok.
- 2026-10-29 (ter): risposta automatica nel gruppo Switcho dal numero Sondrio (`_risposta_automatica`, cfg `auto_risposta_gruppo` default on): testi per conferma_link/documenti/annullata/verifica, solo se cliente riconosciuto; esito in inbox_log e segnalazione.risposta (da="automatica").
- 2026-10-29 (quater): documenti automatici al gruppo (`_media_documenti`, cfg `auto_documenti_gruppo`): se categoria=documenti e cliente ha allegati, risposta con allegati (max 10) e segnalazione chiusa automaticamente. `avviso_silenzio` (cfg `avviso_silenzio`): cron switcho-48h 9:30 lun-sab, WhatsApp admin se nessun inbox_log dall'ultimo giorno lavorativo (lunedì guarda sabato), una volta al giorno (scadenze_alert_log key switcho-silenzio-YYYY-MM-DD).
- 2026-10-29 (quinquies): `_media_documenti` allega solo bolletta + documento più recenti (fallback 2 file più recenti). Riepilogo lavorazioni: campo `risposta_switcho` (ultima risposta per pratica) → badge verde "risposto a Switcho gg/mm · N allegati" in ColonnaPratiche.
- 2026-10-29 (sexies): ClientForm nuova pratica CambiaOra (non enel, non nuova utenza): salvataggio bloccato senza file tipo "bolletta" E "documento" (admin può confermare e salvare comunque). DocumentiPicker `conTipo`: select tipo per file (bolletta/documento/altro) con auto-riconoscimento dal nome; uploadDocumenti manda `tipo`. Controllo solo frontend (upload avviene dopo la creazione).
- 2026-10-29 (septies): clienti vecchi non bloccati. Nuovi endpoint: PATCH /attachments/{id}/tipo, GET /clients/{id}/documenti-stato (ha_bolletta/ha_documento/giorni_ultima_bolletta/bolletta_vecchia>180gg), POST /clients/{id}/richiedi-documenti (WA msg_bollette dal negozio). ClientDetail: select tipo su ogni allegato, riquadro "Documenti mancanti"/"Carica le bollette più recenti" + tasto "Recupera documenti". ClientForm in modifica: consiglio non bloccante bollette recenti.
- 2026-10-29 (octies): `documenti_auto.py`: classificazione allegati (regole testo pymupdf → fallback gpt-5.4 anche su immagine) con POST /clients/{id}/attachments/classifica (tasto in scheda), POST /attachments/classifica-batch (admin) e lotto notturno (60) nel cron auguri-compleanno 9:00; marca tipo_auto per non riclassificare. `promemoria_bollette_rinnovo`: stesso cron, clienti CambiaOra con scadenza tra 28-31 gg → WA msg_bollette dal negozio, flag `bollette_rinnovo_scadenza` (una volta per scadenza). Test preview in dry-run (wa_dry_run) — nessun invio reale.
- 2026-10-29 (nonies): service.js scarica media (foto/PDF) delle chat private (downloadMediaMessage) → POST /api/whatsapp/inbox-media; backend (switcho.py) abbina cliente per telefono (ultime 9 cifre, preferenza negozio della sessione), salva attachment origine=whatsapp, classifica (bolletta/documento/altro), dedup per message_id, log in whatsapp_media_log (GET /whatsapp/media-log). Report documenti: GET /lavorazioni/documenti-report + DocumentiReport.jsx nel Riepilogo (barre per negozio, elenco mancanti cliccabili). Richiede redeploy Railway.
- 2026-10-29 (decies): grazie automatico dal negozio al cliente dopo media ricevuto (`_grazie_cliente`, testi per bolletta/documento/altro, max 1 ogni 10 min per cliente, cfg `grazie_documenti`). GET /lavorazioni/numeri-doppi: numeri condivisi (ultime 9 cifre) con flag stessa_persona (stesso nome o CF); NumeriDoppi.jsx nel Riepilogo mostra solo persone diverse.
- 2026-10-29 (undecies): annullamento Switcho → client `urgente`/`urgente_motivo` (reset al reinserimento), riepilogo ordina urgenti primi, badge rosso "Rilavorazione urgente". Numero condiviso: inbox-media legge il PDF (POD/PDR/CF, poi cognome) e sceglie la scheda (`scelta_cliente` nel log). POST /clients/{id}/unisci (admin): sposta attachments/servizi/log/wa/segnalazioni/agenda/ritiri/vendite/ricordi, riempie campi vuoti, telefono sorgente → telefoni_extra, sorgente marcata unita_in + anonimizzato_at. UnisciSchedeDialog in ClientDetail. Test e2e ok.
- 2026-10-29: DIAGNOSI PROD: il servizio Railway (WA_SERVICE_URL …up.railway.app) risponde 502 dall'edge Railway → app non in esecuzione dopo il redeploy manuale dell'utente; service.js nuovo avviato in locale funziona (QR ok). Nessun webhook arriva in prod. Aggiunto tasto "Scarica service.js" in Impostazioni Switcho. Azione utente: Railway Deployments → logs / rollback al deploy precedente.
- 2026-10-29 (ultimo): /switcho/snippet ora restituisce service.js COMPLETO + tasto "Scarica service.js" (il frammento precedente incollato come intero file aveva fatto crashare Railway → 502, numeri scollegati). Railway verificato tornato UP con tutte le sessioni connesse. Nuovi: GET /whatsapp/falliti?ore, POST /whatsapp/reinvia-falliti (admin, dedup stesso phone+testo, marca retried_at); banner rosso in pagina WhatsApp "N messaggi non consegnati → Reinvia ora". Test preview: 4 falliti → 3 reinviati (1 duplicato saltato).
- 2026-10-29: VenditaForm in modifica: stato (Ordinato / In attesa di ritiro / Ritirato) e Pagato/Da pagare sempre modificabili; al salvataggio PATCH + POST /vendite/{id}/stato se cambiati. `reinvio_automatico_falliti` nel whatsapp_queue_loop ogni 5 min: WA falliti per servizio giù/sessione non connessa (24h, max 3 tentativi, dedup) rispediti quando /status risponde e la sessione è connessa.


## 2026-10-30 – Magazzino: movimento a quantità libera
- I tasti +/− nel Magazzino aprono una finestra "Carica/Scarica pezzi" con quantità libera, anteprima nuova giacenza e toast di conferma (prima solo ±1 senza feedback).
- Utente negozio: tasti disabilitati sugli articoli di altri negozi (prima errore generico "Articolo non trovato").
- WhatsApp: servizio Railway OK, /groups 200; Sondalo (sessione sparita, reimpostata) e Ipro con QR pronto da scansionare. Gruppo Switcho trovato: "Switcho <> RS Riparazioni" 120363328635036300@g.us – da salvare in Impostazioni Switcho in produzione. Test ricezione simulato OK in preview (dry run).

## 2026-10-30 – Fix doppi invii Switcho
- Causa: lo stesso messaggio del gruppo Switcho arriva a OGNI nostro numero presente nel gruppo (Sondrio, Tirano, Gravedona, Morbegno…); ogni sessione inoltrava il webhook in parallelo e il controllo "già ricevuto" (find_one+insert) non era atomico → 2-3 segnalazioni, 2-3 avvisi al cliente, 2 risposte nel gruppo.
- Fix backend: indice unico su switcho_messaggi.id + insert_one con DuplicateKeyError (pulizia duplicati all'avvio). Test: 3 webhook paralleli → 1 messaggio, 1 invio.
- Fix service.js (Railway, da ricaricare): cache 30 min dei message id già inoltrati → un solo webhook per messaggio (anche media).

## 2026-10-30 – QR WhatsApp che non compaiono (ENEL Deborah, Sondalo, Ipro)
- Causa: dopo uno scollegamento (loggedOut) il servizio teneva le credenziali scadute e non rigenerava il QR; la sessione restava "muta" (né connessa né QR).
- Fix service.js (Railway, da ricaricare): su loggedOut cancella le credenziali e riparte col QR; watchdog 60 s → reset automatico se né QR né connessione.
- Fix backend: GET /whatsapp/qr reimposta da solo la sessione muta (max 1 volta/2 min) → QR compare anche col servizio vecchio.
- Verificato: enel-deborah, Sondalo, Ipro ora espongono il QR.

## 2026-10-30 – Contabilità riorganizzata + automazioni (test iteration_40 + fix)
- 4 schede: Cassa & Corrispettivi · Banche & Fatture (admin) · Scadenze & Chiusura (scadenzario/chiusura/IVA) · Analisi (PdP/fiscale/report/impostazioni). MAPPA_TAB mantiene i link "Vai" vecchi.
- Riquadro "Cose da sistemare" (GET /contabilita/da-sistemare, backend da_sistemare.py): corrispettivi mancanti, differenze AdE, AdE assente, file AdE non caricato, ammanco/da versare, scadenze scadute, estere da inviare, estratti mancanti (admin). Testi in italiano semplice, ordinati per urgenza; "Vai" apre il giorno o scorre alla sezione.
- Modifica inline: spese cassa (PUT /contabilita/spese/{id}, storico + updated_by), versati-dopo (PUT …/versati-dopo/{vid}), fatture estere (form precompilato, PUT validato).
- Spese fisse mensili (automazioni_contabilita.py): CRUD /contabilita/spese-ricorrenti, generazione idempotente per mese (ricorrente_mese), badge "automatica".
- Automazioni: import AdE → controllo differenze + WhatsApp al negozio (1/giorno); upload estratto banca → fatture abbinate/non trovate + WhatsApp amministrazione (1/giorno); cron 1° del mese 8:00 /cron/promemoria-ade (promemoria scarico AdE + genera ricorrenti).
- Fix: riporto automatico mese dopo ora usa contanti normalizzati (incluse fatture in contanti) → Morbegno set 110,60 = riporto ott 110,60.

## 2026-10-30 – Giorno chiuso, affitti fissi, riepilogo lunedì
- "Negozio chiuso" nel dialog del giorno (POST/DELETE /contabilita/corrispettivi/{store}/{data}/chiuso, coll. giorni_chiusi): il giorno non compare tra le cose da sistemare né nella chiusura mese; domeniche già escluse.
- CORRETTO: gli affitti NON sono spese di cassa. seed_affitti() rimuove la spesa fissa di cassa creata per errore e inserisce 'spese_fisse|Affitti' = 1300 (Morbegno 700 + Gravedona 600) nel Punto di pareggio del centro morbegno+gravedona per il mese corrente se vuoto (anche il 1° del mese via cron). Pagamento reale: Scadenzario affitti (già con avviso WhatsApp).
- Cron lunedì 8:00 /cron/riepilogo-da-sistemare → WhatsApp amministrazione con conteggio per negozio (mese corrente + precedente).

## 2026-10-30 – Affitti pagati dal conto: abbinamento automatico + spese fisse PdP
- Scadenze: campo `beneficiario` (nome sul bonifico) + PUT /scadenzario/voce/{sid} (modifica voce/importo/data/beneficiario, anche ricorrenti). Seed idempotente: Affitto Gravedona→Savina Caminada, Morbegno→Boffini Franca, Sondrio→Egidio Libera.
- Dopo ogni estratto banca: scadenzario.abbina_movimenti_banca(entita, dal, al) → uscita con nome beneficiario e importo ±2% nel periodo (−20/+25 gg) segna pagata (pagate.{mese} + pagate_banca con movimento_id, mai riuso dello stesso movimento). Test: 1 abbinata, seconda esecuzione 0, altre scadenze non toccate.
- PdP: settings pdp_fisse_auto (GET/PUT /contabilita/pdp-fisse-auto) con editor "Spese fisse pagate dal conto corrente" in Punto di pareggio; compila le voci vuote il 1° del mese e al salvataggio. Default Affitti 1300 per morbegno+gravedona.

## 2026-10-30 – Import AdE: totale = imponibile vendite + imposta vendite
- "Ammontare delle vendite" comprende anche scontrini annullati (es. 29/10 −18,20) → non più usato come totale; colonna letta solo a scopo informativo. Totale = imponibile + imposta se presenti, altrimenti colonna Totale.
- Va ricaricato il file AdE del mese per aggiornare i totali già importati.

## 2026-10-30 – Annulli AdE visibili
- confronto_ade restituisce tot_annulli, giorni_annulli e per riga ade_annulli (= ammontare − totale). UI: riquadro "Scontrini annullati nel mese" nel Confronto AdE, "⊘ importo" nella colonna AdE del giorno, "annullati" nella lista differenze. Test: 29/10 140,20 vs 122,00 → annulli 18,20.

## 2026-10-30 – Falsi errori AdE Sondrio (es. 1/10: 81,97+18,03=100)
- Causa: righe AdE importate prima della correzione avevano totale = "Ammontare delle vendite" (annulli inclusi). Fix: ricalcola_totali_importati() all'avvio (idempotente) riallinea totale = imponibile+imposta e conserva l'ammontare per mostrare gli annulli. Test: 118,20 → 100,00; seconda esecuzione 0; confronto senza differenze.
- Lista differenze mostra ora "(imponibile X + imposta Y · n chiusure da k registratori)" per capire subito la causa.

## 2026-10-30 – Doppie chiusure AdE (5/10, 12/10)
- Import: _unisci_doppie_chiusure → per (matricola, data) si tiene solo la riga col totale (quella a 0 è una doppia chiusura). Risposta import: doppie_chiusure_unificate.
- Startup: ricalcola_totali_importati rimuove anche le righe a 0 già salvate quando esiste una riga col totale per lo stesso negozio/giorno.

## 2026-10-30 – Telefonia: avviso scadenza a 7 giorni
- VINCOLO_PREAVVISO_GIORNI 30 → 7 (server.py): WhatsApp scadenza vincolo / offerta annuale parte 7 giorni prima; testo in Telefonia.jsx aggiornato. Il preavviso energia (60 gg) non cambia.

## 2026-10-30 – Verifica su file AdE reale Sondrio (corr so (1).csv)
- Struttura: 'Id invio';'Matricola' (con apici);Data rilevazione;Data trasmissione;Ammontare delle vendite (totale in euro);Imponibile vendite (totale in euro);Imposta vendite (totale in euro);inattività da/a.
- CAUSA dei falsi errori: l'alias "totale" agganciava la colonna "Ammontare … (totale in euro)" → totale = ammontare (es. 1/10 81,97 invece di 100). Ora totale = imponibile + imposta (tutti i 23 giorni corretti: 1/10=100, 5/10=670, 12/10=95, 28/10=420, 29/10=217,20).
- Righe a 0 (inattività / doppie chiusure, 22/10 tre righe) unificate. Matricola salvata senza apici (migrazione anche su rt_matricole).
- Annulli (netto) = ammontare − imponibile: 29/10 → 14,92 (= 18,20 lordo).

## 2026-10-30 – Confronto AdE senza falsi rossi + inattività automatica
- Confronto AdE = riparazioni + merce (art. 74 ricariche escluse: non passano dall'RT); tooltip e lista differenze mostrano "+ ricariche X non in AdE".
- Scontrino annullato: se differenza == annulli netto × 1,22 (±0,05) → ✓ "(annullo 18,20)" (campo ade_annullo_spiega), non rosso.
- Periodi di inattività del file AdE → giorni_chiusi automatici "inattività registratore (AdE)" (se nessun corrispettivo, domeniche escluse); risposta import giorni_chiusi_auto.
- Test con file reale + inserimenti 5/10 (670+50 ric.), 29/10 (235,40): entrambi ✓; 4 giorni inattività chiusi.
- NB produzione: i giorni a doppia chiusura (5,12,14,21,28/10) hanno in DB la riga a 0 (sovrascritta dal vecchio import) → serve ricaricare il file una volta dopo il deploy.

## 2026-10-30 – RCA produzione Sondrio ottobre (deployer, sola lettura)
- Build nuovo ONLINE, migrazione già applicata: totale = imp+imposta ovunque, matricola senza apici, 1 riga/giorno. I rossi residui sono: (A) 5/12/14/21/28-10 con riga AdE a 0 salvata dal vecchio import (il valore vero non è recuperabile dal DB → serve ricaricare il file); (B) 15/17/26-10 la differenza era esattamente art74 ⇒ le ricariche PASSANO dal registratore → ripristinato confronto su riparazioni+merce+art74 (annullata l'esclusione art74). 29/10 → annullo 18,20 tollerato.
- rt_matricole non aveva Sondrio: ora l'import con negozio scelto salva da solo la matricola→negozio.

## 2026-10-30 – KPI voci dinamiche + tolleranza AdE
- KPI: voci_tutte() = voci fisse + "Lavorazioni per <negozio>" per ogni negozio (auto, escl. Gravedona=Kevin) + voci custom (settings kpi_voci_custom; POST/DELETE /kpi/voci, admin, tasto "Aggiungi voce" in pagina KPI).
- Confronto AdE: differenze < 0,10 € = arrotondamento AdE → verde; "nessuna chiusura AdE quel giorno" = informativo (basso), non errore. Residui settembre (preview): Morbegno 04/09 +80, 09/09 +25, 17/09 +9; Gravedona 17/09 +250, 19/09 −30 = differenze reali (ricariche/ventilazione).

## 2026-10-30 – Riporto non versato a catena (bug fix, testato iteration_41)
- Causa: il riporto automatico non veniva salvato, quindi il mese successivo leggeva solo contanti−spese−versati del mese prima (senza il SUO riporto) e i mesi vuoti azzeravano tutto.
- Fix: _riporto_mese(store, anno, mese) ricorsivo = da_versare del mese precedente; riporto manuale/foglio vince; mesi vuoti lasciano passare; stop solo se non c'è mai stato nulla (corrispettivi, riporti, spese). Ammanco (negativo) non si riporta (0).
- Verificato: Gravedona ago→dic catena corretta; Morbegno set 833 manuale → ott 110,60 → nov 5970,50; Sondrio 8,90 passa su nov/dic.

## 2026-10-30 – Ricariche su scontrino con IVA 0 (confermato utente)
- Confronto AdE resta sul totale (rip+merce+art74 vs imponibile+imposta). Nella lista differenze aggiunto lo spacchettamento: 'con IVA' (imposta/0,22×1,22) vs rip+merce, 'esenti/ricariche' vs art74, con la parte sbagliata in rosso. Settembre Morbegno: 04 → rip+merce 360 vs 280; 09 → ricariche 95 vs 70; 17 → 69 vs 60.

## 2026-10-30 – Confronto AdE sui corrispettivi DISMESSO (richiesta utente: troppe variabili)
- Rimossi da Cassa & Corrispettivi: riquadro Confronto AdE, colonna AdE, voci AdE in 'Cose da sistemare', avviso WhatsApp differenze, promemoria 1° mese (cron disabilitato; genera comunque spese ricorrenti/fisse PdP). _mese_dati non calcola più confronto_ade.
- Resta l'import RT in IVA (IvaDashboard) perché serve al calcolo IVA corrispettivi, non al confronto.

## 2026-10-30 – Contabilità semplificata A+B+C+D (test iteration_42 ok)
- A) Cassa: 4 KPI (Incassato, Contanti, POS, Da versare); Cose da sistemare solo giorni mancanti/ammanco/non versato (rimossi scadenze/estere/estratti).
- B) Banche: bottone "Non dovuta" (modo non_dovuta) accanto a Contanti/Carta; sotto-menu "Banca: estratti, fatture e scadenze" / Fatture estere.
- C) Tab "Scadenze, Chiusura & IVA": Scadenzario + Chiusura mese + <details> Dettaglio IVA (IvaDashboard compatto) in un'unica pagina.
- D) Analisi: Punto di pareggio / Report fatturato / Altro (Invii e impostazioni, Pianificazione fiscale). MAPPA_TAB aggiornata.

## 2026-11-05 — Dashboard
- Rimosso il riquadro "Magazzino sotto scorta" dalla Dashboard (resta visibile solo in Magazzino). Il conteggio avvisi non include più i sottoscorta.

## 2026-11-05 — Riparazioni
- Pagina Riparazioni divisa in 3 sezioni (pill in alto): Da lavorare (default, tutti gli stati tranne consegnato/non_riparabile), Consegnati (storico completo), Non riparabili. Filtro stato limitato alla sezione. Solo frontend (Riparazioni.jsx), nessuna modifica dati.

## 2026-11-05 — Seguici sui social (7 giorni dopo)
- Nuovo modulo backend/social_followup.py + pannello SocialFollowupPanel.jsx in Gestione Negozi (admin). Cron social-followup 10:00 lun-sab.
- CambiaOra (clienti energia non Enel, data_contratto <= oggi-7) dal numero CambiaOra; RS (riparazioni consegnate, SIM/internet/fisso, accessori/vendite, ritiri, Enel) dal numero del negozio. N al giorno per marchio (default 5, max 10), dai piu vecchi, una sola volta per numero di telefono (db.social_followup_log). Esclusi no_recensioni/anonimizzati.
- Parte SPENTO: si accende dallo switch nel pannello. Testi modificabili, tasto Invia ora. Test: dry-run con 5 invii simulati, coda scalata correttamente; nessun WhatsApp reale inviato.
- Risposte social: service.js inoltra i testi privati a POST /api/whatsapp/inbox-text (secret); il backend li salva in db.social_risposte solo se il numero ha ricevuto un messaggio social negli ultimi 30 gg. Dashboard: pannello RisposteSocial.jsx (link wa.me + Gestita). Negozi vedono solo le risposte arrivate sulla loro sessione. NOTA: richiede aggiornamento di service.js su Railway.

## 2026-11-05 — Report ritiri commercialista
- Email commercialista ritiri impostate automaticamente all avvio se vuote (report_ritiri.seed_email_commercialista): Morbegno+Gravedona -> info@paghesas.it, Sondrio -> marisa@ncservizi.it (modificabili in Gestione Negozi).
- Nuovo POST /api/ritiri/report-mensile/invia-tutti {anno,mese,rinvia} + tasto "Invia a tutti i negozi" nel dialog Report commercialista (Ritiri). Salta negozi senza ritiri e mesi gia inviati.
- Invio reale di settembre/ottobre da fare in PRODUZIONE dal gestionale (preview non ha i dati di ottobre).
- Report ritiri automatico del 1° del mese: copia a rsriparazioni@gmail.com (COPIA_REPORT_AUTOMATICO in report_ritiri.py).

## 2026-11-08 — Conto economico (nuovo, sostituisce Punto di pareggio in Analisi)
- backend/margine.py: GET /api/margine/conto-economico?entita=ditta|srls&anno&mese; PUT /api/margine/regola-banca {entita,chiave,categoria}; PUT /api/margine/regola-fornitore {centro_id,chiave,categoria}; GET /api/margine/categorie. Collezioni: banca_regole, fornitori_regole.
- Regola: ogni euro una sola fonte. Entrate = scontrini (corrispettivi) + fatture emesse AdE. Merce = fatture ricevute categoria merce (+estere). Costi fissi = banca (affitto/tasse/stipendi/commissioni/altro) + fatture utenze/servizi + spese cassa senza fattura. Esclusi: uscite banca che pagano una fattura AdE (riconciliazione), spese cassa collegate a fattura, giroconti/POS, passante, fatture non_dovute. Auto: affitti da beneficiari scadenze_f24, F24/delega, stipendi, commissioni, giroconti.
- Per negozio (ditta): entrate esatte, costi ripartiti in quota scontrini.
- Frontend: ContoEconomico.jsx (Analisi → Conto economico, admin), FattureAde spostato in Banche & Fatture (Banche.jsx). PuntoPareggio.jsx non piu usato nella UI (backend pdp resta per report commercialista).
- Premi/incentivi NON toccati (richiesta utente).
- 2026-11-08: Spesa cassa con fattura: GET /api/contabilita/spese/fatture-aperte?store_id&anno&mese (fatture ricevute del mese e precedente non pagate ne in banca); POST/PUT spese accettano fattura_id -> fatture_pagamenti (modo contanti, spesa_cassa_id); DELETE spesa rimuove il collegamento. UI SpeseCassa: select "Paga una fattura AdE?" + badge "fattura ✓".
- Confronto mesi: GET /api/margine/confronto?entita&anno&mese&n=3 → tabella "Andamento ultimi 3 mesi" nel Conto economico.
- 2026-11-08: Switcho: ID gruppo pulito automaticamente (pulisci_jid_gruppo in switcho.py: toglie +/spazi, aggiunge @g.us) in lettura cfg e salvataggio; service.js /send pulisce il jid gruppo. Causa invii falliti al gruppo: ID salvato con "+" iniziale.
- 2026-11-08: Switcho documenti: i documenti valgono per tutte le schede della stessa persona (stesso CF o telefono, _client_ids_persona); fallback per nome file (bolletta/fattura/fornitore → bolletta; carta/identit/document/patente → documento) se il tipo non e impostato.
- 2026-11-08: Switcho invio allegati: causa "Invio fallito" = express.json limite 100KB nel microservizio → service.js ora limit 40mb (RICHIEDE AGGIORNAMENTO service.js SU RAILWAY). Errori HTTP 413/404 ora spiegati nel log. Allegati cliente: /clients/{id}/attachments mostra anche quelli delle altre schede della stessa persona (campo da_scheda, badge in ClientDetail).
- 2026-11-08: Switcho rispondi manuale: allegati delle altre schede della stessa persona ora ammessi (prima scartati in silenzio → messaggio senza allegati); errore esplicito se nessun allegato inviabile; motivi scartati registrati nelle azioni. Test microservizio: PDF+JPG inviati con successo al numero amministrazione.
- 2026-11-11: Voce menu "Switcho" (nav-switcho → /lavorazioni#switcho) che scorre al riquadro Switcho in Riepilogo Lavorazioni.
- 2026-11-12: Avvisi automatici (cron riparazioni-ferme 8:30): ogni avviso gira isolato (_esegui_isolato) con esito in cron_log run:<nome>; un errore non blocca piu i successivi (prima rinnovo/bollette potevano saltare). GET /api/avvisi/stato (admin) + pannello AvvisiStato in Dashboard (ultimo giro per tipo, errori, in attesa, flag dry-run).
- 2026-11-12: Testi WhatsApp per negozio: aggiunti 11 modelli modificabili (ricambio arrivato, disponibile, vendita ordinato/arrivato, ordine arrivato, sollecito ritiro, firma bolla ritiro, grazie bolletta/documento/altro) in MSG_DEFAULTS + StoreUpdate + StoreMessaggiEditor; i moduli vendite/vendite_ordine/firma_ritiro/switcho usano store_msg. Totale 21 modelli.
- 2026-11-12: Fix editor testi: MSG_KEYS ora derivato da CAMPI (StoreMessaggiEditor) e usato in Negozi.jsx → i 21 modelli compaiono e si salvano/ricaricano (test iteration_44 ok).
- 2026-11-12: Fix avvisi scadenze: in modalita test non si segna piu "inviato" (wa_send ritorna dry_run=True); except Exception per cliente; compute_dates tollera data_contratto malformata; POST /api/avvisi/ripristina-test + bottone in Dashboard "Riabilita avvisi fatti in modalita test". Test iteration_45/46.
- 2026-11-12: Incentivi: partecipanti base (Kevin, Deborah, Silvio, Bruno) aggiunti automaticamente appena esistono come utenti (get_config); rimozione esplicita rispettata via partecipanti_rimossi. Regole invariate (gettoni 25/10, fondo 50% EOLO, premi 50/30/20, coef 100/100/50, SIM 5/10, fisso 20, bonus squadra 20%).
- 2026-11-12: Incentivi: premi_pct default e migrazione una tantum a [40,30,20,10] (flag premi_pct_v2, log in incentivi_config_log).
- 2026-11-12: Incentivi: partecipanti base riconosciuti per primo nome (_utenti_base), selettore Regole mostra tutti gli utenti attivi; partecipanti_rimossi accumulato tra salvataggi. Test iteration_47/48.
- 2026-11-13: Incentivi: tasto unico "Carica foglio EOLO di <mese>" (IncentiviInPagamento) → POST /incentivi/import-foglio senza gid: il backend trova il tab del mese per nome italiano (_schede_mese: maggio..novembre) nel foglio 1bYRn…; anteprima per negozio + Conferma. Foglio EOLO non ha anno nei tab: si assume il mese richiesto.
- 2026-11-13: Incentivi: energia (CambiaOra) alimenta il fondo: 25 EUR/contratto pagato, quota = (importo - gettone energia x1.45 se applicato) x energia_fondo_pct (default 50%); migrazione una tantum energia_fondo_v1 (energia_importo 25, energia_fondo_pct 50). Fondo risposta: fondo_da_eolo, fondo_da_energia. UI Regole/Calcolo aggiornate.
- 2026-12-14: Switcho gruppo: dai /logs Railway "[default] Send error: forbidden" → le risposte al gruppo partivano dal Generale, che NON è membro del gruppo. _invia_gruppo ora usa _sessione_per_gruppo (numero connesso e membro del gruppo; membri attuali: Sondrio abbe8ad2 e Gravedona 0916114d). Media in ingresso ok (200).
- 2026-12-02 (d): varia_testo in wa_send: rotazione 3 varianti (saluto/chiusura) per truffe e compleanno (WA_VARIANTI, indice rotante per tipo).
- 2026-12-02 (c): Anti-truffa riprogrammato: parte 10 min dopo la firma privacy (programma_truffe_dopo_privacy → whatsapp_queue type truffe, process_whatsapp_queue gestisce il tipo e segna truffe_msg_sent_at su tutte le schede con quel numero; dedupe numero + coda). invia_avvisi_truffe (batch 2 gg dopo cambio_effettuato) disattivato → stop invii vecchi in blocco. Messaggi previsti cliente: stato "in attesa firma privacy / previsto / inviato".
- 2026-12-02 (b): Switcho backlog: GET /switcho/segnalazioni/{id}/suggerimenti (difflib su cognome≥0.8 + 0.5·nome, dedupe persona) + sezione "Probabili" nel dialog Abbina; chiudi_conferma_link_scadute → job "switcho-chiusura-7g" 07:30 (conferma_link e da-abbinare aperte >7 gg → chiuse, ricontatto in agenda se pratica ferma); ripartenza_pulita_v3 all'avvio: annulla falliti in attesa + chiude segnalazioni aperte precedenti a oggi. Numero 3533776535 = Deborah Morbegno 2: va collegato scansionando il QR dalla riga del suo negozio nella pagina WhatsApp (sessione = id negozio).
- 2026-12-02: Railway finalmente su service.js v2026-12-01c (versione WA Web live 2.3000.1056908692, 7/7 numeri connessi, 0 chiusure). Causa dei deploy "vecchi": su Railway mancava il branch collegato (main) → Redeploy riusava l'immagine; risolto con "Collegare l'ambiente alla filiale: main" + Force push da Save to GitHub (main era avanti di 3 commit manuali). Ora ogni Save to GitHub aggiorna Railway da solo. Repo rs-platform è PUBBLICO: consigliato renderlo privato.
- 2026-12-01: CAUSA 405 trovata via /logs: WhatsApp rifiuta l'handshake (405) su tutte le sessioni perché fetchLatestBaileysVersion dà una versione client vecchia. Fix service.js v2026-12-01c: versioneClient() usa fetchLatestWaWebVersion (live, cache 10 min) con fallback repo; browser Browsers.macOS('Chrome'); backoff esponenziale su 405/428 (15s→10min); /logs e /health con versione+uptime. Test locale: con versione live arriva il QR senza 405. Da pubblicare su Railway.
- 2026-11-30 (b): ⚠️ Servizio WhatsApp Railway in crash-loop (health ok ma connected:0, lista sessioni che cambia a ogni chiamata = riavvii continui). Aggiunti process.on('unhandledRejection'/'uncaughtException') in service.js per impedire che errori interni Baileys riavviino il processo. Da pubblicare su Railway (Save to GitHub + redeploy); chiedere log Railway se persiste. RCA produzione messaggi richiesta al deployer.
- 2026-11-30: Switcho documenti automatico: _applica (cat documenti, nessun doc in scheda) → wa_send msg_richiesta_documenti al cliente (richiesta_documenti_sent_at, 20h); inbox_media → _inoltra_a_switcho_se_atteso: se segnalazione documenti aperta per la persona, file inoltrato nel gruppo e segnalazione chiusa. _match_clienti: any parola del nome. RCA prod Cefis Pier Andrea: docs esistono su scheda duplicata 34c68ca9 (già visibili via _client_ids_persona), nessuna richiesta Switcho registrata (gruppo: membri 0916114d generale + abbe8ad2 Sondrio, entrambi offline nei giorni scorsi). Sondrio ora ricollegato.
- 2026-11-25 (h): Premium per persona: premium_cats_per_client() unisce le schede della stessa persona (CF/P.IVA/telefono/nome+cognome); energia anche da pod/pdr; riparazioni anche da vendite/ritiri; usato in GET /clients, GET /clients/{id}, sezione premium. Regola invariata: Step 1/2, Premium = 3 categorie (energia+telefonia+riparazioni). Caso Curti Barbara (luce + fisso) = Step 2 per regola.
- 2026-11-25 (g): Menu: unica voce "URGENTI" (→ /lavorazioni) al posto di Riepilogo Lavorazioni + Switcho; pagina con le 3 colonne pratiche in alto, poi riepilogo negozi, Switcho box, documenti, numeri doppi, agenda, storico.
- 2026-11-25 (f): Banche: tasti rapidi fatture ricevute = Carta / Conto / Contanti / Altro (rimosso "Non dovuta", che si segna con Altro + nota); backend accetta modo "conto".
- 2026-11-25 (e): Regressione completa (iteration_51: 21/21 backend, 21 route frontend OK, 163 GET senza 5xx). Scheduler interno esteso a 23 job incl. mensili (tuple con 6° elemento = giorno del mese); /avvisi/scheduler.stato con badge in AvvisiStato; fix stato-invii .get; DELETE ritiro rimuove articolo rigenerato invenduto; etichetta Attivazione (+45 gg); ReportInserimenti key→campo. Nota: PuntoPareggio/PdpNegozi non più montati (PDP tab usa PdpSpecchio con Sondrio a parte: ok). WA: nuovo numero 3533776535 collegato senza nome; Sondrio 3519460591 ancora scollegato.
- 2026-11-25 (d): ripartenza_pulita_v2 all'avvio: annulla tutti i falliti in attesa e pausa avvisi fino a domani 08:00 IT; reinvio automatico rispetta la pausa. Nessun fallito arretrato ripartirà.
- 2026-11-25 (c): Regola date energia corretta (compute_dates): attivazione = contratto + 45 gg, scadenza = attivazione + 12 mesi, ricontatto/cambio = scadenza − 2 mesi (prima: attivazione +2 mesi, scadenza = contratto +12, ricontatto = contratto +10). Le date sono calcolate al volo → tutti i clienti corretti automaticamente, anche gli avvisi bollette/rinnovo. Es. Noemi Bordoni 25/01 → att. 11/03, ricontatto 11/01/27, scadenza 11/03/27.
- 2026-11-25 (b): POST /avvisi/annulla-falliti + pulsante rosso in Centro Alert "Annulla tutti i falliti in attesa (ripartenza pulita)": soft-annulla tutti i wa_log ok=False senza retried_at (richiesta: azzerare i 2429 falliti Sondrio, ripartire da domani). Railway aggiornato (/health ok), generale 3792773557 collegato; Sondrio da riscansionare. Rimossa whatsapp-service/auth_info (vuota) e messa in .gitignore.
- 2026-11-25: GET /whatsapp/service-js + pulsante admin "Scarica service.js aggiornato" nella pagina WhatsApp, per caricarlo a mano su GitHub/Railway. Railway dopo redeploy ha ancora codice vecchio (repo non aggiornato); Sondrio (abbe8ad2) ha perso le credenziali e chiede QR.
- 2026-11-24 (aa): wa_send salta i messaggi ai clienti il cui telefono è uno dei nostri numeri WhatsApp (wa_sessioni_stato.numero) con motivo esplicito; GET /whatsapp/clienti-numero-negozio elenca i clienti da correggere. Verificato su Railway: Sondrio è nel gruppo "Switcho <> RS Riparazioni" (120363328635036300@g.us, 11 partecipanti). Railway NON ancora aggiornato (manca /health). RCA produzione richiesta al deployer per il messaggio arrivato su 3519460591.
- 2026-11-24 (z): WhatsApp "definitivo": wa_send ora (1) prenota il log con in_corso (niente doppi concorrenti), (2) salta doppioni: stesso numero+tipo automatico entro finestra WA_DEDUP_ORE (compleanno 300g, social/truffe 1 anno, rinnovo 25g, …) e stesso testo entro 6h → log ok+saltato (non conta nei limiti), (3) sceglie la sessione effettiva: richiesta → default → per messaggi interni/amministrazione qualunque numero collegato; messaggi clienti con numero scollegato restano "in attesa di riaggancio" e il reinvio automatico (ogni 5 min, 72h, 10 tentativi, non brucia tentativi se il numero è ancora giù, si ferma a 429) li recupera; (4) orario automatici 8–21 Italia. Monitor sessioni (wa_sessioni_monitor_loop, 5 min): se un numero attivo negli ultimi 7 gg resta scollegato >10 min avvisa l'amministrazione (tipo sessione_scollegata, max 1 ogni 6h). service.js: watchdog ogni 2 min riaggancia sessioni ferme con credenziali, /health. Test: backend/tests/test_wa_send_dedupe.py (7 scenari OK).
- 2026-11-24 (y): WhatsApp QR "non si collega": il QR di WhatsApp ora ha 5 parti (url#ref,noise,identity,adv,1); la rotazione del segreto ADV (companion_reg_refresh) in service.js controllava `=== 4` e non aggiornava il QR → scansione rifiutata. Corretto a `>= 4`. Va ricaricato service.js su Railway. Stato Railway verificato: Sondrio (3519460591), Gravedona, Morbegno, Grosio, Enel Morbegno, Laboratorio connessi; "default" e 5 sessioni orfane con QR in attesa.
- 2026-11-23 (x): POST /avvisi/reinvia-falliti?ore=24 + pulsante in Centro Alert: tra i wa_log falliti (anche quelli annullati dalla ripartenza pulita) annulla doppioni (stesso numero+tipo/testo), già inviati ok nel periodo, numeri/testi non validi; reinvia i corretti una volta sola in background via wa_send (limiti 30/h-120/g, pausa 20–60 s; a 429 si ferma e il resto riparte al giro automatico). Test con 5 log fittizi: 2 inviati, 1 doppione, 1 già ok, 1 non valido.
- 2026-11-23 (w): WhatsApp sessioni "collegato sul telefono ma non sul gestionale": rimosso auto-reset in backend whatsapp_qr (cancellava creds su Railway dopo 120 s di silenzio); service.js: timer 90 s non cancella più le credenziali se esiste creds.json (solo nuovo tentativo). Il servizio Railway va ripubblicato via Save to GitHub. Verificare su Railway che il volume /data sia montato e AUTH_INFO_PATH=/data (altrimenti ogni redeploy perde le sessioni).
- 2026-11-23 (v): Limitatore invii automatici in `wa_send` (tipo in WA_TIPI_AUTOMATICI): `_controlla_limiti_automatici()` → max 30/ora e 120/giorno (default WA_LIMITI_DEFAULT, override settings key `wa_limiti_automatici` {ora, giorno}); oltre → HTTPException 429, il job non marca inviato e riprova il giorno dopo; pausa casuale 20–60 s tra invii. /avvisi/scheduler restituisce limiti, inviati_oggi, ultima_ora, pausa_fino; mostrati in Centro Alert. Arretrato di ~300 → smaltito in ~3 giorni.
- 2026-11-23 (u): Ripartenza pulita una tantum (`_ripartenza_pulita_una_tantum`, flag settings `ripartenza_pulita_v1`): wa_log falliti del giorno → `annullato=True, retried_at` (soft, non rimandati); `avvisi_pausa_fino` = domani 15:00 Europe/Rome. `avvisi_in_pausa()`: middleware risponde {"status":"paused"} ai POST /api/cron/* (escluso whatsapp-due) e scheduler interno fermo; alla fine della pausa lo scheduler recupera i job del giorno; dal giorno dopo regolare. `wa_send`: pausa 6 s prima degli invii con tipo in WA_TIPI_AUTOMATICI (anti-raffica).
- 2026-11-13 (t): Scheduler interno di riserva (`SCHEDULER_JOBS` + `scheduler_interno_tick()` ogni 5 min dal whatsapp_queue_loop): per i job giornalieri, se il cron piattaforma non ha chiamato /api/cron/<job> (marker `sched:<job>` scritto dal middleware su POST /api/cron/* 2xx) entro 15 min dall'orario Europe/Rome, il job parte internamente (origine "scheduler-interno"). Gate: settings key `scheduler_interno` value False lo disattiva (impostato False in PREVIEW per non inviare da anteprima). GET /avvisi/scheduler + riquadro "Job giornalieri" in Centro Alert (verde=cron, azzurro=interno, grigio=non oggi). Sostituisce il tick_fallback social. Monthly jobs esclusi.
- 2026-11-13 (s): Centro Alert → riquadro "Avvisi automatici": pulsante "Verifica scadenze 30→1 gg e invia i mancanti" (POST /avvisi/verifica-invia?min_giorni=1&max_giorni=30): rinnovi energia + vincoli telefonia non ancora avvisati nella finestra vengono inviati subito; esito con inviati ora / già avvisati / errori (es. cliente senza telefono); log cron_log job "avvisi-verifica-manuale". invia_avvisi_* parametrizzate (min_giorni, max_giorni). Test preview (dry-run): 14 candidati rinnovo.
- 2026-11-13 (r): Social follow-up acceso una tantum via flag `acceso_v1` in settings.social_followup (richiesta "accendi tutto"); PUT impostazioni preserva i flag raw. In preview rimesso attivo=False per sicurezza (dati reali nel DB preview).
- 2026-11-13 (q): Social follow-up – `tick_fallback()` chiamato dal loop interno `whatsapp_queue_loop` ogni 5 min: se dopo le 10:00 (Europe/Rome, lun–sab) il cron_log "social-followup" non ha last_run oggi e l'interruttore è acceso → `invia_giornaliero(origine="fallback-interno")`. Il giro viene registrato in cron_log anche se saltato (spento) o in corso; campo `origine` (cron/fallback-interno/manuale). Pannello mostra origine/esito/"nessun giro automatico ancora registrato". Nota: "Invia ora" (forza=True) parte anche con interruttore spento → causa più probabile del "parte solo a mano".
- 2026-11-13 (p): KPI Team (`kpi.py` calcola_kpi) allineato alle regole incentivi: riparazioni chiuse/"fatte" → `riparazioni_a` (Bruno) tranne la N-esima (N=`riparazioni_quota_ogni`) tra quelle registrate da `riparazioni_quota_da` (Silvio); `rip_ritirata` (ingressi) a chi registra. Test: 41 inserite da Silvio → Silvio ingressi 41 / fatte 2; Bruno fatte 39.
- 2026-11-13 (o): Incentivi – `riparazioni_quota_da` (Silvio) / `riparazioni_quota_ogni` (20): le riparazioni registrate da Silvio vanno a Bruno (riparazioni_a), ma floor(n/20) tornano a Silvio con margine medio; retroattivo (calcolo dinamico). UI Regole + regolamento. Test: 41 inserite → Bruno 39, Silvio 2.
- 2026-11-13 (n): Mansionario dipendenti (Silvio, Bruno, Kevin) per inserimento dati: `/app/docs/mansionario_dipendenti.md` + `Mansionario_dipendenti.docx`, scaricabile da `{BASE_URL}/docs/Mansionario_dipendenti.docx` (frontend/public/docs). Esclusi incentivi e parti admin.
- 2026-11-13 (m): PDP del mese – griglia "Negozi RS (Morbegno + Gravedona)" (esclusi tirano/sondalo, costante ESCLUSI) + tabella separata "Sondrio (a parte)"; totali Fatturato ricalcolati client-side sui negozi mostrati.
- 2026-11-13 (l): Anti-truffa: parte 2 giorni dopo il passaggio a `cambio_effettuato` (data dal lavorazioni_log, fallback updated_at), finestra 2–40 gg, CambiaOra ed ENEL, **una sola volta per numero di telefono** (normalizzato ultime 10 cifre; `truffe_msg_sent_at` impostato su tutte le schede con quel numero); in dry-run non marca inviato. Negozi & Venditori: pannello `MessaggiPanoramica.jsx` (GET /messaggi-panoramica, admin) con tutti i testi automatici CambiaOra (Sondrio) / ENEL / RS + social, con "quando" e flag personalizzato.
- 2026-11-13 (k): Social follow-up – testi generici (si mandano anche a contratti vecchi): CambiaOra "Grazie per aver scelto noi per la tua fornitura…", RS "Grazie per esserti affidato a noi…"; `_generico()` sostituisce le vecchie frasi anche nei testi salvati in settings.
- 2026-11-13 (j): Servizi internet/fisso: numero vuoto → copiato dal telefono del cliente (create_servizio e update_servizio); placeholder "vuoto = numero del cliente" nel form. Testato con servizio di prova (rimosso).
- 2026-11-13 (i): Telefonia → scheda "Report mese" (`TelefoniaReport.jsx`, GET /telefonia/report?anno&mese): per Mobile (sim) e Fisso (internet/fisso) righe per operatore con attivazioni, delta vs mese precedente, nuove/MNP/cambio offerta, prodotti (categoria_prodotto), importo, pagate/non, negozi (solo chi vede tutto), annullate/respinte/stornate escluse e contate a parte; mese = data_attivazione (fallback created_at); CSV scaricabile. Testato con 4 servizi fittizi (rimossi).
- 2026-11-13 (h): Incentivi – classifica "a pezzi" (misura la vendita, il fondo misura i soldi): `punti_eolo` 25, `punti_energia` 25 (per `energia_quote` = frazione del contratto), `punti_riparazione` 4, SIM 5/10, fisso 20; energia divisa `energia_lav_pct` 75% a chi lavora la pratica / 25% a chi ha inserito il cliente (vale anche per importo e gettone). Migrazione punti_pezzi_v1. I vecchi coef_* restano in config ma non sono più usati. Test locale: contratto Kevin lavorato da Deborah → Deborah 18,75 pt / Kevin 6,25 pt.
- 2026-11-13 (g): Contabilità semplificata: tab `Cassa & Corrispettivi` (invariata) · `PDP del mese` (admin; `pdp_specchio.py`: legge tutte le schede mensili del foglio Google PDP 1aVjFCxg… e le salva in `pdp_specchio` {colonne, negozi[valori,tot_entrate,tot_spese,risultato], totali, ade{totale,corrispettivi,fatture_emesse,fatture_ricevute(=somma dettaglio)}, fornitori, guadagno, iva, dettagli RT/emesse/ricevute}; GET /contabilita/pdp-specchio?anno&mese, POST /contabilita/pdp-specchio/carica; UI `PdpSpecchio.jsx` griglia identica al foglio + confronto corrispettivi gestionale) · `Altro` (sotto-menu: Banca & fatture AdE, Fatture estere, Scadenzario, Chiusura mese, IVA, Conto economico, Report fatturato, Pianificazione fiscale, Invii e impostazioni). Nessun componente rimosso. Test iteration_50 OK; fix etichette riga AdE (totale/RT/emesse) post-test.
- 2026-11-13 (f): Incentivi – `gia_percepito` {user_id: €} (default Kevin 300, Silvio 300, Deborah 100, Bruno 200; migrazione gia_percepito_v1): scalato dal totale lordo (gettoni+premio+bonus) → `da_pagare` = max(0, totale − fisso). Colonne "Già percepito"/"Da pagare" in classifica admin, area "I miei incentivi", export Excel, riepilogo fine mese; editabile in Regole (inc-gp-{user}). Regolamento punto 5 aggiornato. Rimosso netto_stimato. Testato localmente (Kevin nov: 1674 − 300 = 1374).
- 2026-11-13 (e): Incentivi – doppia classifica: `calcola(mese,cfg,provvisoria)`; GET /incentivi/calcolo?modalita=reale|provvisoria (admin toggle in Fondo & classifica); /incentivi/mio → provvisoria (dagli inseriti a gestionale, "salvo conguaglio") finché il mese non è chiuso, poi reale. Energia: contratto 25 € diviso 50/50 tra chi inserisce il cliente (operatore_id/created_by) e chi lavora la pratica (ultimo lavorazioni_log cambio_effettuato/rinnovato), ref_id client:ID / client:ID:lav, gettone energia proporzionale (5+5). `costo_datore_fattore` migrato a 1.0 (lordo_v1): costo azienda = gettoni + premi. Foglio EOLO: fatturato mese X → gara X+1 (migrazione foglio_mese_pag_v1 ha spostato le righe non chiuse, campo mese_fattura; import-foglio legge la scheda del mese precedente; competenza default in "In pagamento" = mese precedente). Regolamento aggiornato. Test iteration_49: 11/11 + frontend OK.
- 2026-11-13 (d): Incentivi: parametro `riparazioni_a` (default Bruno, migrazione riparazioni_a_v1): il punteggio di TUTTE le riparazioni lavorate va a questa persona anche se registrate da altri (Silvio segna, Bruno lavora). Vuoto = a chi le ha segnate. UI Regole select "Punteggio riparazioni a"; regolamento punto 4 aggiornato. Testato con riparazione fittizia (poi rimossa): attribuita a Bruno.
- 2026-11-13 (c): Gettone energia riportato a 10 € lordi (migrazione gettone_energia_v3) e scalato SENZA fattore 1,45 (tasse a carico del percettore): per contratto energia pagato 25 − 10 = 15 € → 50 % = 7,50 € al fondo. EOLO invariato (gettone × 1,45). Regolamento punto 3 e hint UI aggiornati.
- 2026-11-13 (b): Gettone energia allineato a EOLO (25 EUR lordi) su richiesta utente; migrazione una tantum gettone_energia_v2 (= gettone_lordo). Residuo fondo EOLO/energia clampato a 0 (con gettone 25 la quota energia al fondo è 0: 25 < 36,25 di costo gettone — segnalato all'utente). Regolamento PDF punto 3 aggiornato: energia alimenta il fondo nel mese di pagamento; SIM/riparazioni/vendite contano solo per la classifica.

