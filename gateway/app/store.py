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
        # AI-forordningen. Mærkningen er slået til fra start og bør kun slås fra, hvis teksten mærkes på anden måde.
        "ai_text_mark": True,       # usynligt mærke i referater
        "ai_visible_note": True,    # synlig linje under referater om, at de er skrevet af AI
        "ai_log": True,             # log med mærke-id og aftryk, så tekst kan genkendes
        "ai_require_ack": False,    # brugeren skal kvittere for vejledningen, før systemet kan bruges
        "ai_ack_names": False,      # gem brugerens navn sammen med kvitteringen (ellers kun et aftryk af id'et)
        "governance": {
            "contact": e("AI_CONTACT", ""),
            "purpose_confirmed": "",
            "purpose_by": "",
            "stt_doc": "",
            "llm_doc": "",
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
                CREATE TABLE IF NOT EXISTS secrets (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS ai_marks (id TEXT PRIMARY KEY, kind TEXT NOT NULL, model TEXT NOT NULL, ts REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS ai_hashes (hash TEXT NOT NULL, id TEXT NOT NULL, PRIMARY KEY (hash, id));
                CREATE TABLE IF NOT EXISTS ai_acks (owner TEXT NOT NULL, version TEXT NOT NULL, ts REAL NOT NULL, name TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (owner, version));
                CREATE TABLE IF NOT EXISTS active (owner TEXT PRIMARY KEY, last REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, kind TEXT NOT NULL,
                    text TEXT NOT NULL, status TEXT NOT NULL DEFAULT '', who TEXT NOT NULL DEFAULT '');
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
                if k in ("branding", "governance") and isinstance(val, dict):
                    s[k].update(val)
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

    # ---------- AI-forordningen: nøgle, mærker, kvitteringer og hændelser ----------
    def secret(self, key: str) -> str:
        with self.lock:
            r = self.db.execute("SELECT value FROM secrets WHERE key = ?", (key,)).fetchone()
        return r[0] if r else ""

    def set_secret(self, key: str, value: str):
        """Sættes kun, hvis den ikke findes, så flere kopier af gatewayen på samme database ender med samme nøgle."""
        with self.lock:
            self.db.execute("INSERT OR IGNORE INTO secrets (key, value) VALUES (?, ?)", (key, value))
            self.db.commit()

    def add_mark(self, mark_id: str, kind: str, model: str, hashes: list):
        """Mærke-id, type, model, tidspunkt og aftryk af teksten. Aldrig teksten selv og aldrig brugeren. Gemmes i to år."""
        now = time.time()
        with self.lock:
            old = [r[0] for r in self.db.execute("SELECT id FROM ai_marks WHERE ts < ? LIMIT 200", (now - 730 * 86400,))]
            for i in old:
                self.db.execute("DELETE FROM ai_hashes WHERE id = ?", (i,))
                self.db.execute("DELETE FROM ai_marks WHERE id = ?", (i,))
            self.db.execute("INSERT OR IGNORE INTO ai_marks (id, kind, model, ts) VALUES (?, ?, ?, ?)", (mark_id, kind, model, now))
            self.db.executemany("INSERT OR IGNORE INTO ai_hashes (hash, id) VALUES (?, ?)", [(h, mark_id) for h in hashes])
            self.db.commit()

    def find_marks(self, ids: list, hashes: list) -> dict:
        day = lambda ts: time.strftime("%Y-%m-%d", time.gmtime(ts))  # noqa: E731
        out = {"by_id": [], "by_text": []}
        with self.lock:
            if ids:
                q = ",".join("?" * len(ids))
                out["by_id"] = [{"id": r[0], "kind": r[1], "model": r[2], "date": day(r[3]), "ts": r[3]}
                                for r in self.db.execute(f"SELECT id, kind, model, ts FROM ai_marks WHERE id IN ({q})", ids)]
            if hashes:
                q = ",".join("?" * len(hashes))
                hit = {}
                for h, i in self.db.execute(f"SELECT hash, id FROM ai_hashes WHERE hash IN ({q})", hashes):
                    hit.setdefault(i, []).append(h)
                for i, hs in list(hit.items())[:20]:
                    r = self.db.execute("SELECT kind, model, ts FROM ai_marks WHERE id = ?", (i,)).fetchone()
                    if r:
                        out["by_text"].append({"id": i, "kind": r[0], "model": r[1], "date": day(r[2]), "hashes": hs})
        return out

    def mark_count(self) -> int:
        with self.lock:
            return int(self.db.execute("SELECT COUNT(*) FROM ai_marks").fetchone()[0])

    def seen(self, owner: str):
        with self.lock:
            self.db.execute("INSERT INTO active (owner, last) VALUES (?, ?) ON CONFLICT(owner) DO UPDATE SET last = excluded.last", (owner, time.time()))
            self.db.commit()

    def active_users(self, days: int = 30) -> int:
        with self.lock:
            return int(self.db.execute("SELECT COUNT(*) FROM active WHERE last >= ?", (time.time() - days * 86400,)).fetchone()[0])

    def ack(self, owner: str, version: str, name: str = ""):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO ai_acks (owner, version, ts, name) VALUES (?, ?, ?, ?)", (owner, version, time.time(), name))
            self.db.commit()

    def has_ack(self, owner: str, version: str) -> bool:
        with self.lock:
            return self.db.execute("SELECT 1 FROM ai_acks WHERE owner = ? AND version = ?", (owner, version)).fetchone() is not None

    def ack_count(self, version: str) -> int:
        with self.lock:
            return int(self.db.execute("SELECT COUNT(*) FROM ai_acks WHERE version = ?", (version,)).fetchone()[0])

    def acks(self, version: str) -> list:
        with self.lock:
            rows = self.db.execute("SELECT name, ts FROM ai_acks WHERE version = ? ORDER BY ts DESC LIMIT 5000", (version,)).fetchall()
        return [{"name": r[0], "date": time.strftime("%Y-%m-%d", time.localtime(r[1]))} for r in rows]

    def add_event(self, kind: str, text: str, status: str = "", who: str = "") -> int:
        with self.lock:
            cur = self.db.execute("INSERT INTO events (ts, kind, text, status, who) VALUES (?, ?, ?, ?, ?)", (time.time(), kind, text[:2000], status, who[:120]))
            self.db.commit()
            return int(cur.lastrowid)

    def events(self, limit: int = 100) -> list:
        with self.lock:
            rows = self.db.execute("SELECT id, ts, kind, text, status, who FROM events ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
        return [{"id": r[0], "ts": r[1], "kind": r[2], "text": r[3], "status": r[4], "who": r[5]} for r in rows]

    def set_event_status(self, event_id: int, status: str):
        with self.lock:
            self.db.execute("UPDATE events SET status = ? WHERE id = ?", (status[:40], int(event_id)))
            self.db.commit()

    def open_incidents(self) -> int:
        with self.lock:
            return int(self.db.execute("SELECT COUNT(*) FROM events WHERE kind IN ('hændelse', 'melding') AND status = 'åben'").fetchone()[0])

    def totals(self, days: int = 30) -> dict:
        out = {}
        for r in self.stats(days):
            t = out.setdefault(r["kind"], {"count": 0, "audio_minutes": 0.0, "errors": 0, "raw_fallbacks": 0})
            t["count"] += r["count"]; t["audio_minutes"] = round(t["audio_minutes"] + r["audio_minutes"], 1)
            t["errors"] += r["errors"]; t["raw_fallbacks"] += r["raw_fallbacks"]
        return out

    def quality(self, days: int = 30) -> dict:
        """Andel fejl i alle kald og andel dikteringer, hvor værnet måtte bruge den rå tekst i stedet for modellens."""
        t = self.totals(days)
        calls = sum(v["count"] for v in t.values())
        errors = sum(v["errors"] for v in t.values())
        dict_n = sum(v["count"] for k, v in t.items() if k in ("dictation", "segment"))
        fall = sum(v["raw_fallbacks"] for v in t.values())
        return {"calls": calls, "error_rate": (errors / calls) if calls else 0.0, "fallback_rate": (fall / dict_n) if dict_n else 0.0}
