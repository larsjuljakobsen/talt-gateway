"""Opsætning og statistik i SQLite. Gemmer aldrig lyd eller tekst."""
import json
import os
import sqlite3
import threading
import time
from datetime import date

from .prompts import BUILTIN_STYLES

SECRET_KEYS = ("stt_key", "llm_key")


def _env_json(name: str, default):
    v = os.environ.get(name)
    if not v:
        return default
    try:
        return json.loads(v)
    except ValueError:
        return default


def defaults() -> dict:
    e = os.environ.get
    return {
        "stt_url": e("STT_URL", "http://speaches:8000/v1"),
        "stt_model": e("STT_MODEL", "Systran/faster-whisper-large-v3"),
        "stt_key": e("STT_KEY", ""),
        "stt_timeout": float(e("STT_TIMEOUT", "90")),
        "llm_url": e("LLM_URL", "http://ollama:11434/v1"),
        "llm_model": e("LLM_MODEL", "gemma4:26b"),
        "llm_fallback_model": e("LLM_FALLBACK_MODEL", ""),
        "llm_key": e("LLM_KEY", ""),
        "llm_timeout": float(e("LLM_TIMEOUT", "90")),
        "llm_extra": _env_json("LLM_EXTRA", {}),
        "condense_model": e("CONDENSE_MODEL", ""),
        "default_language": e("DEFAULT_LANGUAGE", "da"),
        "vocab": e("VOCAB", ""),
        "styles_enabled": [s["id"] for s in BUILTIN_STYLES],
        "custom_styles": [],
        "max_dictation_seconds": int(e("MAX_DICTATION_SECONDS", "900")),
        "branding": {
            "product_name": e("BRAND_NAME", "Talt"),
            "org_name": e("BRAND_ORG", ""),
            "primary_color": e("BRAND_PRIMARY", "#1F4E79"),
            "accent_color": e("BRAND_ACCENT", "#E8A33D"),
            "logo_data_url": "",
            "support_text": e("BRAND_SUPPORT", ""),
        },
    }


class Store:
    def __init__(self, path: str):
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS daily (
                    day TEXT NOT NULL, kind TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 0,
                    audio_seconds REAL NOT NULL DEFAULT 0, errors INTEGER NOT NULL DEFAULT 0,
                    raw_fallbacks INTEGER NOT NULL DEFAULT 0, ms_total INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (day, kind));
                CREATE TABLE IF NOT EXISTS chunks (
                    sid TEXT NOT NULL, seq INTEGER NOT NULL, owner TEXT NOT NULL, dur REAL NOT NULL, ts REAL NOT NULL,
                    PRIMARY KEY (sid, seq));
            """)
            self.db.commit()
        self._cache = None
        self._cache_at = 0.0

    # ---------- opsætning ----------
    def settings(self) -> dict:
        # Kort cache, så flere kopier af gatewayen på samme database ser ændringer inden for 15 sekunder
        if self._cache is not None and time.time() - self._cache_at < 15:
            return self._cache
        s = defaults()
        with self.lock:
            for k, v in self.db.execute("SELECT key, value FROM settings"):
                try:
                    val = json.loads(v)
                except ValueError:
                    continue
                if k == "branding" and isinstance(val, dict):
                    s["branding"].update(val)
                else:
                    s[k] = val
        self._cache, self._cache_at = s, time.time()
        return s

    def update(self, changes: dict) -> dict:
        allowed = set(defaults().keys())
        with self.lock:
            for k, v in changes.items():
                if k not in allowed:
                    continue
                # En maskeret nøgle betyder "behold den gamle"
                if k in SECRET_KEYS and isinstance(v, str) and v.startswith("••••"):
                    continue
                self.db.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                                (k, json.dumps(v, ensure_ascii=False)))
            self.db.commit()
        self._cache = None
        return self.settings()

    def public_settings(self) -> dict:
        s = json.loads(json.dumps(self.settings()))
        for k in SECRET_KEYS:
            if s.get(k):
                s[k] = "••••" + s[k][-4:]
        return s

    # ---------- statistik (uden indhold og uden brugere) ----------
    def count(self, kind: str, audio_seconds: float = 0, error: bool = False, raw_fallback: bool = False, ms: int = 0):
        day = date.today().isoformat()
        with self.lock:
            self.db.execute("""
                INSERT INTO daily (day, kind, count, audio_seconds, errors, raw_fallbacks, ms_total) VALUES (?, ?, 1, ?, ?, ?, ?)
                ON CONFLICT(day, kind) DO UPDATE SET count = count + 1, audio_seconds = audio_seconds + excluded.audio_seconds,
                  errors = errors + excluded.errors, raw_fallbacks = raw_fallbacks + excluded.raw_fallbacks, ms_total = ms_total + excluded.ms_total
            """, (day, kind, float(audio_seconds), int(error), int(raw_fallback), int(ms)))
            self.db.commit()

    def stats(self, days: int = 30) -> list:
        with self.lock:
            rows = self.db.execute("""
                SELECT day, kind, count, audio_seconds, errors, raw_fallbacks, ms_total FROM daily
                WHERE day >= date('now', ?) ORDER BY day DESC, kind
            """, (f"-{int(days)} days",)).fetchall()
        return [{"day": r[0], "kind": r[1], "count": r[2], "audio_minutes": round(r[3] / 60, 1), "errors": r[4],
                 "raw_fallbacks": r[5], "avg_ms": round(r[6] / r[2]) if r[2] else 0} for r in rows]

    # ---------- bidder af en lang diktering (kun længde, aldrig tekst) ----------
    def add_chunk(self, sid: str, seq: int, owner: str, dur: float):
        with self.lock:
            self.db.execute("DELETE FROM chunks WHERE ts < ?", (time.time() - 7200,))
            self.db.execute("INSERT OR REPLACE INTO chunks (sid, seq, owner, dur, ts) VALUES (?, ?, ?, ?, ?)",
                            (sid, seq, owner, dur, time.time()))
            self.db.commit()

    def chunk_seconds(self, sid: str, owner: str) -> tuple[int, float]:
        with self.lock:
            r = self.db.execute("SELECT COUNT(*), COALESCE(SUM(dur), 0) FROM chunks WHERE sid = ? AND owner = ?", (sid, owner)).fetchone()
        return int(r[0]), float(r[1])

    def drop_chunks(self, sid: str):
        with self.lock:
            self.db.execute("DELETE FROM chunks WHERE sid = ?", (sid,))
            self.db.commit()
