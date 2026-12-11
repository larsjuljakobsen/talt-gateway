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
    assert d["ai"] == {"system": "Talt", "provider": "Ikke oplyst", "kind": "cleanup", "generated": False}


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


# ---------- AI-forordningen ----------
from app import aiact  # noqa: E402

REFERAT = ("## Kort fortalt\nMødet handlede om budgettet for 2027, hvor driften ender 400.000 kr. over, og om licenser til Microsoft og Atlassian.\n\n"
           "## Beslutninger\n- Peter gennemgår licenserne inden fredag og kommer med et forslag til besparelser på mindst 10 %.\n- Kort linje")


def test_aimark_same_as_talts_own_service():
    """Faste prøver, som også ligger i Talts egen tjeneste (TypeScript og JavaScript). De tre skal give præcis det samme."""
    assert aiact.encode_mark("a1b2c3d4e5f6", "summary") == ("⁣‌​‍‍​‌‍⁠​‍⁠​​⁠⁠‌‌​"
                                                           "⁠‍‌‌⁠⁠‌‍⁠​‌‍⁣")
    assert aiact.encode_mark("00ff10203040", "answer") == ("⁣‌⁠​​​​⁠⁠⁠⁠​‌​​​‍​​"
                                                          "​⁠​​‌​​​‍‍​⁠⁣")
    t = ("## Kort fortalt\nMødet handlede om budgettet for 2027, hvor driften ender 400.000 kr. over, og om licenser til Microsoft og Atlassian — ½ år før tid.\n"
         "- Ingen\n\n- Peter gennemgår licenserne inden fredag og kommer med et forslag til besparelser på mindst 10 %.")
    w = aiact.watermark(t, "a1b2c3d4e5f6", "summary")
    assert aiact.fingerprints(w) == ["02eda79bc21668db4c8b257a", "a059e3081f6430137cc0dc62", "b2358a50ed53315868ed0905"]
    assert aiact.decode_marks(w) == [{"id": "a1b2c3d4e5f6", "kind": "summary"}] and aiact.strip(w) == t
    assert len(aiact.MARK_RE.findall(w)) == 2 and "## Kort fortalt⁣" not in w and "Ingen⁣" not in w
    assert aiact.decode_marks(w.replace("⁣‌", "⁣‍")) == []            # et ødelagt mærke afvises
    assert aiact.strip("👨‍👩‍👧 familie") == "👨‍👩‍👧 familie"                                # andre tegn uden bredde røres ikke
    assert aiact.watermark("## Lige nu\nKort.\n- Ingen\n- En lidt længere linje her", "a1b2c3d4e5f6", "notes").endswith("her" + aiact.encode_mark("a1b2c3d4e5f6", "notes"))


def test_summary_is_marked_and_can_be_verified():
    LLM_REPLY["text"] = REFERAT
    d = client.post("/api?a=condense", json={"text": "Vi talte om budgettet og licenserne. " * 5, "title": "Møde"}).json()
    ai, text = d["ai"], d["text"]
    assert ai["generated"] is True and ai["kind"] == "summary" and ai["system"] and ai["provider"] and len(ai["id"]) == 12
    assert aiact.decode_marks(text) == [{"id": ai["id"], "kind": "summary"}]
    assert aiact.strip(text).endswith("## Om referatet\nSkrevet af AI ud fra optagelsen. Læs teksten igennem, før du bruger den.")
    assert "vurderer aldrig de personer" in CALLS["llm"][0]["messages"][0]["content"]     # værnet står i prompten
    v = client.post("/api/ai/verify", json={"ids": [ai["id"]], "mark": ai["mark"]}).json()
    assert v["by_id"][0]["kind"] == "summary" and v["mark"]["valid"] and v["mark"]["payload"]["id"] == ai["id"]
    assert client.post("/api/ai/verify", json={"mark": v["by_id"][0]["mark"]}).json()["mark"]["valid"]   # mærket kan hentes igen ud fra id'et
    line = "PETER GENNEMGÅR LICENSERNE INDEN FREDAG OG KOMMER MED ET FORSLAG TIL BESPARELSER PÅ MINDST 10 %"
    v = client.post("/api/ai/verify", json={"hashes": aiact.fingerprints(line)}).json()
    assert v["by_text"][0]["id"] == ai["id"]                                              # en kopieret linje uden mærke genkendes
    v = client.post("/api/ai/verify", json={"hashes": aiact.fingerprints("Denne sætning har et menneske skrevet helt selv, og den har aldrig været i nærheden af systemet."),
                                             "mark": ai["mark"][:-4] + "AAAA"}).json()
    assert v["by_text"] == [] and v["mark"]["valid"] is False
    # Det, appen sender tilbage, renses, så et nyt referat kun får ét mærke og én synlig linje
    d2 = client.post("/api?a=condense", json={"text": text + "\n" + "Mere tekst fra mødet. " * 5}).json()
    assert "⁣" not in CALLS["llm"][-1]["messages"][1]["content"] and "Skrevet af AI" not in CALLS["llm"][-1]["messages"][1]["content"]
    assert len(aiact.decode_marks(d2["text"])) == 1 and d2["text"].count("Skrevet af AI") == 1


def test_rewrite_and_own_style_are_generated_without_marks_in_the_text():
    d = client.post("/api?a=rewrite", json={"text": "hej peter kan du sende tallene", "instruction": "gør det formelt"}).json()
    assert d["ai"]["generated"] is True and d["ai"]["kind"] == "rewrite" and d["ai"]["mark"] and "⁣" not in d["text"]
    assert client.post("/api/ai/verify", json={"ids": [d["ai"]["id"]]}).json()["by_id"][0]["kind"] == "rewrite"
    s = client.get("/admin/api/settings").json()["settings"]
    s["custom_styles"] = [{"id": "journal", "name": "Journalnotat", "instruction": "Sæt teksten op som et journalnotat med overskrifter."}]
    s["styles_enabled"] = ["normal", "mail", "verbatim"]
    client.put("/admin/api/settings", json=s)
    main.store._cache = None
    d = client.post("/api?a=transcribe&mode=custom:journal&lang=da", content=wav(), headers={"content-type": "audio/wav"}).json()
    assert d["ai"]["kind"] == "restyle" and d["ai"]["generated"] is True and "⁣" not in d["text"]
    d = client.post("/api?a=transcribe&mode=verbatim&lang=da", content=wav(), headers={"content-type": "audio/wav"}).json()
    assert d["ai"]["kind"] == "transcription" and d["ai"]["generated"] is False and "id" not in d["ai"]


def test_marking_can_be_switched_off_by_the_organisation():
    LLM_REPLY["text"] = REFERAT
    s = client.get("/admin/api/settings").json()["settings"]
    s.update({"ai_text_mark": False, "ai_visible_note": False})
    client.put("/admin/api/settings", json=s); main.store._cache = None
    d = client.post("/api?a=condense", json={"text": "Vi talte om budgettet og licenserne. " * 5}).json()
    assert d["text"] == REFERAT and d["ai"]["generated"] is True and d["ai"]["mark"]
    c = client.get("/admin/api/compliance").json()
    assert next(i for i in c["items"] if i["key"] == "marking")["state"] == "todo"
    s.update({"ai_text_mark": True, "ai_visible_note": True})
    client.put("/admin/api/settings", json=s); main.store._cache = None
    assert next(i for i in client.get("/admin/api/compliance").json()["items"] if i["key"] == "marking")["state"] == "ok"


def test_pages_and_info_need_no_login():
    assert "Er denne tekst skrevet af AI" in client.get("/ai").text
    assert "Brug ikke systemet til at vurdere mennesker" in client.get("/vejledning").text
    assert "decodeMarks" in client.get("/ai/aicheck.js").text
    i = client.get("/api/ai/info").json()
    assert i["system"] and len(i["public_key"]) == 43 and i["in_text_mark"] and "DigitalViden" in i["built_on"]


def test_acknowledging_the_guide():
    c = client.get("/api/config").json()["ai"]
    assert c["guide_version"] == aiact.GUIDE_VERSION and c["acknowledged"] is False and c["require_ack"] is False
    s = client.get("/admin/api/settings").json()["settings"]
    s["ai_require_ack"] = True
    client.put("/admin/api/settings", json=s); main.store._cache = None
    r = client.post("/api?a=transcribe&mode=normal&lang=da", content=wav(), headers={"content-type": "audio/wav"})
    assert r.status_code == 428 and r.json()["code"] == "ack_required"
    assert client.post("/api?a=ack", json={}).json()["ai"]["acknowledged"] is True
    assert client.post("/api?a=transcribe&mode=normal&lang=da", content=wav(), headers={"content-type": "audio/wav"}).status_code == 200
    c = client.get("/admin/api/compliance").json()
    lit = next(i for i in c["items"] if i["key"] == "literacy")
    assert c["acks"] == 1 and c["active_users"] >= 1 and lit["text"].startswith(f"1 af {c['active_users']} aktive brugere")
    assert lit["state"] == ("ok" if c["active_users"] == 1 else "todo")
    s["ai_require_ack"] = False
    client.put("/admin/api/settings", json=s); main.store._cache = None


def test_governance_status_events_and_system_card():
    c = client.get("/admin/api/compliance").json()
    state = {i["key"]: i["state"] for i in c["items"]}
    assert state["identity"] == "todo" and state["purpose"] == "todo" and state["models"] == "todo" and state["notice"] == "ok" and state["gdpr"] == "own"
    s = client.get("/admin/api/settings").json()["settings"]
    s["branding"]["org_name"] = "Region Eksempel"; s["branding"]["product_name"] = "Eksempel Diktering"
    s["governance"] = {"contact": "it@eksempel.dk", "purpose_confirmed": "2026-12-11", "purpose_by": "Admin Adminsen", "stt_doc": "Sag 1", "llm_doc": "Sag 2"}
    s["custom_styles"] = [{"id": "vurdering", "name": "Vurdering", "instruction": "Vurdér ansøgerens egnethed, og giv en karakter fra 1 til 5."}]
    client.put("/admin/api/settings", json=s); main.store._cache = None
    c = client.get("/admin/api/compliance").json()
    state = {i["key"]: i for i in c["items"]}
    assert state["identity"]["state"] == "ok" and state["models"]["state"] == "ok"
    assert state["purpose"]["state"] == "todo" and "Vurdering" in state["purpose"]["text"] and c["style_warnings"][0]["id"] == "vurdering"
    s["custom_styles"] = []
    client.put("/admin/api/settings", json=s); main.store._cache = None
    assert {i["key"]: i["state"] for i in client.get("/admin/api/compliance").json()["items"]}["purpose"] == "ok"
    # Mærket bærer nu organisationens eget navn
    d = client.post("/api?a=rewrite", json={"text": "hej", "instruction": "gør det formelt"}).json()
    assert d["ai"]["system"] == "Eksempel Diktering" and d["ai"]["provider"] == "Region Eksempel"
    # En bruger melder en fejl, og admin skriver en hændelse ind og lukker dem
    assert client.post("/api?a=report", json={"category": "forkert indhold", "text": "Referatet nævnte en beslutning, der ikke blev truffet."}).json()["ok"]
    eid = client.post("/admin/api/events", json={"text": "Modellen blev skiftet efter fejl i referater."}).json()["id"]
    c = client.get("/admin/api/compliance").json()
    assert {i["key"]: i["state"] for i in c["items"]}["incidents"] == "todo"
    kinds = [e["kind"] for e in c["events"]]
    assert "melding" in kinds and "hændelse" in kinds and "ændring" in kinds
    assert not any("stt_key" in e["text"] and "→" in e["text"] for e in c["events"])       # nøgler skrives aldrig i loggen
    for e in c["events"]:
        if e["status"] == "åben":
            client.put(f"/admin/api/events/{e['id']}", json={"status": "lukket"})
    assert {i["key"]: i["state"] for i in client.get("/admin/api/compliance").json()["items"]}["incidents"] == "ok" and eid > 0
    card = client.get("/admin/api/compliance/card")
    assert card.status_code == 200 and "attachment" in card.headers["content-disposition"]
    assert "# AI-systemkort: Eksempel Diktering" in card.text and "Region Eksempel" in card.text and "Begrænset risiko" in card.text
    assert main.signer.public in card.text and "Modellen blev skiftet" in card.text and "gemma4:26b" in card.text
    # Tilbage til udgangspunktet for de øvrige tests
    s["branding"]["org_name"] = ""
    client.put("/admin/api/settings", json=s); main.store._cache = None


def test_verify_is_rate_limited():
    main._verify_hits.clear()
    codes = [client.post("/api/ai/verify", json={"ids": ["000000000000"]}).status_code for _ in range(32)]
    assert codes[:30] == [200] * 30 and codes[-1] == 429
    main._verify_hits.clear()
