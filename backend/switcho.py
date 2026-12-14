import base64
import os
from pymongo.errors import DuplicateKeyError
import re
import uuid
import unicodedata
import logging
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from typesafe_sdk import Choice, TypeSafeError

from jev import get_jev_client

router = APIRouter()
_d: dict = {}
logger = logging.getLogger("switcho")

CATEGORIE = {
    "annullata_ip": "Il back-office ha ANNULLATO la pratica perché l'IP della firma del mandato coincide con quello della scelta del deal; chiede di reinserirla da capo",
    "annullata_firma": "Il fornitore ha ANNULLATO la pratica per mancata firma del contratto, offerta scaduta o cliente che non ha confermato",
    "conferma_link": "Invita o sollecita il cliente a confermare/firmare un link, un plico o una mail ricevuti dal fornitore (es. entro 48 ore)",
    "documenti": "Chiede documenti o dati mancanti per la pratica: bolletta, documento d'identità, codice fiscale, punto di fornitura",
    "verifica": "Pone una domanda da verificare e a cui rispondere (es. conferma se l'IBAN è intestato al cliente)",
    "altro": "Altro: informazione generica, saluto o messaggio non riconducibile ai casi precedenti",
}
LABEL = {"annullata_ip": "Annullata (IP mandato)", "annullata_firma": "Annullata (mancata firma)", "conferma_link": "Cliente deve confermare link/plico",
         "documenti": "Servono documenti", "verifica": "Domanda da verificare", "altro": "Altro"}
STATO_PRATICA = {"annullata_ip": "annullato", "annullata_firma": "annullato", "conferma_link": "in_attesa_ok", "documenti": "attesa_documenti"}
FORNITORI = ["LENE", "ENI PLENITUDE", "ENIPLENITUDE", "ENI", "MAGIS", "SEGNOVERDE", "E.ON", "EON", "PULSEE", "OCTOPUS", "EDISON", "ILLUMIA", "IREN",
             "HERA", "A2A", "ACEA", "AGSM", "DOLOMITI", "SORGENIA", "ENEL", "WEKIWI", "ALPERIA", "ENGIE", "PLENITUDE"]
DEFAULT_CFG = {"gruppo_jid": "", "mittente": "393299899503", "session_risposta": "", "auto_avviso_cliente": True, "attivo": True, "ignora_mittenti": "", "auto_risposta_gruppo": True,
               "auto_documenti_gruppo": True, "avviso_silenzio": True, "grazie_documenti": True}


def setup(**deps):
    _d.update(deps)


def _now():
    return datetime.now(timezone.utc)


async def _current_user(request: Request):
    auth = request.headers.get("authorization", "")
    creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=auth[7:]) if auth.lower().startswith("bearer ") else None
    return await _d["get_current_user"](request, creds)


async def require_addetto(user: dict = Depends(_current_user)):
    if not await _d["is_addetto"](user):
        raise HTTPException(status_code=403, detail="Sezione riservata agli addetti lavorazioni")
    return user


def pulisci_jid_gruppo(v: str) -> str:
    """'+1203...@g.us', ' 1203... ' → '1203...@g.us' (WhatsApp non accetta '+' o spazi negli ID gruppo)."""
    s = re.sub(r"\s+", "", (v or "")).lower()
    if not s:
        return ""
    base = s.split("@")[0].lstrip("+")
    return f"{base}@g.us" if base else ""


async def cfg() -> dict:
    doc = await _d["db"].settings.find_one({"key": "switcho_cfg"}, {"_id": 0})
    c = {**DEFAULT_CFG, **((doc or {}).get("value") or {})}
    c["gruppo_jid"] = pulisci_jid_gruppo(c.get("gruppo_jid"))
    return c


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower())


def _spezza(testo: str) -> list:
    """Divide un messaggio in frasi; separa anche 'la stessa cosa per X e Y'."""
    parti = re.split(r"(?<=[.!?])\s+|\n+|\s+-\s+", testo)
    return [p.strip() for p in parti if p and p.strip()]


def trova_fornitore(testo: str) -> str:
    t = _norm(testo)
    for f in FORNITORI:
        if _norm(f) in t:
            return f.title() if f not in ("ENI", "EON", "A2A", "AGSM", "ACEA") else f
    return ""


async def _clienti_candidati() -> list:
    db = _d["db"]
    limite = (_now() - timedelta(days=400)).isoformat()
    proj = {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "telefono": 1, "venditore_id": 1, "lavorazione": 1, "gestione": 1, "created_at": 1, "nuovo_fornitore": 1}
    out = []
    async for c in db.clients.find({"anonimizzato_at": {"$in": [None]}, "gestione": {"$ne": "enel"}, "created_at": {"$gte": limite}}, proj):
        if _d["cliente_energia"](c) and c.get("cognome") and c.get("nome"):
            out.append(c)
    return out


def _match_clienti(testo: str, clienti: list) -> list:
    t = f" {_norm(testo)} "
    trovati = []
    for c in clienti:
        cogn = _norm(c["cognome"]).split()
        nomi = _norm(c["nome"]).split()
        if not cogn or not nomi:
            continue
        if all(f" {w} " in t for w in cogn) and any(f" {w} " in t for w in nomi):
            trovati.append(c)
    return trovati


async def classifica(testo: str) -> dict:
    try:
        r = await get_jev_client().system_one(model="jev-latest", state={"messaggio_backoffice_energia": testo},
                                              questions={"categoria": Choice(instructions="Di che tipo è questo messaggio del back-office Switcho sulla pratica luce/gas?", criteria=CATEGORIE)})
        ch = r.choices["categoria"]
        return {"categoria": ch.choice, "confidenza": round(float(ch.confidence), 3), "ai": True}
    except (TypeSafeError, Exception) as e:
        logger.warning(f"Jev non disponibile: {e}")
        return {"categoria": _classifica_regole(testo), "confidenza": 0.0, "ai": False}


def _classifica_regole(testo: str) -> str:
    t = _norm(testo)
    if "annullat" in t and ("ip " in t or "mandato" in t):
        return "annullata_ip"
    if "annullat" in t or "scadut" in t:
        return "annullata_firma"
    if "confermare" in t or "conferma" in t and ("link" in t or "plico" in t):
        return "conferma_link"
    if "bollett" in t or "documento" in t or "serve" in t or "serv" in t:
        return "documenti"
    if "?" in testo:
        return "verifica"
    return "altro"


async def _client_ids_persona(client_id: str) -> list:
    """Tutte le schede della stessa persona (stesso codice fiscale o stesso telefono): i documenti caricati su una valgono per tutte."""
    db = _d["db"]
    c = await db.clients.find_one({"id": client_id}, {"_id": 0, "codice_fiscale": 1, "telefono": 1})
    if not c:
        return [client_id]
    ors = []
    cf = (c.get("codice_fiscale") or "").strip().upper()
    if len(cf) >= 11:
        ors.append({"codice_fiscale": {"$regex": f"^{re.escape(cf)}$", "$options": "i"}})
    tel = re.sub(r"\D", "", c.get("telefono") or "")
    if len(tel) >= 9:
        ors.append({"telefono": {"$regex": f"{tel[-9:]}\\D*$"}})
    ids = {client_id}
    if ors:
        async for x in db.clients.find({"$or": ors}, {"_id": 0, "id": 1}):
            ids.add(x["id"])
    return list(ids)


async def _documenti_cliente(client_id: str) -> list:
    ids = await _client_ids_persona(client_id)
    return await _d["db"].attachments.find({"client_id": {"$in": ids}, "is_deleted": False}, {"_id": 0, "id": 1, "original_filename": 1, "tipo": 1, "created_at": 1}).sort("created_at", -1).to_list(50)


async def _applica(seg: dict, c: dict, user_name: str = "Switcho") -> dict:
    """Aggiorna la pratica del cliente in base alla categoria e manda l'avviso al cliente se previsto."""
    db = _d["db"]
    cat = seg["categoria"]
    azioni = []
    nuovo = STATO_PRATICA.get(cat)
    fake_user = {"id": "switcho", "name": user_name, "role": "sistema"}
    if nuovo and c.get("lavorazione") != nuovo and c.get("lavorazione") not in ("cambio_effettuato", "rinnovato"):
        upd = {"lavorazione": nuovo, "updated_at": _now().isoformat()}
        if seg.get("fornitore") and not c.get("nuovo_fornitore"):
            upd["nuovo_fornitore"] = seg["fornitore"]
        if cat in ("annullata_ip", "annullata_firma"):
            upd.update({"urgente": True, "urgente_motivo": f"Annullata da Switcho: {seg['testo'][:160]}", "urgente_at": _now().isoformat()})
            azioni.append("RILAVORAZIONE URGENTE")
        await db.clients.update_one({"id": c["id"]}, {"$set": upd})
        await _d["log_lavorazione"](c, fake_user, nuovo, f"Switcho: {seg['testo'][:300]}")
        azioni.append(f"pratica → {nuovo}")
        c = {**c, **upd}
    elif nuovo:
        if cat in ("annullata_ip", "annullata_firma") and c.get("lavorazione") in ("annullato",):
            await db.clients.update_one({"id": c["id"]}, {"$set": {"urgente": True, "urgente_motivo": f"Annullata da Switcho: {seg['testo'][:160]}", "urgente_at": _now().isoformat()}})
            azioni.append("RILAVORAZIONE URGENTE")
        await _d["log_lavorazione"](c, fake_user, c.get("lavorazione", ""), f"Switcho (sollecito): {seg['testo'][:300]}")
        azioni.append("sollecito registrato")
    docs = await _documenti_cliente(c["id"]) if cat == "documenti" else []
    avviso = None
    if cat == "documenti" and not docs and (await cfg()).get("auto_avviso_cliente") and c.get("telefono"):
        # Switcho chiede documenti che non abbiamo: li chiediamo subito al cliente dal suo negozio (una volta ogni 20 ore)
        ultimo = c.get("richiesta_documenti_sent_at")
        if not ultimo or (_now() - datetime.fromisoformat(ultimo)) > timedelta(hours=20):
            store = await db.stores.find_one({"id": c.get("venditore_id")}, {"_id": 0})
            sess = await _d["wa_sessione_negozio"](store)
            msg = _d["store_msg"](store, "msg_richiesta_documenti", nome=c.get("nome", ""))
            try:
                await _d["wa_send"](c["telefono"], msg, session=sess, tipo="richiesta_documenti", client_id=c["id"])
                await db.clients.update_one({"id": c["id"]}, {"$set": {"richiesta_documenti_sent_at": _now().isoformat()}})
                avviso = {"ok": True, "at": _now().isoformat(), "session": sess}
                seg["richiesta_documenti"] = {"at": _now().isoformat(), "da": "automatica", "session": sess}
                azioni.append("Richiesta documenti al cliente inviata (automatica)")
            except HTTPException as e:
                avviso = {"ok": False, "error": str(e.detail)}
                azioni.append(f"Richiesta documenti al cliente FALLITA: {e.detail}")
        else:
            azioni.append("Richiesta documenti già inviata al cliente nelle ultime 20 ore")
    if cat == "conferma_link" and (await cfg()).get("auto_avviso_cliente") and c.get("telefono"):
        ultimo = c.get("conferma_link_sent_at")
        if not ultimo or (_now() - datetime.fromisoformat(ultimo)) > timedelta(hours=20):
            store = await db.stores.find_one({"id": c.get("venditore_id")}, {"_id": 0})
            sess = await _d["wa_sessione_negozio"](store)
            msg = _d["store_msg"](store, "msg_conferma_link", nome=c.get("nome", ""), fornitore=seg.get("fornitore") or "il fornitore")
            try:
                await _d["wa_send"](c["telefono"], msg, session=sess, tipo="conferma_link", client_id=c["id"])
                await db.clients.update_one({"id": c["id"]}, {"$set": {"conferma_link_sent_at": _now().isoformat()}})
                avviso = {"ok": True, "at": _now().isoformat(), "session": sess}
                azioni.append("WhatsApp al cliente inviato")
            except HTTPException as e:
                avviso = {"ok": False, "error": str(e.detail)}
                azioni.append(f"WhatsApp al cliente FALLITO: {e.detail}")
        else:
            azioni.append("WhatsApp al cliente già inviato nelle ultime 20 ore")
    return {"client_id": c["id"], "client_name": f"{c.get('cognome', '')} {c.get('nome', '')}".strip(), "store_id": c.get("venditore_id"),
            "azioni": azioni, "documenti_disponibili": docs, "avviso_cliente": avviso, "lavorazione": c.get("lavorazione")}


async def processa_messaggio(msg: dict) -> list:
    """Crea una segnalazione per ogni cliente citato (o una 'da abbinare')."""
    db = _d["db"]
    clienti = await _clienti_candidati()
    cls = await classifica(msg["testo"])
    fornitore = trova_fornitore(msg["testo"])
    trovati = {c["id"]: c for c in _match_clienti(msg["testo"], clienti)}
    nomi_store = {s["id"]: s["nome"] async for s in db.stores.find({}, {"_id": 0, "id": 1, "nome": 1})}
    segnalazioni = []
    base = {"messaggio_id": msg["id"], "testo": msg["testo"], "categoria": cls["categoria"], "categoria_label": LABEL[cls["categoria"]],
            "confidenza": cls["confidenza"], "ai": cls["ai"], "fornitore": fornitore, "at": msg["at"], "stato": "aperta", "origine": msg.get("origine", "gruppo")}
    if not trovati:
        seg = {**base, "id": str(uuid.uuid4()), "client_id": None, "client_name": None, "azioni": ["cliente non riconosciuto: da abbinare"]}
        await db.switcho_segnalazioni.insert_one(seg)
        seg.pop("_id", None)
        return [seg]
    for c in trovati.values():
        seg = {**base, "id": str(uuid.uuid4())}
        esito = await _applica(seg, c) if cls["categoria"] != "altro" else {"client_id": c["id"], "client_name": f"{c.get('cognome', '')} {c.get('nome', '')}".strip(),
                                                                                "store_id": c.get("venditore_id"), "azioni": ["nessuna azione automatica"], "documenti_disponibili": [], "avviso_cliente": None}
        seg.update(esito)
        seg["negozio"] = nomi_store.get(esito.get("store_id"), "-")
        if cls["categoria"] in ("verifica", "altro"):
            seg["stato"] = "aperta"
        await db.switcho_segnalazioni.insert_one(seg)
        seg.pop("_id", None)
        segnalazioni.append(seg)
    return segnalazioni


async def registra_messaggio(testo: str, mittente: str, origine: str, message_id: str = "", at: str = "") -> list:
    db = _d["db"]
    testo = (testo or "").strip()
    if not testo:
        return []
    mid = message_id or f"{origine}-{uuid.uuid4()}"
    msg = {"id": mid, "testo": testo, "mittente": mittente, "origine": origine, "at": at or _now().isoformat(), "ricevuto_at": _now().isoformat()}
    # atomico (indice unico su id): lo stesso messaggio arriva da ogni numero nostro presente nel gruppo (webhook in parallelo) → lo registra solo il primo
    try:
        await db.switcho_messaggi.insert_one(msg)
    except DuplicateKeyError:
        return []
    segs = await processa_messaggio(msg)
    await db.switcho_messaggi.update_one({"id": mid}, {"$set": {"segnalazioni": [s["id"] for s in segs]}})
    return segs


# ---------- webhook dal microservizio WhatsApp ----------
class InboxInput(BaseModel):
    text: str = ""
    sender: str = ""
    sender_pn: str = ""
    sender_is_lid: bool = False
    push_name: str = ""
    group_id: str = ""
    message_id: str = ""
    timestamp: str = ""
    session: str = ""


async def _scarta(input: InboxInput, motivo: str) -> dict:
    await _d["db"].switcho_inbox_log.insert_one({"id": str(uuid.uuid4()), "at": _now().isoformat(), "esito": "ignorato", "motivo": motivo, "testo": input.text[:300], "sender": input.sender,
                                                 "sender_pn": input.sender_pn, "lid": input.sender_is_lid, "push_name": input.push_name, "group_id": input.group_id, "session": input.session})
    return {"status": "ignorato", "motivo": motivo}


@router.post("/whatsapp/inbox")
async def inbox(input: InboxInput, request: Request):
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    tok = request.headers.get("X-Webhook-Secret", "") or request.headers.get("Authorization", "")[7:]
    if not secret or tok != secret:
        raise HTTPException(status_code=401, detail="Unauthorized")
    c = await cfg()
    if not c.get("attivo"):
        return await _scarta(input, "integrazione disattivata")
    if c.get("gruppo_jid") and input.group_id != c["gruppo_jid"]:
        return await _scarta(input, "altro gruppo")
    mitt = re.sub(r"\D", "", input.sender_pn or input.sender)
    atteso = re.sub(r"\D", "", c.get("mittente") or "")
    # nostri numeri/LID/nomi da ignorare (risposte dei negozi nel gruppo)
    ignora = [x.strip().lower() for x in re.split(r"[,;\n]", c.get("ignora_mittenti") or "") if x.strip()]
    chiavi = {re.sub(r"\D", "", input.sender), re.sub(r"\D", "", input.sender_pn), (input.push_name or "").strip().lower()} - {""}
    if any(k == x or (k.isdigit() and x.isdigit() and len(x) >= 9 and k.endswith(x[-9:])) for k in chiavi for x in ignora):
        return await _scarta(input, "mittente nostro (in elenco da ignorare)")
    pn = re.sub(r"\D", "", input.sender_pn) or ("" if input.sender_is_lid else re.sub(r"\D", "", input.sender))
    if atteso and pn and not pn.endswith(atteso[-9:]):
        return await _scarta(input, f"mittente non Switcho ({pn})")
    # LID non risolto: accettiamo solo se il gruppo è quello configurato (è il gruppo privato con Switcho)
    if atteso and not pn and not c.get("gruppo_jid"):
        return await _scarta(input, "mittente in formato LID non verificabile: imposta l'ID del gruppo Switcho nella configurazione")
    segs = await registra_messaggio(input.text, mitt or input.sender, "gruppo", input.message_id, input.timestamp)
    risposta = await _risposta_automatica(segs, c) if segs else None
    await _d["db"].switcho_inbox_log.insert_one({"id": str(uuid.uuid4()), "at": _now().isoformat(), "esito": "ok", "segnalazioni": len(segs), "testo": input.text[:300], "sender": input.sender,
                                                 "sender_pn": input.sender_pn, "lid": input.sender_is_lid, "push_name": input.push_name, "group_id": input.group_id, "session": input.session,
                                                 "azioni": [a for s in segs for a in s.get("azioni", [])], "risposta_gruppo": risposta})
    return {"status": "ok", "segnalazioni": len(segs), "risposta_gruppo": risposta}


def _testo_risposta(segs: list) -> str | None:
    """Testo da scrivere nel gruppo: solo se abbiamo davvero gestito qualcosa (cliente riconosciuto)."""
    gestite = [s for s in segs if s.get("client_id")]
    if not gestite:
        return None
    righe = []
    for s in gestite:
        nome, cat, az = s.get("client_name") or "il cliente", s.get("categoria"), " ".join(s.get("azioni") or [])
        if cat == "conferma_link":
            righe.append(f"ricevuto, avvisiamo {nome} di confermare" if "inviato" in az else f"ricevuto, avvisiamo {nome}")
        elif cat == "documenti":
            righe.append(f"ricevuto, in allegato i documenti di {nome}" if s.get("documenti_disponibili") else f"ricevuto, recuperiamo i documenti di {nome} e ve li mandiamo")
        elif cat in ("annullata_ip", "annullata_firma"):
            righe.append(f"ricevuto, reinseriamo la pratica di {nome}")
        elif cat == "verifica":
            righe.append(f"ricevuto, verifichiamo la pratica di {nome} e vi aggiorniamo")
    if not righe:
        return None
    testo = "; ".join(righe)
    return testo[0].upper() + testo[1:] + "."


async def _risposta_automatica(segs: list, c: dict) -> dict | None:
    if not c.get("auto_risposta_gruppo"):
        return None
    testo = _testo_risposta(segs)
    if not testo:
        return None
    media = []
    if c.get("auto_documenti_gruppo", True):
        media = await _media_documenti([s for s in segs if s.get("client_id") and s.get("categoria") == "documenti" and s.get("documenti_disponibili")])
    try:
        await _invia_gruppo(testo, media)
    except HTTPException as e:
        return {"ok": False, "errore": str(e.detail)}
    ids = [s["id"] for s in segs if s.get("client_id")]
    await _d["db"].switcho_segnalazioni.update_many({"id": {"$in": ids}}, {"$set": {"risposta": {"testo": testo, "allegati": len(media), "da": "automatica", "at": _now().isoformat()}}, "$push": {"azioni": f"Risposta automatica al gruppo ({len(media)} allegati)"}})
    if media:
        await _d["db"].switcho_segnalazioni.update_many({"id": {"$in": [s["id"] for s in segs if s.get("categoria") == "documenti" and s.get("documenti_disponibili")]}}, {"$set": {"stato": "chiusa", "chiusa_da": "automatica", "chiusa_at": _now().isoformat()}})
    return {"ok": True, "testo": testo, "allegati": len(media)}


async def _media_documenti(segs: list) -> list:
    """Solo la bolletta e il documento d'identità più recenti di ogni cliente (fallback: i 2 file più recenti se non classificati)."""
    import base64
    db = _d["db"]
    media = []
    for s in segs:
        atts = await db.attachments.find({"client_id": {"$in": await _client_ids_persona(s["client_id"])}, "is_deleted": False}, {"_id": 0}).sort("created_at", -1).to_list(50)
        scelti = [next((a for a in atts if a.get("tipo") == t), None) for t in ("bolletta", "documento")]
        if not all(scelti):
            def pare(a, parole):
                n = (a.get("original_filename") or "").lower()
                return a.get("tipo") not in ("bolletta", "documento") and any(p in n for p in parole)
            scelti[0] = scelti[0] or next((a for a in atts if pare(a, ("bollett", "fattura", "enel", "eni", "a2a", "hera", "edison", "iren", "sorgenia"))), None)
            scelti[1] = scelti[1] or next((a for a in atts if pare(a, ("document", "carta", "identit", "patente", "passaporto", "ci_", "ci.", "fronte", "retro", "cf"))), None)
        scelti = [a for a in scelti if a] or atts[:2]
        for att in scelti:
            try:
                data, ct = _d["get_object"](att["storage_path"])
            except Exception as e:
                logger.warning(f"allegato {att.get('id')}: {e}")
                await db.switcho_segnalazioni.update_one({"id": s["id"]}, {"$push": {"azioni": f"Allegato {att.get('original_filename')} non leggibile: {e}"}})
                continue
            media.append({"filename": f"{s.get('client_name', '').replace(' ', '_')}_{att.get('tipo') or 'doc'}_{att.get('original_filename') or 'documento'}", "mimetype": att.get("content_type") or ct, "base64": base64.b64encode(data).decode()})
    return media


@router.get("/switcho/inbox-log")
async def inbox_log(user: dict = Depends(require_addetto)):
    """Ultimi messaggi arrivati dal microservizio (anche quelli ignorati e perché): serve a capire se l'acquisizione funziona."""
    items = await _d["db"].switcho_inbox_log.find({}, {"_id": 0}).sort("at", -1).to_list(40)
    return {"items": items, "totale_ok": await _d["db"].switcho_inbox_log.count_documents({"esito": "ok"}), "totale_ignorati": await _d["db"].switcho_inbox_log.count_documents({"esito": "ignorato"})}


# ---------- media ricevuti in chat privata dal cliente (foto bollette / documenti) ----------
class InboxMediaInput(BaseModel):
    sender: str = ""
    sender_is_lid: bool = False
    push_name: str = ""
    session: str = ""
    message_id: str = ""
    mimetype: str = "application/octet-stream"
    filename: str = ""
    caption: str = ""
    base64: str


EXT_MIME = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


@router.post("/whatsapp/inbox-media")
async def inbox_media(input: InboxMediaInput, request: Request):
    """Salva nella scheda del cliente (riconosciuto dal numero) la foto/PDF ricevuta su WhatsApp e la classifica (bolletta/documento)."""
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    tok = request.headers.get("X-Webhook-Secret", "") or request.headers.get("Authorization", "")[7:]
    if not secret or tok != secret:
        raise HTTPException(status_code=401, detail="Unauthorized")
    db = _d["db"]
    log = {"id": str(uuid.uuid4()), "at": _now().isoformat(), "sender": input.sender, "push_name": input.push_name, "session": input.session, "message_id": input.message_id, "mimetype": input.mimetype, "filename": input.filename}
    if input.message_id and await db.whatsapp_media_log.find_one({"message_id": input.message_id}):
        return {"status": "ignorato", "motivo": "già ricevuto"}
    mime = input.mimetype.split(";")[0].strip().lower()
    ext = EXT_MIME.get(mime)
    if not ext:
        await db.whatsapp_media_log.insert_one({**log, "esito": "ignorato", "motivo": f"formato {mime}"})
        return {"status": "ignorato", "motivo": "formato non supportato"}
    num = re.sub(r"\D", "", input.sender)
    if len(num) < 9 or input.sender_is_lid and not num:
        await db.whatsapp_media_log.insert_one({**log, "esito": "ignorato", "motivo": "mittente non identificabile"})
        return {"status": "ignorato", "motivo": "mittente non identificabile"}
    coda = num[-9:]
    cand = [c async for c in db.clients.find({"anonimizzato_at": {"$in": [None]}, "$or": [{"telefono": {"$regex": f"{coda}$"}}, {"telefoni_extra": {"$regex": f"{coda}$"}}]},
                                             {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "venditore_id": 1, "telefono": 1, "updated_at": 1, "gestione": 1})]
    cand = [c for c in cand if re.sub(r"\D", "", c.get("telefono") or "").endswith(coda) or any(re.sub(r"\D", "", t or "").endswith(coda) for t in (c.get("telefoni_extra") or []))]
    if not cand:
        await db.whatsapp_media_log.insert_one({**log, "esito": "ignorato", "motivo": "numero non in anagrafica"})
        return {"status": "ignorato", "motivo": "numero non in anagrafica"}
    # preferisci il cliente del negozio che ha ricevuto il messaggio, poi il più recente
    cand.sort(key=lambda c: (c.get("venditore_id") == input.session, c.get("updated_at") or ""), reverse=True)
    c = cand[0]
    data = base64.b64decode(input.base64)
    if len(data) > 15 * 1024 * 1024:
        return {"status": "ignorato", "motivo": "troppo grande"}
    cls = await _d["classifica_contenuto"](data, mime, input.filename or input.caption or "")
    scelta = "unico" if len(cand) == 1 else "negozio/recente"
    if len(cand) > 1:
        # numero condiviso: leggo la bolletta (POD/PDR, cognome) per scegliere la scheda giusta
        testo = _d["testo_documento"](data, mime)
        if testo:
            full = [await db.clients.find_one({"id": x["id"]}, {"_id": 0, "id": 1, "pod": 1, "pdr": 1, "cognome": 1, "nome": 1, "codice_fiscale": 1}) for x in cand]
            tn = _norm(testo)
            compatto = re.sub(r"\s+", "", testo.upper())
            per_codice = [x for x in full if (x.get("pod") and x["pod"].upper() in compatto) or (x.get("pdr") and x["pdr"] in compatto) or (x.get("codice_fiscale") and x["codice_fiscale"].upper() in compatto)]
            if len(per_codice) == 1:
                c, scelta = next(y for y in cand if y["id"] == per_codice[0]["id"]), "POD/PDR/CF in bolletta"
            else:
                per_nome = [x for x in full if x.get("cognome") and f" {_norm(x['cognome'])} " in f" {tn} "]
                cognomi = {_norm(x["cognome"]) for x in per_nome}
                if len(cognomi) == 1:
                    sub = [x for x in per_nome if not x.get("pod") and not x.get("pdr")] or per_nome
                    c, scelta = next(y for y in cand if y["id"] == sub[0]["id"]), "cognome in bolletta"
    nome = input.filename or f"whatsapp_{_now().strftime('%Y%m%d_%H%M')}.{ext}"
    path = f"{_d['APP_NAME']}/attachments/{c['id']}/{uuid.uuid4()}.{ext}"
    result = _d["put_object"](path, data, mime)
    doc = {"id": str(uuid.uuid4()), "client_id": c["id"], "storage_path": result["path"], "original_filename": nome, "content_type": mime, "size": result["size"],
           "tipo": cls["tipo"], "tipo_auto": cls["fonte"], "tipo_auto_at": _now().isoformat(), "is_deleted": False, "uploaded_by": "whatsapp", "origine": "whatsapp",
           "caption": input.caption[:300], "created_at": _now().isoformat()}
    await db.attachments.insert_one(doc)
    await db.whatsapp_media_log.insert_one({**log, "esito": "ok", "client_id": c["id"], "client_name": f"{c.get('cognome', '')} {c.get('nome', '')}".strip(), "tipo": cls["tipo"], "attachment_id": doc["id"], "scelta_cliente": scelta, "candidati": len(cand)})
    try:
        await _d["log_lavorazione"](c, {"id": "whatsapp", "name": "WhatsApp", "role": "sistema"}, c.get("lavorazione", ""), f"Ricevuto su WhatsApp: {cls['tipo']} ({nome})")
    except Exception as e:  # il log pratica non deve bloccare il salvataggio
        logger.warning(f"log lavorazione media: {e}")
    grazie = await _grazie_cliente(c, cls["tipo"], input.session, len(cand))
    inoltro = await _inoltra_a_switcho_se_atteso(c, doc)
    return {"status": "ok", "client_id": c["id"], "tipo": cls["tipo"], "attachment_id": doc["id"], "grazie": grazie, "omonimi_numero": len(cand) - 1, "scelta_cliente": scelta, "inoltro_switcho": inoltro}


async def _inoltra_a_switcho_se_atteso(c: dict, att: dict) -> dict | None:
    """Se Switcho aveva chiesto documenti per questo cliente (segnalazione aperta), il file appena arrivato va dritto nel gruppo e la segnalazione si chiude."""
    import base64
    db = _d["db"]
    ids = await _client_ids_persona(c["id"])
    segs = await db.switcho_segnalazioni.find({"client_id": {"$in": ids}, "categoria": "documenti", "stato": "aperta"}, {"_id": 0}).to_list(20)
    if not segs or not (await cfg()).get("auto_documenti_gruppo", True):
        return None
    nome = f"{c.get('cognome', '')} {c.get('nome', '')}".strip()
    try:
        data, ct = _d["get_object"](att["storage_path"])
        media = [{"filename": f"{nome.replace(' ', '_')}_{att.get('tipo') or 'doc'}_{att.get('original_filename') or 'documento'}", "mimetype": att.get("content_type") or ct, "base64": base64.b64encode(data).decode()}]
        await _invia_gruppo(f"In allegato il documento di {nome} appena ricevuto.", media)
    except Exception as e:
        await db.switcho_segnalazioni.update_many({"id": {"$in": [s["id"] for s in segs]}}, {"$push": {"azioni": f"Inoltro automatico al gruppo FALLITO: {e}"}})
        return {"ok": False, "errore": str(e)}
    await db.switcho_segnalazioni.update_many({"id": {"$in": [s["id"] for s in segs]}}, {"$set": {"stato": "chiusa", "chiusa_da": "automatica", "chiusa_at": _now().isoformat(),
                                                                                                    "risposta": {"testo": f"documento di {nome} inoltrato", "allegati": 1, "da": "automatica", "at": _now().isoformat()}},
                                                                                           "$push": {"azioni": "Documento ricevuto dal cliente e inoltrato automaticamente al gruppo Switcho"}})
    return {"ok": True, "segnalazioni_chiuse": len(segs)}


async def _grazie_cliente(c: dict, tipo: str, session: str, n_cand: int) -> dict | None:
    """Risposta automatica dal negozio: una sola volta ogni 10 minuti per cliente (se manda 3 foto, un solo grazie)."""
    db = _d["db"]
    if not (await cfg()).get("grazie_documenti", True):
        return None
    ultimo = await db.wa_log.find_one({"client_id": c["id"], "tipo": "grazie_documenti", "ok": True}, {"_id": 0, "at": 1}, sort=[("at", -1)])
    if ultimo and (_now() - datetime.fromisoformat(ultimo["at"])) < timedelta(minutes=10):
        return {"ok": True, "saltato": "già ringraziato pochi minuti fa"}
    store = await db.stores.find_one({"id": c.get("venditore_id")}, {"_id": 0})
    sess = session if session and session == c.get("venditore_id") else await _d["wa_sessione_negozio"](store)
    testo = _d["store_msg"](store, {"bolletta": "msg_grazie_bolletta", "documento": "msg_grazie_documento"}.get(tipo, "msg_grazie_altro"), nome=c.get("nome", "")).replace("  ", " ")
    try:
        await _d["wa_send"](c["telefono"], testo, session=sess, tipo="grazie_documenti", client_id=c["id"])
        return {"ok": True, "testo": testo}
    except HTTPException as e:
        return {"ok": False, "errore": str(e.detail)}


@router.get("/lavorazioni/numeri-doppi")
async def numeri_doppi(user: dict = Depends(require_addetto)):
    """Clienti attivi che condividono lo stesso numero di telefono: i documenti WhatsApp potrebbero finire sulla scheda sbagliata."""
    db = _d["db"]
    nomi_store = {s["id"]: s["nome"] async for s in db.stores.find({}, {"_id": 0, "id": 1, "nome": 1})}
    gruppi: dict = {}
    async for c in db.clients.find({"anonimizzato_at": {"$in": [None]}, "telefono": {"$nin": [None, ""]}}, {"_id": 0, "id": 1, "nome": 1, "cognome": 1, "telefono": 1, "venditore_id": 1, "lavorazione": 1, "gestione": 1, "tipo_bolletta": 1, "pod": 1, "pdr": 1, "codice_fiscale": 1}):
        num = re.sub(r"\D", "", c["telefono"])
        if len(num) < 9:
            continue
        gruppi.setdefault(num[-9:], []).append(c)
    out = []
    for coda, cl in gruppi.items():
        if len(cl) < 2:
            continue
        cf = {(c.get("codice_fiscale") or "").upper() for c in cl if c.get("codice_fiscale")}
        nomi = {f"{(c.get('cognome') or '').strip().lower()} {(c.get('nome') or '').strip().lower()}" for c in cl}
        stessa_persona = len(nomi) == 1 or (len(cf) == 1 and all(c.get("codice_fiscale") for c in cl))
        out.append({"telefono": cl[0]["telefono"], "stessa_persona": stessa_persona, "n": len(cl),
                    "clienti": [{"id": c["id"], "nome": f"{c.get('cognome', '')} {c.get('nome', '')}".strip(), "negozio": nomi_store.get(c.get("venditore_id"), "-"), "lavorazione": c.get("lavorazione", ""),
                                 "utenza": f"{c.get('tipo_bolletta') or ''} {c.get('pod') or c.get('pdr') or ''}".strip()} for c in cl]})
    out.sort(key=lambda g: (g["stessa_persona"], -g["n"]))
    return {"gruppi": out, "da_verificare": sum(1 for g in out if not g["stessa_persona"]), "stessa_persona": sum(1 for g in out if g["stessa_persona"])}


@router.get("/whatsapp/media-log")
async def media_log(user: dict = Depends(require_addetto)):
    items = await _d["db"].whatsapp_media_log.find({}, {"_id": 0}).sort("at", -1).to_list(40)
    return {"items": items}


# ---------- API per gli addetti ----------
class IncollaInput(BaseModel):
    testo: str


@router.post("/switcho/incolla")
async def incolla(input: IncollaInput, user: dict = Depends(require_addetto)):
    """Incolla testo copiato dal gruppo WhatsApp: ogni riga '[hh:mm, gg/mm/aaaa] +39…: testo' o paragrafo diventa un messaggio."""
    righe = re.split(r"(?=\[\d{1,2}:\d{2}, \d{1,2}/\d{1,2}/\d{4}\])", input.testo)
    blocchi = []
    for r in righe:
        r = r.strip()
        if not r:
            continue
        m = re.match(r"\[(\d{1,2}:\d{2}), (\d{1,2})/(\d{1,2})/(\d{4})\]\s*([^:]+):\s*(.*)", r, re.S)
        if m:
            at = f"{m.group(4)}-{int(m.group(3)):02d}-{int(m.group(2)):02d}T{m.group(1)}:00"
            blocchi.append((m.group(6).strip(), m.group(5).strip(), at))
        else:
            blocchi.extend((p.strip(), "incolla", "") for p in re.split(r"\n\s*\n", r) if p.strip())
    tutte = []
    for testo, mitt, at in blocchi:
        tutte += await registra_messaggio(testo, mitt, "incolla", "", at)
    return {"messaggi": len(blocchi), "segnalazioni": tutte}


@router.get("/switcho/segnalazioni")
async def segnalazioni(stato: str = "aperta", limit: int = 200, user: dict = Depends(require_addetto)):
    q = {"stato": stato} if stato != "tutte" else {}
    items = await _d["db"].switcho_segnalazioni.find(q, {"_id": 0}).sort("at", -1).to_list(limit)
    for s in items:
        if s.get("client_id") and s["categoria"] == "documenti":
            s["documenti_disponibili"] = await _documenti_cliente(s["client_id"])
    return items


class AbbinaInput(BaseModel):
    client_id: str


@router.get("/switcho/segnalazioni/{seg_id}/suggerimenti")
async def suggerimenti_abbina(seg_id: str, user: dict = Depends(require_addetto)):
    """Clienti probabili per una segnalazione 'da abbinare': cognomi/nomi simili alle parole del messaggio Switcho."""
    import difflib
    db = _d["db"]
    seg = await db.switcho_segnalazioni.find_one({"id": seg_id}, {"_id": 0, "testo": 1})
    if not seg:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata")
    stop = {"buongiorno", "buonasera", "ciao", "cliente", "clienti", "pratica", "pratiche", "documento", "documenti", "link", "plico", "mail", "firma", "firmare", "confermare", "conferma",
            "annullata", "annullato", "per", "del", "della", "con", "che", "non", "una", "uno", "gli", "nel", "alla", "allo", "dal", "sig", "sigra", "signor", "signora", "enel", "eni", "iren", "edison", "sorgenia", "plenitude", "fornitore", "serve", "servono", "ore", "entro", "grazie"}
    parole = [w for w in re.findall(r"[a-zàèéìòù']{3,}", (seg.get("testo") or "").lower()) if w not in stop]
    if not parole:
        return []
    out, visti = [], set()
    for c in await _clienti_candidati():
        cogn = (c.get("cognome") or "").lower().split()
        nome = (c.get("nome") or "").lower().split()
        bc = max((difflib.SequenceMatcher(None, w, p).ratio() for w in parole for p in cogn), default=0.0)
        bn = max((difflib.SequenceMatcher(None, w, p).ratio() for w in parole for p in nome), default=0.0)
        if bc < 0.8:
            continue
        chiave = (" ".join(cogn), " ".join(nome))
        if chiave in visti:
            continue
        visti.add(chiave)
        out.append({"id": c["id"], "cognome": c.get("cognome"), "nome": c.get("nome"), "telefono": c.get("telefono"), "lavorazione": c.get("lavorazione"), "score": round(bc + 0.5 * bn, 2)})
    out.sort(key=lambda x: -x["score"])
    return out[:8]


@router.post("/switcho/segnalazioni/{seg_id}/abbina")
async def abbina(seg_id: str, input: AbbinaInput, user: dict = Depends(require_addetto)):
    db = _d["db"]
    seg = await db.switcho_segnalazioni.find_one({"id": seg_id}, {"_id": 0})
    if not seg:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata")
    c = await db.clients.find_one({"id": input.client_id}, {"_id": 0})
    if not c:
        raise HTTPException(status_code=404, detail="Cliente non trovato")
    esito = await _applica(seg, c, user_name=f"Switcho (abbinato da {user['name']})") if seg["categoria"] != "altro" else {
        "client_id": c["id"], "client_name": f"{c.get('cognome', '')} {c.get('nome', '')}".strip(), "store_id": c.get("venditore_id"), "azioni": ["abbinato"], "documenti_disponibili": [], "avviso_cliente": None}
    store = await db.stores.find_one({"id": c.get("venditore_id")}, {"_id": 0, "nome": 1})
    esito["negozio"] = (store or {}).get("nome", "-")
    esito["abbinato_da"] = user["name"]
    await db.switcho_segnalazioni.update_one({"id": seg_id}, {"$set": esito})
    return {**seg, **esito}


class CategoriaInput(BaseModel):
    categoria: str


@router.post("/switcho/segnalazioni/{seg_id}/categoria")
async def cambia_categoria(seg_id: str, input: CategoriaInput, user: dict = Depends(require_addetto)):
    if input.categoria not in CATEGORIE:
        raise HTTPException(status_code=400, detail="Categoria non valida")
    db = _d["db"]
    seg = await db.switcho_segnalazioni.find_one({"id": seg_id}, {"_id": 0})
    if not seg:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata")
    upd = {"categoria": input.categoria, "categoria_label": LABEL[input.categoria], "corretta_da": user["name"]}
    if seg.get("client_id") and input.categoria != "altro":
        c = await db.clients.find_one({"id": seg["client_id"]}, {"_id": 0})
        if c:
            upd.update(await _applica({**seg, **upd}, c, user_name=f"Switcho (corretto da {user['name']})"))
    await db.switcho_segnalazioni.update_one({"id": seg_id}, {"$set": upd})
    return {**seg, **upd}


@router.post("/switcho/segnalazioni/{seg_id}/chiudi")
async def chiudi(seg_id: str, user: dict = Depends(require_addetto)):
    res = await _d["db"].switcho_segnalazioni.update_one({"id": seg_id}, {"$set": {"stato": "chiusa", "chiusa_da": user["name"], "chiusa_at": _now().isoformat()}})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata")
    return {"status": "ok"}


@router.post("/switcho/segnalazioni/{seg_id}/avvisa-cliente")
async def avvisa_cliente(seg_id: str, user: dict = Depends(require_addetto)):
    """Manda (o rimanda) al cliente, dal suo negozio, l'avviso di confermare il link."""
    db = _d["db"]
    seg = await db.switcho_segnalazioni.find_one({"id": seg_id}, {"_id": 0})
    if not seg or not seg.get("client_id"):
        raise HTTPException(status_code=404, detail="Segnalazione senza cliente")
    c = await db.clients.find_one({"id": seg["client_id"]}, {"_id": 0})
    if not c or not c.get("telefono"):
        raise HTTPException(status_code=400, detail="Cliente senza telefono")
    store = await db.stores.find_one({"id": c.get("venditore_id")}, {"_id": 0})
    sess = await _d["wa_sessione_negozio"](store)
    msg = _d["store_msg"](store, "msg_conferma_link", nome=c.get("nome", ""), fornitore=seg.get("fornitore") or "il fornitore")
    await _d["wa_send"](c["telefono"], msg, session=sess, tipo="conferma_link", client_id=c["id"])
    await db.clients.update_one({"id": c["id"]}, {"$set": {"conferma_link_sent_at": _now().isoformat()}})
    await db.switcho_segnalazioni.update_one({"id": seg_id}, {"$set": {"avviso_cliente": {"ok": True, "at": _now().isoformat(), "session": sess, "da": user["name"]}},
                                                              "$push": {"azioni": f"WhatsApp al cliente inviato da {user['name']}"}})
    return {"status": "ok"}


@router.post("/switcho/segnalazioni/{seg_id}/richiedi-documenti")
async def richiedi_documenti(seg_id: str, user: dict = Depends(require_addetto)):
    """Chiede al cliente, dal suo negozio, di inviare bollette/documenti (testo msg_bollette del negozio)."""
    db = _d["db"]
    seg = await db.switcho_segnalazioni.find_one({"id": seg_id}, {"_id": 0})
    if not seg or not seg.get("client_id"):
        raise HTTPException(status_code=404, detail="Segnalazione senza cliente")
    c = await db.clients.find_one({"id": seg["client_id"]}, {"_id": 0})
    if not c or not c.get("telefono"):
        raise HTTPException(status_code=400, detail="Cliente senza telefono")
    store = await db.stores.find_one({"id": c.get("venditore_id")}, {"_id": 0})
    sess = await _d["wa_sessione_negozio"](store)
    msg = _d["store_msg"](store, "msg_bollette", nome=c.get("nome", ""))
    await _d["wa_send"](c["telefono"], msg, session=sess, tipo="richiesta_documenti", client_id=c["id"])
    await db.clients.update_one({"id": c["id"]}, {"$set": {"bollette_msg_sent_at": _now().isoformat()}})
    await db.switcho_segnalazioni.update_one({"id": seg_id}, {"$set": {"richiesta_documenti": {"at": _now().isoformat(), "da": user["name"], "session": sess}},
                                                              "$push": {"azioni": f"Richiesta documenti al cliente inviata da {user['name']}"}})
    return {"status": "ok"}


async def chiudi_per_pratica(client_id: str, nuovo_stato: str, da: str = "") -> int:
    """Quando la pratica va a Cambio effettuato/Rinnovato, chiude le segnalazioni Switcho aperte di quel cliente."""
    if nuovo_stato not in ("cambio_effettuato", "rinnovato"):
        return 0
    res = await _d["db"].switcho_segnalazioni.update_many({"client_id": client_id, "stato": "aperta"},
                                                           {"$set": {"stato": "chiusa", "chiusa_at": _now().isoformat(), "chiusa_da": f"automatico ({nuovo_stato}{', ' + da if da else ''})"},
                                                            "$push": {"azioni": f"chiusa automaticamente: pratica → {nuovo_stato}"}})
    return res.modified_count


_GRUPPO_SESS_CACHE: dict = {}


async def _sessione_per_gruppo(jid: str, preferita: str | None) -> str:
    """Numero da usare per scrivere nel gruppo: deve essere collegato ED essere membro del gruppo (altrimenti WhatsApp risponde 'forbidden')."""
    import time
    cache = _GRUPPO_SESS_CACHE.get(jid)
    if cache and time.time() - cache["at"] < 600:
        return cache["sess"]
    try:
        async with httpx.AsyncClient(timeout=10) as http_client:
            st = (await http_client.get(f"{_d['WA_SERVICE']}/status", headers=_d["wa_headers"]())).json()
            connesse = [s["session"] for s in st.get("sessions", []) if s.get("connected")]
            ordine = ([preferita] if preferita in connesse else []) + [s for s in connesse if s != preferita]
            for sid in ordine:
                try:
                    g = (await http_client.get(f"{_d['WA_SERVICE']}/groups", params={"session": sid}, headers=_d["wa_headers"]())).json()
                except Exception:
                    continue
                if any(x.get("id") == jid for x in g.get("groups", [])):
                    _GRUPPO_SESS_CACHE[jid] = {"at": time.time(), "sess": sid}
                    return sid
    except Exception:
        pass
    return preferita or "default"


async def _invia_gruppo(testo: str, media: list | None = None) -> dict:
    c = await cfg()
    if not c.get("gruppo_jid"):
        raise HTTPException(status_code=400, detail="ID gruppo Switcho non configurato (Impostazioni Switcho)")
    preferita = c.get("session_risposta") or await _d["store_id_by_name"]("Sondrio") or None
    sess = await _sessione_per_gruppo(c["gruppo_jid"], preferita)
    payload = {"phone": c["gruppo_jid"], "message": testo, "session": sess}
    if media:
        payload["media"] = media
    try:
        async with httpx.AsyncClient(timeout=60) as http_client:
            resp = await http_client.post(f"{_d['WA_SERVICE']}/send", json=payload, headers=_d["wa_headers"]())
        data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Servizio WhatsApp non raggiungibile: {e}")
    ok = resp.status_code == 200 and bool(data.get("success"))
    err = None if ok else (data.get("error") or {413: "Allegati troppo grandi per il microservizio WhatsApp: aggiorna service.js su Railway (limite 40 MB)", 404: "Il microservizio WhatsApp su Railway è vecchio: aggiorna service.js"}.get(resp.status_code) or f"Invio fallito (HTTP {resp.status_code})")
    if not ok and "forbidden" in str(err).lower():
        _GRUPPO_SESS_CACHE.pop(c["gruppo_jid"], None)
        err = f"Il numero '{sess}' non è membro del gruppo Switcho (forbidden): aggiungilo al gruppo o imposta un altro numero in Impostazioni Switcho"
    await _d["db"].wa_log.insert_one({"id": str(uuid.uuid4()), "phone": c["gruppo_jid"], "session": sess, "message": testo[:1000], "tipo": "switcho_gruppo",
                                      "at": _now().isoformat(), "ok": ok, "error": err, "media": len(media or [])})
    if not ok:
        raise HTTPException(status_code=502, detail=err)
    return data


class RispondiInput(BaseModel):
    testo: str
    attachment_ids: list[str] = []


@router.post("/switcho/segnalazioni/{seg_id}/rispondi")
async def rispondi(seg_id: str, input: RispondiInput, user: dict = Depends(require_addetto)):
    """Risponde nel gruppo Switcho (dal numero di Sondrio) con testo e/o documenti del cliente."""
    import base64
    db = _d["db"]
    seg = await db.switcho_segnalazioni.find_one({"id": seg_id}, {"_id": 0})
    if not seg:
        raise HTTPException(status_code=404, detail="Segnalazione non trovata")
    media = []
    ammessi = set(await _client_ids_persona(seg["client_id"])) if seg.get("client_id") else None
    scartati = []
    for att in await db.attachments.find({"id": {"$in": input.attachment_ids}, "is_deleted": False}, {"_id": 0}).to_list(20):
        if ammessi is not None and att.get("client_id") not in ammessi:
            scartati.append(f"{att.get('original_filename')}: appartiene a un altro cliente")
            continue
        try:
            data, ct = _d["get_object"](att["storage_path"])
        except Exception as e:
            scartati.append(f"{att.get('original_filename')}: file non leggibile ({e})")
            continue
        media.append({"filename": att.get("original_filename") or "documento", "mimetype": att.get("content_type") or ct, "base64": base64.b64encode(data).decode()})
    if input.attachment_ids and not media:
        raise HTTPException(status_code=400, detail="Nessun allegato inviabile: " + "; ".join(scartati or ["allegati non trovati"]))
    testo = input.testo.strip() or (f"Documenti di {seg.get('client_name')} in allegato." if media else "")
    if not testo and not media:
        raise HTTPException(status_code=400, detail="Scrivi un testo o seleziona almeno un documento")
    await _invia_gruppo(testo, media)
    await db.switcho_segnalazioni.update_one({"id": seg_id}, {"$set": {"risposta": {"testo": testo, "allegati": len(media), "da": user["name"], "at": _now().isoformat()}},
                                                              "$push": {"azioni": f"Risposta al gruppo da {user['name']} ({len(media)} allegati)" + (f" — scartati: {'; '.join(scartati)}" if scartati else "")}})
    return {"status": "ok", "allegati": len(media), "scartati": scartati}


# ---------- promemoria 48 ore ----------
async def avviso_silenzio() -> dict:
    """Cron mattutino (lun-sab): se dal gruppo Switcho non è arrivato nulla (nemmeno ignorato) dall'ultimo giorno lavorativo, WhatsApp all'amministrazione."""
    db = _d["db"]
    c = await cfg()
    if not c.get("attivo") or not c.get("avviso_silenzio"):
        return {"inviati": 0, "motivo": "disattivato"}
    oggi = datetime.now(ZoneInfo("Europe/Rome")).date()
    if oggi.weekday() == 6:
        return {"inviati": 0, "motivo": "domenica"}
    ieri = oggi - timedelta(days=2 if oggi.weekday() == 0 else 1)  # lunedì guarda il sabato
    ultimo = await db.switcho_inbox_log.find_one({}, {"_id": 0, "at": 1}, sort=[("at", -1)])
    ultimo_dt = datetime.fromisoformat(ultimo["at"]).astimezone(ZoneInfo("Europe/Rome")).date() if ultimo else None
    if ultimo_dt and ultimo_dt >= ieri:
        return {"inviati": 0, "ultimo": ultimo["at"]}
    key = f"switcho-silenzio-{oggi.isoformat()}"
    if await db.scadenze_alert_log.find_one({"key": key}):
        return {"inviati": 0, "motivo": "già avvisato oggi"}
    quando = f"dal {ultimo_dt.strftime('%d/%m')}" if ultimo_dt else "mai (nessun messaggio ricevuto finora)"
    testo = (f"⚠️ *Gruppo Switcho silenzioso*\nNessun messaggio è arrivato dal gruppo {quando}.\n"
             "Controlla: servizio WhatsApp su Railway attivo, numero Sondrio collegato e dentro al gruppo, ID gruppo impostato.\n"
             "Riepilogo Lavorazioni → Impostazioni Switcho → Diagnostica ricezione.")
    try:
        await _d["wa_send"](_d["numero_amministrazione"], testo, session=await _d["store_id_by_name"]("Sondrio") or "default", tipo="switcho_silenzio")
    except HTTPException as e:
        return {"inviati": 0, "errore": str(e.detail)}
    await db.scadenze_alert_log.insert_one({"id": str(uuid.uuid4()), "key": key, "sent_at": _now().isoformat()})
    return {"inviati": 1}


async def chiudi_conferma_link_scadute() -> dict:
    """Segnalazioni 'conferma link' (e 'da abbinare') aperte da oltre 7 giorni: si chiudono da sole come scadute, con ricontatto in agenda agli addetti se la pratica è ancora ferma."""
    db = _d["db"]
    limite = (_now() - timedelta(days=7)).isoformat()
    segs = await db.switcho_segnalazioni.find({"stato": "aperta", "at": {"$lte": limite}, "$or": [{"categoria": "conferma_link"}, {"client_id": None}]}, {"_id": 0}).to_list(2000)
    if not segs:
        return {"chiuse": 0}
    cfg_lav = await db.settings.find_one({"key": "lavorazioni_cfg"}, {"_id": 0})
    addetti = await db.users.find({"id": {"$in": ((cfg_lav or {}).get("value") or {}).get("addetti", [])}, "attivo": {"$ne": False}}, {"_id": 0, "id": 1}).to_list(50)
    oggi = _now().date().isoformat()
    ricontatti = 0
    for s in segs:
        ferma = False
        if s.get("client_id"):
            c = await db.clients.find_one({"id": s["client_id"]}, {"_id": 0, "lavorazione": 1})
            ferma = bool(c) and c.get("lavorazione") not in ("cambio_effettuato", "rinnovato", "annullato")
        if ferma and not s.get("promemoria_48h_at"):
            for u in addetti:
                await db.agenda_lavorazioni.insert_one({"id": str(uuid.uuid4()), "user_id": u["id"], "client_id": s["client_id"], "client_name": s.get("client_name"), "data": oggi,
                                                        "nota": "Switcho: conferma link scaduta da 7 giorni senza esito — ricontattare il cliente", "fatto": False, "origine": "switcho_7g", "created_at": _now().isoformat()})
            ricontatti += 1
        await db.switcho_segnalazioni.update_one({"id": s["id"]}, {"$set": {"stato": "chiusa", "chiusa_da": "automatica (scaduta 7 gg)", "chiusa_at": _now().isoformat()},
                                                                   "$push": {"azioni": "chiusa automaticamente dopo 7 giorni" + (" — ricontatto in agenda" if ferma else "")}})
    return {"chiuse": len(segs), "ricontatti_agenda": ricontatti}


async def promemoria_conferma_link() -> dict:
    """Segnalazioni 'conferma_link' aperte da oltre 48h: agenda + WhatsApp agli addetti, una volta sola."""
    db = _d["db"]
    limite = (_now() - timedelta(hours=48)).isoformat()
    segs = await db.switcho_segnalazioni.find({"stato": "aperta", "categoria": "conferma_link", "client_id": {"$ne": None},
                                               "at": {"$lte": limite}, "promemoria_48h_at": {"$in": [None]}}, {"_id": 0}).to_list(200)
    if not segs:
        return {"promemoria": 0}
    cfg_lav = await db.settings.find_one({"key": "lavorazioni_cfg"}, {"_id": 0})
    addetti = await db.users.find({"id": {"$in": ((cfg_lav or {}).get("value") or {}).get("addetti", [])}, "attivo": {"$ne": False}}, {"_id": 0}).to_list(50)
    oggi = _now().date().isoformat()
    righe = []
    for s in segs:
        c = await db.clients.find_one({"id": s["client_id"]}, {"_id": 0, "lavorazione": 1})
        if not c or c.get("lavorazione") in ("cambio_effettuato", "rinnovato", "annullato"):
            await db.switcho_segnalazioni.update_one({"id": s["id"]}, {"$set": {"promemoria_48h_at": _now().isoformat(), "promemoria_skip": True}})
            continue
        righe.append(f"• {s['client_name']} ({s.get('negozio', '-')}, {s.get('fornitore') or 'fornitore'})")
        for u in addetti:
            await db.agenda_lavorazioni.insert_one({"id": str(uuid.uuid4()), "user_id": u["id"], "client_id": s["client_id"], "client_name": s["client_name"], "data": oggi,
                                                    "nota": f"Switcho: conferma link {s.get('fornitore') or ''} richiesta da oltre 48h e non chiusa — ricontattare il cliente", "fatto": False,
                                                    "origine": "switcho_48h", "created_at": _now().isoformat()})
        await db.switcho_segnalazioni.update_one({"id": s["id"]}, {"$set": {"promemoria_48h_at": _now().isoformat()}, "$push": {"azioni": "promemoria 48h agli addetti"}})
    if righe:
        testo = "⏰ Switcho: pratiche in attesa di conferma link da oltre 48 ore e non ancora chiuse:\n" + "\n".join(righe) + "\nRicontatta i clienti: le trovi in agenda nel Riepilogo Lavorazioni."
        for u in addetti:
            if u.get("telefono"):
                try:
                    await _d["wa_send"](u["telefono"], testo, session=(u.get("store_ids") or ["default"])[0], tipo="switcho_48h")
                except Exception as e:
                    logger.warning(f"promemoria 48h a {u['name']} fallito: {e}")
    return {"promemoria": len(righe)}


# ---------- configurazione (admin) ----------
class CfgInput(BaseModel):
    gruppo_jid: str = ""
    mittente: str = ""
    session_risposta: str = ""
    auto_avviso_cliente: bool = True
    attivo: bool = True
    ignora_mittenti: str = ""
    auto_risposta_gruppo: bool = True
    auto_documenti_gruppo: bool = True
    avviso_silenzio: bool = True
    grazie_documenti: bool = True


@router.get("/switcho/config")
async def get_config(user: dict = Depends(require_addetto)):
    c = await cfg()
    db = _d["db"]
    c["messaggi_ricevuti"] = await db.switcho_messaggi.count_documents({})
    c["ultimo_messaggio"] = await db.switcho_messaggi.find_one({}, {"_id": 0, "at": 1, "origine": 1, "testo": 1}, sort=[("ricevuto_at", -1)])
    c["webhook_url"] = "/api/whatsapp/inbox"
    return c


@router.put("/switcho/config")
async def put_config(input: CfgInput, user: dict = Depends(require_addetto)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Solo amministratore")
    val = input.model_dump()
    val["gruppo_jid"] = pulisci_jid_gruppo(val.get("gruppo_jid"))
    await _d["db"].settings.update_one({"key": "switcho_cfg"}, {"$set": {"value": val}}, upsert=True)
    return await cfg()


@router.get("/switcho/gruppi")
async def gruppi(user: dict = Depends(require_addetto)):
    """Gruppi WhatsApp della sessione di risposta (Sondrio): serve a trovare l'ID del gruppo Switcho."""
    c = await cfg()
    sess = c.get("session_risposta") or await _d["store_id_by_name"]("Sondrio") or "default"
    try:
        async with httpx.AsyncClient(timeout=30) as http_client:
            resp = await http_client.get(f"{_d['WA_SERVICE']}/groups", params={"session": sess}, headers=_d["wa_headers"]())
        data = resp.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Servizio WhatsApp non raggiungibile: {e}")
    if resp.status_code == 404:
        raise HTTPException(status_code=502, detail="Il microservizio WhatsApp non è ancora aggiornato (manca /groups): ridistribuiscilo su Railway")
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=data.get("error", "Errore servizio WhatsApp"))
    return data


@router.get("/switcho/snippet")
async def snippet(user: dict = Depends(require_addetto)):
    """File COMPLETO whatsapp-service/service.js da mettere su Railway (sostituisce tutto il file)."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "whatsapp-service", "service.js")
    try:
        with open(path, encoding="utf-8") as f:
            codice = f.read()
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"service.js non trovato: {e}")
    return {"istruzioni": "Questo è il file service.js COMPLETO: su GitHub sostituisci TUTTO il contenuto del file (o usa 'Scarica service.js' e caricalo con Add file → Upload files). Su Railway devono esserci le variabili CRM_URL (indirizzo del gestionale pubblicato, senza / finale), CRM_WEBHOOK_SECRET (uguale a WEBHOOK_CRON_SECRET), WA_API_KEY e AUTH_INFO_PATH=/data. Poi qui premi 'Trova gruppi'.",
            "codice": codice, "righe": codice.count("\n") + 1}
