"""Rensning af den rå tekst, med de samme værn som Talts egen server."""
import re
import struct

from . import backends
from .prompts import clean_prompt

# Værn mod at sprogmodellen svarer på teksten, kommenterer den eller afviser den i stedet for at rense den.
META = re.compile(r"(transskription|transcription|lydkvalitet|audio quality|kan ikke (genkende|forstå|rense|behandle)|"
                  r"i (cannot|can't|am unable)|beklager|desværre|as an ai|som (en )?ai|jeg har (renset|fjernet|rettet)|"
                  r"here is|her er (den|teksten))", re.I)

NEEDS_CLEAN = re.compile(r"(afsnit|linje|punktum|komma|tegn|kolon|parentes|udråb|slet|glem|nej|vent|øh|æh|altså|klokken|"
                         r"kroner|procent|hundrede|tusind|million|\d|paragraph|new line|period|comma|question|delete|scratch|"
                         r"wait|uh|um|o'clock|percent|hundred|thousand)", re.I)
NUMBER_WORD = re.compile(r"^(en|et|to|tre|fire|fem|seks|syv|otte|ni|ti|elleve|tolv|tyve|tredive|halv|one|two|three|four|"
                         r"five|six|seven|eight|nine|ten|twenty|half)$", re.I)


def _words(t: str) -> list[str]:
    return [w for w in re.sub(r"[^\w\s]", " ", t.lower()).split() if len(w) > 2]


def suspicious_clean(raw: str, out: str, mode: str) -> str:
    if not out:
        return ""
    if META.search(out) and not META.search(raw):
        return "meta"
    if mode in ("prompt", "custom", "formal", "mail"):
        return "expanded" if len(out) > len(raw) * 3 + 400 else ""
    if len(out) > len(raw) * 1.6 + 120:
        return "expanded"
    said, got = set(_words(raw)), _words(out)
    if len(got) >= 6 and sum(1 for w in got if w in said) / len(got) < 0.5:
        return "rewritten"
    return ""


def can_skip_clean(text: str, mode: str) -> bool:
    if mode not in ("normal", "casual", "notes"):
        return False
    words = text.split()
    if len(words) > 3 or len(text) > 30 or NEEDS_CLEAN.search(text):
        return False
    return not any(NUMBER_WORD.match(re.sub(r"[.,!?]", "", w)) for w in words)


async def clean_text(cfg: dict, raw: str, mode: str, spoken: str, vocab: str, custom: str) -> dict:
    """Returnerer {text, model, raw_fallback}. Fejler modellen, bruges den rå tekst."""
    if not raw or mode == "verbatim":
        return {"text": raw, "model": "raw:verbatim" if mode == "verbatim" else "", "raw_fallback": False}
    if can_skip_clean(raw, mode):
        return {"text": raw, "model": "raw:short", "raw_fallback": False}
    quick = mode != "segment"
    base = cfg.get("llm_timeout", 90)
    timeout = (base if len(raw) < 4000 else base * 2) if quick else base * 3
    try:
        r = await backends.llm(cfg, clean_prompt(mode, spoken, vocab, custom), f"Rå transskription:\n<<<\n{raw}\n>>>",
                               min(16000, 1500 + len(raw) // 2), timeout)
    except Exception as e:  # noqa: BLE001  rå tekst er bedre end ingen tekst
        return {"text": raw, "model": "raw:" + str(e)[:60], "raw_fallback": True}
    why = suspicious_clean(raw, r["text"], mode)
    if why:
        return {"text": raw, "model": "raw:" + why, "raw_fallback": True}
    if not r["text"]:
        return {"text": raw, "model": "raw:empty", "raw_fallback": True}
    return {"text": r["text"], "model": r["model"], "raw_fallback": False}


def audio_seconds(b: bytes) -> float | None:
    """Lydens længde for m4a/mp4 og wav. None hvis den ikke kan måles."""
    i = b.find(b"mvhd")
    if i >= 4 and i + 24 < len(b):
        version = b[i + 4]
        try:
            if version == 1:
                ts, dur = struct.unpack(">IQ", b[i + 24:i + 36])
            else:
                ts, dur = struct.unpack(">II", b[i + 16:i + 24])
            return dur / ts if ts else None
        except struct.error:
            return None
    if b[:4] == b"RIFF" and b[8:12] == b"WAVE" and len(b) >= 44:
        byte_rate = struct.unpack("<I", b[28:32])[0]
        j = 12
        while j + 8 <= len(b):
            cid, size = b[j:j + 4], struct.unpack("<I", b[j + 4:j + 8])[0]
            if cid == b"data":
                return size / byte_rate if byte_rate else None
            j += 8 + size + (size % 2)
    return None
