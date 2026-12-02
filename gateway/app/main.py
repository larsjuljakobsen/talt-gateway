"""Talt Gateway: tale til tekst og rensning på organisationens egne modeller.

Samme handlinger som Talts egen server (?a=transcribe, stt, finish, rewrite, condense), så appen kun skal
have en anden adresse og et login. Gemmer aldrig lyd eller tekst."""
import base64
import logging
import os
import re
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import backends
from .auth import Auth
from .clean import audio_seconds, clean_text
from .prompts import BUILTIN_STYLES, condense_prompt, rewrite_prompt
from .store import Store

VERSION = "0.1.0"
NOTICE = "Bygget på Talt fra DigitalViden ApS"
# AI-forordningens artikel 50: brugeren skal vide, at det er AI, og svarene mærkes maskinlæsbart.
AI_NOTICE = ("Talt bruger kunstig intelligens (AI) til at lave tale om til tekst og rense den sprogligt. "
             "Læs altid teksten igennem, før du bruger den. Du har ansvaret for teksten.")


def ai_mark(kind: str) -> dict:
    """kind: transcription, cleanup, rewrite eller summary. generated=True, når modellen har skrevet teksten om."""
    return {"system": "Talt Gateway", "kind": kind, "generated": kind in ("rewrite", "summary")}
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
LANG_RE = re.compile(r"^[a-z]{2,4}$")
MAX_AUDIO = 40_000_000

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("talt")

app = FastAPI(title="Talt Gateway", version=VERSION, docs_url="/api/docs", redoc_url=None)
store = Store(os.environ.get("DATA_PATH", "/data/talt.db"))
auth = Auth()
STATIC = Path(__file__).parent / "static"


@app.exception_handler(HTTPException)
async def _http_error(_req: Request, e: HTTPException):
    body = e.detail if isinstance(e.detail, dict) else {"error": str(e.detail)}
    return JSONResponse(body, status_code=e.status_code)


def err(status: int, msg: str, code: str):
    raise HTTPException(status, {"error": msg, "code": code})


def b64text(v: str, limit: int) -> str:
    if not v:
        return ""
    try:
        return base64.b64decode(v).decode("utf-8")[:limit]
    except Exception:  # noqa: BLE001
        return ""


def lang_of(v: str | None, default: str) -> str:
    v = (v or default or "da").lower()
    return v if LANG_RE.match(v) or v == "auto" else "da"


def resolve_style(cfg: dict, mode: str, personal: str) -> tuple[str, str]:
    """Finder stilen. Organisationens egne stilarter har id'et custom:<id>. En brugers egen stil sendes som mode=custom."""
    if mode == "custom" and personal:
        return "custom", personal
    if mode.startswith("custom:"):
        for s in cfg.get("custom_styles") or []:
            if f"custom:{s.get('id')}" == mode and s.get("instruction"):
                return "custom", str(s["instruction"])
        return "normal", ""
    if mode in ("segment", "rewrite"):
        return mode, ""
    enabled = cfg.get("styles_enabled") or []
    return (mode if mode in enabled else "normal"), ""


# ---------- åbne endpoints ----------
@app.get("/health")
async def health():
    return {"ok": True, "version": VERSION}


@app.get("/api/auth-config")
async def auth_config():
    return auth.client_config()


@app.get("/api/config")
async def client_config(req: Request):
    await auth.user(req)
    cfg = store.settings()
    styles = [s for s in BUILTIN_STYLES if s["id"] in (cfg.get("styles_enabled") or [])]
    styles += [{"id": f"custom:{s['id']}", "name": s.get("name") or s["id"]} for s in cfg.get("custom_styles") or [] if s.get("id")]
    return {"ok": True, "version": VERSION, "notice": NOTICE, "ai_notice": AI_NOTICE, "branding": cfg["branding"], "styles": styles,
            "default_language": cfg["default_language"], "max_dictation_seconds": cfg["max_dictation_seconds"],
            "chunking": True}


# ---------- appens handlinger ----------
@app.post("/api")
async def api(req: Request):
    a = req.query_params.get("a", "")
    if a == "config":
        return await client_config(req)
    user = await auth.user(req)
    cfg = store.settings()
    t0 = time.time()
    handler = {"transcribe": transcribe, "stt": stt_chunk, "finish": finish, "rewrite": rewrite, "condense": condense}.get(a)
    if not handler:
        err(400, "Ukendt handling", "action")
    try:
        return await handler(req, cfg, user, t0)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        log.error("fejl i %s: %s", a, str(e)[:300])
        store.count(a, error=True)
        err(502, "Modellen svarede ikke. Prøv igen.", "backend")


async def _audio(req: Request, limit: int = MAX_AUDIO) -> bytes:
    if int(req.headers.get("content-length") or 0) > limit:
        err(413, "Lydklippet er for langt", "too_long")
    b = await req.body()
    if len(b) > limit:
        err(413, "Lydklippet er for langt", "too_long")
    return b


async def transcribe(req: Request, cfg: dict, user, t0: float):
    q = req.query_params
    mode = q.get("mode") or "normal"
    lang = lang_of(q.get("lang"), cfg["default_language"])
    client_dur = max(0.0, float(q.get("dur_ms") or 0) / 1000)
    vocab = ", ".join(x for x in [cfg.get("vocab", ""), b64text(req.headers.get("x-talt-vocab", ""), 1500)] if x)
    personal = b64text(req.headers.get("x-talt-instruction", ""), 1500)
    ct = req.headers.get("content-type") or "audio/mp4"
    body = await _audio(req)
    selection = ""
    if mode == "rewrite":
        sel_len = int(float(q.get("sel_len") or 0))
        if 0 < sel_len < len(body) and sel_len <= 200_000:
            selection = body[:sel_len].decode("utf-8", "ignore")[:30000]
            body = body[sel_len:]
        if not selection.strip():
            mode = "normal"
    if len(body) < 800:
        return {"ok": True, "text": ""}
    parsed = audio_seconds(body)
    dur = max(parsed or 0, client_dur)
    if dur > cfg["max_dictation_seconds"] + 5:
        err(413, "Lydklippet er for langt", "too_long")
    s = await backends.stt(cfg, body, ct, lang)
    spoken = lang if lang != "auto" else (s["language"] or cfg["default_language"])
    audio = max(dur, s["end"])
    if mode == "rewrite":
        instruction = s["text"]
        out = ""
        if instruction:
            r = await backends.llm(cfg, rewrite_prompt(spoken), f"Instruktion: {instruction}\n\nMarkeret tekst:\n<<<\n{selection}\n>>>", 8000)
            out = r["text"]
        store.count("rewrite", audio, ms=int((time.time() - t0) * 1000))
        return {"ok": True, "text": out, "instruction": instruction, "ai": ai_mark("rewrite"), "language": s["language"], "ms": int((time.time() - t0) * 1000)}
    style, instr = resolve_style(cfg, mode, personal)
    c = await clean_text(cfg, s["text"], style, spoken, vocab, instr)
    store.count("segment" if style == "segment" else "dictation", audio, raw_fallback=c["raw_fallback"], ms=int((time.time() - t0) * 1000))
    return {"ok": True, "text": c["text"], "ai": ai_mark("cleanup"), "language": s["language"], "ms": int((time.time() - t0) * 1000)}


async def stt_chunk(req: Request, cfg: dict, user, t0: float):
    """Én bid af en lang diktering: kun rå tekst. Rensningen sker samlet i finish."""
    q = req.query_params
    sid = q.get("sid") or ""
    try:
        seq = int(q.get("seq") or -1)
    except ValueError:
        seq = -1
    if not UUID.match(sid) or not 0 <= seq < 1000:
        err(400, "Ugyldig bid", "bad_chunk")
    lang = lang_of(q.get("lang"), cfg["default_language"])
    locked = (q.get("spoken") or "").lower()
    spoken = locked if LANG_RE.match(locked) else lang
    client_dur = max(0.0, float(q.get("dur_ms") or 0) / 1000)
    body = await _audio(req, 20_000_000)
    if len(body) < 800:
        return {"ok": True, "text": "", "spoken": spoken}
    dur = max(audio_seconds(body) or 0, client_dur)
    if dur > 120:
        err(413, "Bidden er for lang", "too_long")
    s = await backends.stt(cfg, body, req.headers.get("content-type") or "audio/mp4", spoken)
    if spoken == "auto":
        spoken = s["language"] or cfg["default_language"]
    store.add_chunk(sid, seq, user.owner, max(dur, s["end"], 1.0))
    store.count("chunk", max(dur, s["end"]), ms=int((time.time() - t0) * 1000))
    return {"ok": True, "text": s["text"], "spoken": spoken, "ai": ai_mark("transcription"), "language": s["language"], "ms": int((time.time() - t0) * 1000)}


async def finish(req: Request, cfg: dict, user, t0: float):
    b = await req.json()
    sid = str(b.get("sid") or "")
    if not UUID.match(sid):
        err(400, "Ugyldig diktering", "bad_chunk")
    raw = str(b.get("text") or "").strip()
    mode = str(b.get("mode") or "normal")
    spoken = lang_of(str(b.get("spoken") or b.get("lang") or ""), cfg["default_language"])
    vocab = ", ".join(x for x in [cfg.get("vocab", ""), str(b.get("vocab") or "")[:1500]] if x)
    personal = str(b.get("instruction") or "")[:1500]
    selection = str(b.get("selection") or "")[:30000]
    n, secs = store.chunk_seconds(sid, user.owner)
    if not n:
        err(400, "Ingen lyd til denne diktering", "bad_chunk")
    if len(raw) > secs * 40 + 300:
        err(413, "Teksten er længere end det, der blev sagt", "too_long")
    if not raw:
        return {"ok": True, "text": ""}
    if selection.strip():
        r = await backends.llm(cfg, rewrite_prompt(spoken), f"Instruktion: {raw}\n\nMarkeret tekst:\n<<<\n{selection}\n>>>", 8000)
        store.count("rewrite", 0, ms=int((time.time() - t0) * 1000))
        return {"ok": True, "text": r["text"], "ai": ai_mark("rewrite"), "language": spoken, "ms": int((time.time() - t0) * 1000)}
    style, instr = resolve_style(cfg, mode, personal)
    c = await clean_text(cfg, raw, style, spoken, vocab, instr)
    store.count("dictation", 0, raw_fallback=c["raw_fallback"], ms=int((time.time() - t0) * 1000))
    return {"ok": True, "text": c["text"], "ai": ai_mark("cleanup"), "language": spoken, "ms": int((time.time() - t0) * 1000)}


async def rewrite(req: Request, cfg: dict, user, t0: float):
    b = await req.json()
    text = str(b.get("text") or "")[:30000]
    instruction = str(b.get("instruction") or "")[:2000].strip()
    if not text.strip() or not instruction:
        return {"ok": True, "text": text}
    r = await backends.llm(cfg, rewrite_prompt(lang_of(b.get("lang"), cfg["default_language"])),
                           f"Instruktion: {instruction}\n\nMarkeret tekst:\n<<<\n{text}\n>>>", 8000)
    store.count("rewrite", ms=int((time.time() - t0) * 1000))
    return {"ok": True, "text": r["text"], "ai": ai_mark("rewrite")}


async def condense(req: Request, cfg: dict, user, t0: float):
    b = await req.json()
    text = str(b.get("text") or "")[:600000]
    if len(text.strip()) < 40:
        return {"ok": True, "text": ""}
    lang = "en" if str(b.get("lang") or "").lower() == "en" else "da"
    title = str(b.get("title") or "")[:120]
    r = await backends.llm(cfg, condense_prompt(lang), f"Transskription{f' ({title})' if title else ''}:\n<<<\n{text}\n>>>",
                           16000, timeout=cfg.get("llm_timeout", 90) * 4, model=cfg.get("condense_model") or None)
    store.count("condense", ms=int((time.time() - t0) * 1000))
    return {"ok": True, "text": r["text"], "model": r["model"], "ai": ai_mark("summary")}


# ---------- styringsmodul ----------
@app.get("/admin")
@app.get("/admin/")
async def admin_page():
    return FileResponse(STATIC / "admin.html", headers={"Cache-Control": "no-store"})


@app.get("/admin/api/settings")
async def admin_get(req: Request):
    await auth.user(req, admin=True)
    return {"ok": True, "settings": store.public_settings(), "builtin_styles": BUILTIN_STYLES, "version": VERSION, "notice": NOTICE}


@app.put("/admin/api/settings")
async def admin_put(req: Request):
    await auth.user(req, admin=True)
    changes = await req.json()
    if not isinstance(changes, dict):
        err(400, "Forkert format", "format")
    logo = (changes.get("branding") or {}).get("logo_data_url", "")
    if logo and (len(logo) > 400_000 or not logo.startswith("data:image/")):
        err(400, "Logoet skal være et billede under 300 kB", "logo")
    for k in ("stt_key", "llm_key"):
        v = changes.get(k)
        if isinstance(v, str) and v and not v.startswith("••••") and not v.isascii():
            err(400, "Nøglen må kun indeholde almindelige tegn (ingen æ, ø, å)", "key")
    for s in changes.get("custom_styles") or []:
        if not re.match(r"^[a-z0-9-]{1,40}$", str(s.get("id") or "")):
            err(400, "Id på egne stilarter må kun indeholde a-z, 0-9 og bindestreg", "style_id")
    store.update(changes)
    log.info("opsætning ændret: %s", ", ".join(sorted(changes.keys())))
    return {"ok": True, "settings": store.public_settings()}


@app.get("/admin/api/stats")
async def admin_stats(req: Request):
    await auth.user(req, admin=True)
    return {"ok": True, "days": store.stats(int(req.query_params.get("days") or 30))}


def _silence_wav(seconds: float = 1.0, rate: int = 16000) -> bytes:
    import struct
    n = int(seconds * rate)
    data = b"\x00\x00" * n
    return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + \
        b"data" + struct.pack("<I", len(data)) + data


@app.post("/admin/api/test")
async def admin_test(req: Request):
    """Prøver begge modeller med den opsætning, der er gemt."""
    await auth.user(req, admin=True)
    cfg = store.settings()
    out = {}
    t = time.time()
    try:
        await backends.stt(cfg, _silence_wav(), "audio/wav", cfg["default_language"])
        out["stt"] = {"ok": True, "ms": int((time.time() - t) * 1000)}
    except Exception as e:  # noqa: BLE001
        out["stt"] = {"ok": False, "error": str(e)[:300]}
    t = time.time()
    try:
        c = await clean_text(cfg, "øh så tester vi lige om det her virker altså med rensningen", "normal", cfg["default_language"], "", "")
        out["llm"] = {"ok": not c["raw_fallback"], "text": c["text"], "model": c["model"], "ms": int((time.time() - t) * 1000)}
    except Exception as e:  # noqa: BLE001
        out["llm"] = {"ok": False, "error": str(e)[:300]}
    return {"ok": True, **out}
