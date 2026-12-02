"""Forbindelser til modellerne. Begge følger OpenAI-standarden, så gatewayen kan pege på
Speaches/faster-whisper, vLLM, Ollama, Azure OpenAI eller andet, der taler samme sprog."""
import json
import logging
import re

import httpx

log = logging.getLogger("talt.backends")


class BackendError(Exception):
    pass


def _headers(key: str) -> dict:
    return {"Authorization": f"Bearer {key}"} if key else {}


def _ext(content_type: str) -> str:
    ct = content_type.lower()
    if "wav" in ct:
        return "wav"
    if "mpeg" in ct or "mp3" in ct:
        return "mp3"
    if "webm" in ct:
        return "webm"
    if "ogg" in ct:
        return "ogg"
    return "m4a"


async def stt(cfg: dict, audio: bytes, content_type: str, language: str) -> dict:
    """Tale til tekst. Returnerer {text, language, end}. Ét nyt forsøg ved serverfejl eller tabt forbindelse."""
    try:
        return await _stt_once(cfg, audio, content_type, language)
    except (httpx.TransportError, BackendError) as e:
        if isinstance(e, BackendError) and not re.search(r"\b(5\d\d|429)\b", str(e)):
            raise
        log.warning("stt prøves igen: %s", str(e)[:100])
        return await _stt_once(cfg, audio, content_type, language)


async def _stt_once(cfg: dict, audio: bytes, content_type: str, language: str) -> dict:
    url = cfg["stt_url"].rstrip("/") + "/audio/transcriptions"
    data = {"model": cfg["stt_model"], "response_format": "verbose_json", "temperature": "0"}
    if language and language != "auto":
        data["language"] = language
    files = {"file": (f"audio.{_ext(content_type)}", audio, content_type or "application/octet-stream")}
    async with httpx.AsyncClient(timeout=cfg.get("stt_timeout", 90)) as c:
        r = await c.post(url, data=data, files=files, headers=_headers(cfg.get("stt_key", "")))
        if r.status_code == 400 and "response_format" in r.text:
            # Nogle servere kender ikke verbose_json
            data["response_format"] = "json"
            r = await c.post(url, data=data, files=files, headers=_headers(cfg.get("stt_key", "")))
    if r.status_code >= 400:
        raise BackendError(f"STT {r.status_code}: {r.text[:200]}")
    try:
        d = r.json()
    except ValueError:
        return {"text": r.text.strip(), "language": language, "end": 0.0}
    end = 0.0
    for seg in d.get("segments") or []:
        try:
            end = max(end, float(seg.get("end") or 0))
        except (TypeError, ValueError):
            pass
    if not end and d.get("duration"):
        try:
            end = float(d["duration"])
        except (TypeError, ValueError):
            pass
    lang = str(d.get("language") or language or "")
    return {"text": str(d.get("text") or "").strip(), "language": _lang_code(lang), "end": end}


_LANG_NAMES = {"danish": "da", "english": "en", "german": "de", "swedish": "sv", "norwegian": "no"}


def _lang_code(lang: str) -> str:
    lang = lang.strip().lower()
    return _LANG_NAMES.get(lang, lang)


_THINK = re.compile(r"(<think>.*?</think>|<\|channel>thought.*?<channel\|>)", re.S)


def _tidy(out: str) -> str:
    out = _THINK.sub("", out).strip()
    out = re.sub(r"^```[a-z]*\n?", "", out, flags=re.I)
    out = re.sub(r"\n?```$", "", out).strip()
    if (out.startswith('"') and out.endswith('"')) or (out.startswith("«") and out.endswith("»")):
        out = out[1:-1].strip()
    return out


async def llm(cfg: dict, system: str, user: str, max_tokens: int, timeout: float | None = None, model: str | None = None) -> dict:
    """Sprogmodel. Prøver hovedmodellen og derefter reservemodellen, hvis der er en."""
    models = [model] if model else [cfg["llm_model"]]
    if not model and cfg.get("llm_fallback_model"):
        models.append(cfg["llm_fallback_model"])
    url = cfg["llm_url"].rstrip("/") + "/chat/completions"
    extra = cfg.get("llm_extra") or {}
    if isinstance(extra, str):
        try:
            extra = json.loads(extra)
        except ValueError:
            extra = {}
    last: Exception | None = None
    for m in models:
        body = {"model": m, "temperature": 0.2, "max_tokens": max_tokens, **extra,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        try:
            async with httpx.AsyncClient(timeout=timeout or cfg.get("llm_timeout", 90)) as c:
                r = await c.post(url, json=body, headers=_headers(cfg.get("llm_key", "")))
            if r.status_code >= 400:
                raise BackendError(f"LLM {r.status_code}: {r.text[:200]}")
            d = r.json()
            out = _tidy(str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or ""))
            return {"text": out, "model": str(d.get("model") or m)}
        except (httpx.HTTPError, BackendError, ValueError) as e:
            last = e
            log.warning("model fejlede %s: %s", m, str(e)[:120])
    raise last or BackendError("Ingen model svarede")
