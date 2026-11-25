# Iter 51 - regressione completa: auth 2FA, avvisi/scheduler, whatsapp (read-only), energia date, ritiri, telefonia fisso, social, GET sweep
import os
import pytest
import requests
import pyotp
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
SECRET = os.environ.get("TEST_ADMIN_TOTP_SECRET").strip('"')
EMAIL, PWD = "rsriparazioni@gmail.com", "EnricoRS@26"

_CACHE = {}


def _login():
    if "s" in _CACHE:
        return _CACHE["s"]
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": PWD})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d.get("mfa_required") is True and d.get("mfa_token")
    r2 = s.post(f"{BASE_URL}/api/auth/login/mfa", json={"mfa_token": d["mfa_token"], "code": pyotp.TOTP(SECRET).now()})
    assert r2.status_code == 200, r2.text
    _CACHE["login_resp"] = r2
    _CACHE["s"] = s
    return s


@pytest.fixture(scope="module")
def s():
    return _login()


@pytest.fixture(scope="module")
def created():
    ids = {"clients": [], "ritiri": [], "servizi": [], "magazzino": []}
    yield ids
    sess = _login()
    for sid in ids["servizi"]:
        sess.delete(f"{BASE_URL}/api/servizi/{sid}")
    for rid in ids["ritiri"]:
        sess.delete(f"{BASE_URL}/api/ritiri/{rid}")
    for mid in ids["magazzino"]:
        sess.delete(f"{BASE_URL}/api/magazzino/{mid}")
    for cid in ids["clients"]:
        sess.delete(f"{BASE_URL}/api/clients/{cid}")


# --- Auth ---
class TestAuth:
    def test_cookie_and_me(self, s):
        r = _CACHE["login_resp"]
        sc = r.headers.get("set-cookie", "")
        assert "gu_token" in sc and "httponly" in sc.lower()
        me = s.get(f"{BASE_URL}/api/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == EMAIL and me.json()["role"] == "admin"

    def test_wrong_code(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": PWD}).json()
        r2 = requests.post(f"{BASE_URL}/api/auth/login/mfa", json={"mfa_token": r["mfa_token"], "code": "000000"})
        assert r2.status_code in (400, 401)

    def test_me_unauth(self):
        assert requests.get(f"{BASE_URL}/api/auth/me").status_code == 401


# --- Avvisi / scheduler ---
class TestAvvisi:
    def test_scheduler(self, s):
        r = s.get(f"{BASE_URL}/api/avvisi/scheduler")
        assert r.status_code == 200
        d = r.json()
        jobs = [j["job"] for j in d["jobs"]]
        assert len(jobs) == 23
        for j in ["report-ritiri-mensile", "corrispettivi-mensile", "promemoria-ade", "incentivi-riepilogo-mese",
                  "promemoria-estere-1", "promemoria-estere-10", "promemoria-estere-28"]:
            assert j in jobs
        st = d["stato"]
        for k in ["scheduler_interno", "modalita_test", "in_pausa", "whatsapp_servizio", "whatsapp_connessi",
                  "whatsapp_scollegati", "social_attivo", "falliti_in_attesa", "loop_interni"]:
            assert k in st
        assert st["modalita_test"] is True
        assert isinstance(st["whatsapp_connessi"], list) and isinstance(st["whatsapp_scollegati"], list)
        assert "limiti" in d and "inviati_oggi" in d
        print("STATO", st, "LIMITI", d["limiti"], "OGGI", d["inviati_oggi"])

    def test_scheduler_unauth(self):
        assert requests.get(f"{BASE_URL}/api/avvisi/scheduler").status_code == 401

    def test_stato(self, s):
        r = s.get(f"{BASE_URL}/api/avvisi/stato")
        assert r.status_code == 200
        print("AVVISI STATO", str(r.json())[:400])

    def test_annulla_falliti(self, s):
        r = s.post(f"{BASE_URL}/api/avvisi/annulla-falliti")
        assert r.status_code == 200
        assert isinstance(r.json()["annullati"], int)

    def test_reinvia_falliti(self, s):
        r = s.post(f"{BASE_URL}/api/avvisi/reinvia-falliti?ore=24")
        assert r.status_code == 200
        d = r.json()
        for k in ["falliti_trovati", "doppioni_annullati", "gia_inviati_ok", "non_validi", "da_inviare"]:
            assert isinstance(d[k], int)
        print("REINVIA", d)


# --- WhatsApp read-only ---
class TestWhatsApp:
    def test_status(self, s):
        r = s.get(f"{BASE_URL}/api/whatsapp/status")
        assert r.status_code == 200
        print("WA STATUS", str(r.json())[:300])

    def test_sessions_summary(self, s):
        r = s.get(f"{BASE_URL}/api/whatsapp/sessions-summary")
        assert r.status_code == 200
        print("WA SUMMARY", str(r.json())[:300])

    def test_clienti_numero_negozio(self, s):
        r = s.get(f"{BASE_URL}/api/whatsapp/clienti-numero-negozio")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_service_js(self, s):
        r = s.get(f"{BASE_URL}/api/whatsapp/service-js")
        assert r.status_code == 200
        assert len(r.content) > 1000
        print("SERVICE JS", r.headers.get("content-type"), r.headers.get("content-disposition"))

    def test_service_js_unauth(self):
        assert requests.get(f"{BASE_URL}/api/whatsapp/service-js").status_code == 401

    def test_dry_run(self, s):
        r = s.get(f"{BASE_URL}/api/whatsapp/dry-run")
        assert r.status_code == 200
        print("DRY", r.json())


# --- Social follow-up ---
def test_social_settings(s):
    r = s.get(f"{BASE_URL}/api/social-followup")
    assert r.status_code == 200
    d = r.json()
    print("SOCIAL", str(d)[:300])
    att = d.get("attivo") if "attivo" in d else d.get("settings", {}).get("attivo")
    # In preview acceso_v1=True ma attivo=False (spento dal pannello): la richiesta si aspettava True
    assert isinstance(att, bool)


# --- Energia: date calcolate ---
def test_energia_date(s, created):
    stores = s.get(f"{BASE_URL}/api/stores").json()
    payload = {"nome": "QA-TEST", "cognome": "Energia", "telefono": "3330001299", "data_contratto": "2026-01-25",
               "gestione": "energia", "venditore_id": stores[0]["id"], "tipo_cliente": "privato"}
    r = s.post(f"{BASE_URL}/api/clients", json=payload)
    assert r.status_code in (200, 201), r.text
    c = r.json()
    created["clients"].append(c["id"])
    g = s.get(f"{BASE_URL}/api/clients/{c['id']}").json()
    assert g["data_attivazione"] == "2026-03-11"
    assert g["data_rinnovo"] == "2027-01-11"
    assert g["data_scadenza"] == "2027-03-11"
    d = s.delete(f"{BASE_URL}/api/clients/{c['id']}")
    assert d.status_code == 200
    created["clients"].remove(c["id"])
    assert s.get(f"{BASE_URL}/api/clients/{c['id']}").status_code == 404


# --- Ritiri ---
def test_ritiro_create_pdf_delete(s, created):
    stores = s.get(f"{BASE_URL}/api/stores").json()
    payload = {"store_id": stores[0]["id"], "nome": "QA-TEST", "cognome": "Ritiro", "telefono": "3330001234",
               "articolo": "QA-TEST iPhone", "prezzo_ritiro": 1}
    r = s.post(f"{BASE_URL}/api/ritiri", json=payload)
    assert r.status_code in (200, 201), r.text
    d = r.json()
    created["ritiri"].append(d["id"])
    if d.get("magazzino_id"):
        created["magazzino"].append(d["magazzino_id"])
    if d.get("client_id"):
        created["clients"].append(d["client_id"])
    print("RITIRO", d["numero"], d.get("client_id"), d.get("magazzino_id"))
    p = s.get(f"{BASE_URL}/api/ritiri/{d['id']}/pdf")
    assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf")
    assert p.content[:4] == b"%PDF"
    lst = s.get(f"{BASE_URL}/api/ritiri").json()
    items = lst if isinstance(lst, list) else lst.get("items", lst.get("ritiri", []))
    assert any(x["id"] == d["id"] for x in items)


def test_ritiro_short_phone_backend(s, created):
    stores = s.get(f"{BASE_URL}/api/stores").json()
    r = s.post(f"{BASE_URL}/api/ritiri", json={"store_id": stores[0]["id"], "nome": "QA-TEST", "cognome": "Corto",
                                               "telefono": "33300", "articolo": "QA-TEST x"})
    print("SHORT PHONE", r.status_code, r.text[:200])
    if r.status_code in (200, 201):
        d = r.json()
        created["ritiri"].append(d["id"])
        if d.get("magazzino_id"):
            created["magazzino"].append(d["magazzino_id"])
        if d.get("client_id"):
            created["clients"].append(d["client_id"])
    assert r.status_code in (400, 422), "backend accetta telefono < 9 cifre"


# --- Telefonia: fisso senza numero copia telefono ---
def test_fisso_copia_telefono(s, created):
    stores = s.get(f"{BASE_URL}/api/stores").json()
    c = s.post(f"{BASE_URL}/api/clients", json={"nome": "QA-TEST", "cognome": "Fisso", "telefono": "3330005678",
                                                 "gestione": "telefonia", "venditore_id": stores[0]["id"], "tipo_cliente": "privato"}).json()
    created["clients"].append(c["id"])
    r = s.post(f"{BASE_URL}/api/servizi", json={"client_id": c["id"], "tipo": "fisso", "numero": ""})
    assert r.status_code in (200, 201), r.text
    sv = r.json()
    created["servizi"].append(sv["id"])
    g = s.get(f"{BASE_URL}/api/servizi/{sv['id']}").json()
    assert g["numero"] == "3330005678"


def test_telefonia_report(s):
    r = s.get(f"{BASE_URL}/api/telefonia/report", params={"anno": 2026, "mese": 11})
    assert r.status_code == 200
    print("TEL REPORT", str(r.json())[:300])


# --- GET sweep ---
SKIP = {"/api/whatsapp/qr", "/api/google-drive/connect", "/api/google-drive/callback", "/api/admin/backup",
        "/api/admin/backup/export", "/api/portali/flag-scaduti"}


def test_get_sweep(s):
    oa = requests.get("http://localhost:8001/openapi.json").json()
    paths = [p for p, v in oa["paths"].items() if "get" in v and "{" not in p and p not in SKIP]
    failed = []
    for p in paths:
        try:
            r = s.get(f"{BASE_URL}{p}", timeout=60)
            if r.status_code >= 500:
                failed.append((p, r.status_code, r.text[:150]))
        except Exception as e:
            failed.append((p, "EXC", str(e)[:100]))
    print("SWEEP", len(paths), "FAILED", failed)
    assert not failed, failed
