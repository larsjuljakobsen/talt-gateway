"""Tests med falske modelservere og et selvlavet login. Kør: pytest -q"""
import json
import os
import socket
import struct
import tempfile
import threading
import time
import uuid

import jwt
import pytest
import uvicorn
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI, Request

# ---------- falske modeller og falsk identitetsløsning ----------
fake = FastAPI()
CALLS = {"stt": [], "llm": []}
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWK = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
JWK.update({"kid": "k1", "use": "sig", "alg": "RS256"})
LLM_REPLY = {"text": None}


@fake.post("/v1/audio/transcriptions")
async def f_stt(req: Request):
    form = await req.form()
    CALLS["stt"].append({k: form[k] for k in form if k != "file"})
    return {"text": "øh så skal vi lige have mødet flyttet til klokken syv", "language": "danish", "duration": 3.2,
            "segments": [{"end": 3.1}]}


@fake.post("/v1/chat/completions")
async def f_llm(req: Request):
    b = await req.json()
    CALLS["llm"].append(b)
    user = b["messages"][1]["content"]
    raw = user.split("<<<\n", 1)[1].rsplit("\n>>>", 1)[0] if "<<<" in user else user
    out = LLM_REPLY["text"] or ("<think>overvejer</think>" + raw.replace("øh ", "").capitalize() + ".")
    return {"model": b["model"], "choices": [{"message": {"content": out}}]}


@fake.get("/jwks")
async def f_jwks():
    return {"keys": [JWK]}


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


PORT = free_port()
threading.Thread(target=lambda: uvicorn.run(fake, host="127.0.0.1", port=PORT, log_level="warning"), daemon=True).start()
for _ in range(50):
    try:
        socket.create_connection(("127.0.0.1", PORT), timeout=0.2).close(); break
    except OSError:
        time.sleep(0.1)

os.environ.update({
    "AUTH_MODE": "none", "DATA_PATH": os.path.join(tempfile.mkdtemp(), "t.db"),
    "STT_URL": f"http://127.0.0.1:{PORT}/v1", "LLM_URL": f"http://127.0.0.1:{PORT}/v1", "LLM_MODEL": "gemma4:26b",
})
from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.auth import Auth  # noqa: E402
from app.clean import audio_seconds, suspicious_clean  # noqa: E402

client = TestClient(main.app)


def wav(seconds=2.0, rate=16000):
    data = b"\x01\x00" * int(seconds * rate)
    return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + \
        b"data" + struct.pack("<I", len(data)) + data


@pytest.fixture(autouse=True)
def reset():
    LLM_REPLY["text"] = None
    CALLS["stt"].clear(); CALLS["llm"].clear()


def test_health_and_config():
    assert client.get("/health").json()["ok"]
    c = client.get("/api/config").json()
    assert c["branding"]["product_name"] == "Talt" and any(s["id"] == "normal" for s in c["styles"])
    assert "DigitalViden" in c["notice"]


def test_audio_seconds():
    assert abs(audio_seconds(wav(2.5)) - 2.5) < 0.01
    assert audio_seconds(b"noget andet") is None


def test_transcribe_cleans_and_strips_thinking():
    r = client.post("/api?a=transcribe&mode=normal&lang=da", content=wav(), headers={"content-type": "audio/wav"})
    d = r.json()
    assert r.status_code == 200, d
    assert d["text"].startswith("Så skal vi") and "<think>" not in d["text"]
    assert CALLS["stt"][0]["language"] == "da" and CALLS["stt"][0]["response_format"] == "verbose_json"
    assert CALLS["llm"][0]["model"] == "gemma4:26b"
    assert d["ai"] == {"system": "Talt Gateway", "kind": "cleanup", "generated": False}


def test_verbatim_skips_llm():
    d = client.post("/api?a=transcribe&mode=verbatim", content=wav(), headers={"content-type": "audio/wav"}).json()
    assert d["text"].startswith("øh") and not CALLS["llm"]


def test_meta_answer_falls_back_to_raw():
    LLM_REPLY["text"] = "Beklager, lydkvaliteten er for dårlig til at jeg kan rense transskriptionen."
    d = client.post("/api?a=transcribe", content=wav(), headers={"content-type": "audio/wav"}).json()
    assert d["text"].startswith("øh så skal vi")
    assert suspicious_clean("hej med dig", "Her er teksten: hej med dig", "normal") == "meta"


def test_chunks_and_finish():
    sid = str(uuid.uuid4())
    for seq in range(3):
        r = client.post(f"/api?a=stt&sid={sid}&seq={seq}&lang=da", content=wav(10), headers={"content-type": "audio/wav"})
        assert r.status_code == 200 and r.json()["spoken"] == "da"
    assert not CALLS["llm"]
    raw = "øh så skal vi lige have mødet flyttet til klokken syv " * 3
    d = client.post("/api?a=finish", json={"sid": sid, "text": raw, "mode": "normal", "spoken": "da"}).json()
    assert d["ok"] and d["text"].startswith("Så skal vi") and len(CALLS["llm"]) == 1
    # Teksten må ikke være længere end det, der kan være sagt
    r = client.post("/api?a=finish", json={"sid": sid, "text": "x" * 5000})
    assert r.status_code == 413 and r.json()["code"] == "too_long"
    # Ukendt diktering
    r = client.post("/api?a=finish", json={"sid": str(uuid.uuid4()), "text": "hej"})
    assert r.status_code == 400


def test_bad_chunk():
    r = client.post("/api?a=stt&sid=abc&seq=0", content=wav(), headers={"content-type": "audio/wav"})
    assert r.status_code == 400 and r.json()["code"] == "bad_chunk"


def test_rewrite_in_one_call():
    sel = "Vi ses i morgen.".encode()
    r = client.post(f"/api?a=transcribe&mode=rewrite&sel_len={len(sel)}", content=sel + wav(), headers={"content-type": "audio/wav"})
    d = r.json()
    assert d["instruction"].startswith("øh") and "Markeret tekst" in CALLS["llm"][0]["messages"][1]["content"]
    assert d["ai"]["kind"] == "rewrite" and d["ai"]["generated"] is True


def test_condense_and_rewrite_json():
    d = client.post("/api?a=condense", json={"text": "Vi aftalte at flytte mødet. " * 5, "title": "Møde"}).json()
    assert d["ok"] and d["text"] and d["ai"]["kind"] == "summary" and d["ai"]["generated"] is True
    d = client.post("/api?a=rewrite", json={"text": "hej", "instruction": "gør det formelt"}).json()
    assert d["ok"] and d["ai"]["generated"] is True
    assert "kunstig intelligens" in client.get("/api/config").json()["ai_notice"]


def test_admin_settings_styles_and_branding():
    s = client.get("/admin/api/settings").json()["settings"]
    s["styles_enabled"] = ["normal", "mail"]
    s["custom_styles"] = [{"id": "journal", "name": "Journalnotat", "instruction": "Skriv som et kort journalnotat."}]
    s["branding"]["product_name"] = "Region Nordjylland Diktering"
    s["vocab"] = "Aalborg Universitetshospital"
    s["llm_key"] = "hemmelig-noegle-1234"
    r = client.put("/admin/api/settings", json=s)
    assert r.status_code == 200
    pub = r.json()["settings"]
    assert pub["llm_key"] == "••••1234"
    # En maskeret nøgle overskriver ikke den rigtige
    client.put("/admin/api/settings", json=pub)
    assert main.store.settings()["llm_key"] == "hemmelig-noegle-1234"
    c = client.get("/api/config").json()
    ids = [x["id"] for x in c["styles"]]
    assert ids == ["normal", "mail", "custom:journal"] and c["branding"]["product_name"] == "Region Nordjylland Diktering"
    client.post("/api?a=transcribe&mode=custom:journal", content=wav(), headers={"content-type": "audio/wav"})
    sysmsg = CALLS["llm"][-1]["messages"][0]["content"]
    assert "journalnotat" in sysmsg and "Aalborg Universitetshospital" in sysmsg
    assert CALLS["llm"][-1].get("model") == "gemma4:26b"
    # Slået fra stil falder tilbage til Naturlig
    client.post("/api?a=transcribe&mode=prompt", content=wav(), headers={"content-type": "audio/wav"})
    assert "AI-assistent" not in CALLS["llm"][-1]["messages"][0]["content"]
    bad = client.put("/admin/api/settings", json={"custom_styles": [{"id": "Æ ø", "name": "x"}]})
    assert bad.status_code == 400


def test_stats_have_no_content():
    d = client.get("/admin/api/stats").json()
    assert d["days"] and all(set(r) == {"day", "kind", "count", "audio_minutes", "errors", "raw_fallbacks", "avg_ms"} for r in d["days"])


def test_admin_test_endpoint():
    d = client.post("/admin/api/test").json()
    assert d["stt"]["ok"] and d["llm"]["ok"]


def test_backend_down_gives_502():
    main.store.update({"llm_url": "http://127.0.0.1:1/v1", "stt_url": "http://127.0.0.1:1/v1"})
    try:
        r = client.post("/api?a=transcribe", content=wav(), headers={"content-type": "audio/wav"})
        assert r.status_code == 502 and r.json()["code"] == "backend"
    finally:
        main.store.update({"llm_url": f"http://127.0.0.1:{PORT}/v1", "stt_url": f"http://127.0.0.1:{PORT}/v1"})


def test_oidc_roles():
    os.environ.update({"AUTH_MODE": "oidc", "OIDC_ISSUER": "https://login.example/tenant/v2.0", "OIDC_AUDIENCE": "api://talt,talt-id",
                       "OIDC_JWKS_URL": f"http://127.0.0.1:{PORT}/jwks"})
    old = main.auth
    main.auth = Auth()
    os.environ["AUTH_MODE"] = "none"
    try:
        def tok(roles, aud="api://talt", iss="https://login.example/tenant/v2.0", exp=3600):
            return jwt.encode({"iss": iss, "aud": aud, "exp": int(time.time()) + exp, "oid": "u1", "name": "Test", "roles": roles},
                              KEY, algorithm="RS256", headers={"kid": "k1"})
        h = lambda t: {"Authorization": "Bearer " + t}  # noqa: E731
        assert client.get("/api/config").status_code == 401
        assert client.get("/api/config", headers=h(tok([]))).status_code == 403
        assert client.get("/api/config", headers=h(tok(["Talt.User"]))).status_code == 200
        assert client.get("/admin/api/settings", headers=h(tok(["Talt.User"]))).status_code == 403
        assert client.get("/admin/api/settings", headers=h(tok(["Talt.Admin"]))).status_code == 200
        assert client.get("/api/config", headers=h(tok(["Talt.User"], aud="noget-andet"))).status_code == 401
        assert client.get("/api/config", headers=h(tok(["Talt.User"], iss="https://evil"))).status_code == 401
        assert client.get("/api/config", headers=h(tok(["Talt.User"], exp=-600))).status_code == 401
        # Bidder hører til den bruger, der sendte dem
        sid = str(uuid.uuid4())
        client.post(f"/api?a=stt&sid={sid}&seq=0", content=wav(5), headers={"content-type": "audio/wav", **h(tok(["Talt.User"]))})
        other = jwt.encode({"iss": "https://login.example/tenant/v2.0", "aud": "talt-id", "exp": int(time.time()) + 600, "oid": "u2",
                            "roles": ["Talt.User"]}, KEY, algorithm="RS256", headers={"kid": "k1"})
        r = client.post("/api?a=finish", json={"sid": sid, "text": "hej"}, headers=h(other))
        assert r.status_code == 400
        r = client.post("/api?a=finish", json={"sid": sid, "text": "hej med dig"}, headers=h(tok(["Talt.User"])))
        assert r.status_code == 200
    finally:
        main.auth = old


def test_non_ascii_key_rejected():
    assert client.put("/admin/api/settings", json={"llm_key": "nøgle"}).status_code == 400
