"""AI-forordningen indbygget i gatewayen.

Organisationen, der driver gatewayen (og måske har sit eget navn på appen), skal kunne vise, at kravene til
udbyder og idriftsætter er opfyldt, uden selv at bygge noget. Derfor ligger det hele her:

  * mærkning af tekst, en sprogmodel har skrevet (artikel 50, stk. 2): usynligt mærke i teksten,
    signeret mærke i svaret og et aftryk i en log, så teksten kan genkendes bagefter
  * oplysning til brugeren om, at det er AI (artikel 50, stk. 1 og 5), og kvittering for vejledningen (artikel 4)
  * værn mod brug uden for det tilsigtede (artikel 5 og bilag III)
  * styring: status på hvert krav, hændelser, ændringslog og et færdigt AI-systemkort til organisationens oversigt

Mærkningen følger samme format som Talts egen tjeneste (se AI-FORORDNINGEN.md), så en tekst kan kontrolleres ens begge steder."""
import base64
import hashlib
import json
import os
import re
import time
import unicodedata

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

Z = ["​", "‌", "‍", "⁠"]
F = "⁣"
MARK_RE = re.compile("⁣[​‌‍⁠]{30}⁣")
TEXT_KINDS = ["summary", "notes", "draft", "answer"]
GENERATED = ("rewrite", "restyle", "summary", "notes", "draft", "answer")
SIGN_PREFIX = "talt-ai1"

# Versionen af vejledningen til brugerne. Hæves, når vejledningen ændres væsentligt, så brugerne kvitterer igen.
GUIDE_VERSION = "2026-12"

NOTES = {
    "da": ("## Om referatet", "Skrevet af AI ud fra optagelsen. Læs teksten igennem, før du bruger den."),
    "en": ("## About these notes", "Written by AI from the recording. Read it through before you use it."),
}
NOTE_LINES = {x for pair in NOTES.values() for x in pair}


# Ord i en egen stilart, der tyder på brug uden for det tilsigtede (vurdering af personer, afgørelser, følelser, diagnoser)
RISKY = [
    (r"\b(vurd[eé]r|bedøm|evaluér|evaluer|karakter(iser|isér)?|rangord|rangér|ranger|scor|egnethed|egnet)\w*", "beder modellen vurdere eller rangordne"),
    (r"\b(følelse|sindstilstand|stemning|nervøs|troværdig)\w*", "beder modellen slutte noget om følelser eller troværdighed"),
    (r"\b(diagnos|afgørelse|afgør|beslut|indstil(ling)?|sanktion|visit[eé]r)\w*", "beder modellen stille diagnoser eller forberede afgørelser"),
    (r"\b(tilføj|suppl[eé]r|konklud|anbefal)\w*", "beder modellen tilføje indhold, som ikke er sagt"),
]


def _hex_id() -> str:
    return os.urandom(6).hex()


def encode_mark(mark_id: str, kind: str) -> str:
    k = TEXT_KINDS.index(kind) if kind in TEXT_KINDS else 0
    b = bytes.fromhex(mark_id)
    if len(b) != 6:
        raise ValueError("id skal være 12 hex-tegn")
    total = (sum(b) + k + 1) & 255
    s = Z[1] + Z[k]
    for x in list(b) + [total]:
        s += Z[(x >> 6) & 3] + Z[(x >> 4) & 3] + Z[(x >> 2) & 3] + Z[x & 3]
    return F + s + F


def decode_marks(text: str) -> list:
    out, seen = [], set()
    for m in MARK_RE.findall(text or ""):
        v = [Z.index(c) for c in m[1:-1]]
        if v[0] != 1:
            continue
        b = [(v[i] << 6) | (v[i + 1] << 4) | (v[i + 2] << 2) | v[i + 3] for i in range(2, 30, 4)]
        if (sum(b[:6]) + v[1] + 1) & 255 != b[6]:
            continue
        mark_id = bytes(b[:6]).hex()
        if mark_id not in seen:
            seen.add(mark_id)
            out.append({"id": mark_id, "kind": TEXT_KINDS[v[1]]})
    return out


def strip(text: str) -> str:
    return MARK_RE.sub("", text or "")


def watermark(text: str, mark_id: str, kind: str, limit: int = 12) -> str:
    clean = strip(text)
    if not clean.strip():
        return clean
    mark, lines = encode_mark(mark_id, kind), clean.split("\n")

    def body(line: str) -> bool:
        s = line.strip()
        return len(s) >= 60 and not s.startswith("#") and not re.match(r"^(emne|subject)\s*:", s, re.I)

    at = [i for i, line in enumerate(lines) if body(line)]
    if not at:
        cand = [i for i, line in enumerate(lines) if line.strip() and not line.strip().startswith("#")]
        if not cand:
            return clean
        at = [max(cand, key=lambda i: (len(lines[i].strip()), -i))]
    elif len(at) > limit:
        at = sorted({at[int((k * (len(at) - 1)) / (limit - 1) + 0.5)] for k in range(limit)})
    for i in at:
        lines[i] = lines[i].rstrip() + mark
    return "\n".join(lines)


_LIST = re.compile(r"^\s*(?:[-*•–]\s+|\d{1,2}[.)]\s+|#{1,6}\s+|>\s+)")


def normalize(s: str) -> str:
    s = _LIST.sub("", unicodedata.normalize("NFKC", strip(s)).lower())
    return " ".join("".join(c if (unicodedata.category(c)[0] in "LN") else " " for c in s).split())


def fingerprints(text: str, limit: int = 400) -> list:
    parts, lines = [], strip(text).split("\n")
    whole = " ".join(x for x in (normalize(line) for line in lines) if x)
    if len(whole) >= 60:
        parts.append(whole)
    for line in lines:
        n = normalize(line)
        if len(n) >= 60 and n not in parts:
            parts.append(n)
    return [hashlib.sha256(p.encode()).hexdigest()[:24] for p in parts[:limit]]


def clean_input(text: str) -> str:
    """Tekst, der kommer tilbage fra en app, renses for mærker og den synlige linje, før en model får den at se."""
    out = "\n".join(line for line in strip(text).split("\n") if line.strip() not in NOTE_LINES)
    return re.sub(r"\n{3,}", "\n\n", out).rstrip()


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class Signer:
    """Nøglen laves af gatewayen selv første gang og ligger kun i dens egen database."""

    def __init__(self, store):
        pem = store.secret("ai_sign_key")
        if not pem:
            key = Ed25519PrivateKey.generate()
            pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
            store.set_secret("ai_sign_key", pem)
            pem = store.secret("ai_sign_key")
        self.key = serialization.load_pem_private_key(pem.encode(), password=None)
        self.public = _b64u(self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw))

    def sign(self, payload: dict) -> str:
        head = SIGN_PREFIX + "." + _b64u(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
        return head + "." + _b64u(self.key.sign(head.encode()))

    def verify(self, mark: str):
        try:
            p = (mark or "").strip().split(".")
            if len(p) != 3 or p[0] != SIGN_PREFIX:
                return None
            Ed25519PublicKey.from_public_bytes(_unb64u(self.public)).verify(_unb64u(p[2]), (p[0] + "." + p[1]).encode())
            return json.loads(_unb64u(p[1]))
        except Exception:  # noqa: BLE001
            return None


def identity(cfg: dict) -> tuple:
    """Systemets og udbyderens navn i mærket: organisationens egne, når de er sat."""
    b = cfg.get("branding") or {}
    return (b.get("product_name") or "Talt"), (b.get("org_name") or "Ikke oplyst")


def plain(cfg: dict, kind: str) -> dict:
    system, provider = identity(cfg)
    return {"system": system, "provider": provider, "kind": kind, "generated": False}


def generated(store, signer: Signer, cfg: dict, kind: str, model: str, text: str, in_text: bool = False, note_lang: str = "") -> tuple:
    """Mærker tekst, en sprogmodel har skrevet. Giver teksten (med mærke og synlig linje, hvis det er slået til) og feltet `ai`."""
    system, provider = identity(cfg)
    ai = {"system": system, "provider": provider, "kind": kind, "generated": True, "model": model or ""}
    if not (text or "").strip():
        return text, ai
    mark_id, created = _hex_id(), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = text
    if note_lang and cfg.get("ai_visible_note", True):
        head, line = NOTES["en" if note_lang == "en" else "da"]
        out = out.rstrip() + "\n\n" + head + "\n" + line
    if in_text and cfg.get("ai_text_mark", True):
        out = watermark(out, mark_id, kind)
    if cfg.get("ai_log", True):
        store.add_mark(mark_id, kind, model or "", fingerprints(text))
    ai.update({"id": mark_id, "created": created,
               "mark": signer.sign({"sys": system, "by": provider, "kind": kind, "gen": True, "model": model or "", "id": mark_id, "t": created})})
    return out, ai


def style_warnings(cfg: dict) -> list:
    """Egne stilarter, der ser ud til at bede modellen om noget uden for den tilsigtede brug."""
    out = []
    for s in cfg.get("custom_styles") or []:
        text = str(s.get("instruction") or "").lower()
        hits = sorted({why for rx, why in RISKY if re.search(rx, text)})
        if hits:
            out.append({"id": s.get("id"), "name": s.get("name") or s.get("id"), "why": hits})
    return out


def compliance(store, cfg: dict, signer: Signer, version: str) -> dict:
    """Status på hvert krav. state: ok (opfyldt af gatewayen), todo (mangler noget fra jer), own (jeres eget ansvar, kan ikke måles her)."""
    b, gov = cfg.get("branding") or {}, cfg.get("governance") or {}
    acks, active = store.ack_count(GUIDE_VERSION), store.active_users(30)
    warns = style_warnings(cfg)
    q = store.quality(30)
    items = []

    def add(key, article, title, state, text):
        items.append({"key": key, "article": article, "title": title, "state": state, "text": text})

    add("identity", "Art. 3 og 50", "Hvem der står bag systemet",
        "ok" if b.get("org_name") and gov.get("contact") else "todo",
        f"Systemet hedder {b.get('product_name') or 'Talt'}, og {b.get('org_name')} står som udbyder i mærket. Kontakt: {gov.get('contact')}." if b.get("org_name") and gov.get("contact")
        else "Skriv organisationens navn under Udseende og en kontakt for AI-systemet her på siden. Navnet står i AI-mærket på al tekst, modellen skriver.")
    add("purpose", "Art. 5, 6 og bilag III", "Tilsigtet brug",
        "todo" if warns or not gov.get("purpose_confirmed") else "ok",
        ("Egne stilarter, der bør ses efter: " + "; ".join(f"{w['name']} ({', '.join(w['why'])})" for w in warns) + ". " if warns else "")
        + (f"Bekræftet {gov.get('purpose_confirmed')} af {gov.get('purpose_by') or 'admin'}: systemet bruges kun til diktering, rensning, omskrivning og referat og ikke til at vurdere personer, genkende følelser eller forberede afgørelser."
           if gov.get("purpose_confirmed") else "Bekræft her på siden, at systemet kun bruges som tilsigtet. Referater har et indbygget værn: de gengiver, hvad der blev sagt, og vurderer ikke personer."))
    add("notice", "Art. 50, stk. 1 og 5", "Brugeren får at vide, at det er AI", "ok",
        "Appen viser oplysningen ved første brug og under Om. Referater slutter med en synlig linje om, at de er skrevet af AI"
        + ("." if cfg.get("ai_visible_note", True) else " (slået fra af jer: sørg selv for, at læseren får det at vide)."))
    mark_on = cfg.get("ai_text_mark", True) and cfg.get("ai_log", True)
    add("marking", "Art. 50, stk. 2", "Maskinlæsbar mærkning af tekst, modellen har skrevet", "ok" if mark_on else "todo",
        f"Referater får et usynligt mærke i teksten. Alle svar har feltet ai med et signeret mærke. Aftryk af teksten gemmes i loggen ({store.mark_count()} mærker indtil nu), og alle kan kontrollere en tekst på /ai."
        if mark_on else "Mærket i teksten eller loggen er slået fra. Så kan tekst fra systemet ikke genkendes bagefter. Slå begge til igen, medmindre I mærker teksten på anden måde.")
    add("detect", "Art. 50, stk. 2", "Kontrol af, om en tekst kommer fra systemet", "ok",
        f"Siden /ai kontrollerer tekst og filer uden login. Offentlig nøgle til det signerede mærke: {signer.public}")
    add("literacy", "Art. 4", "AI-færdigheder hos brugerne",
        "ok" if acks and acks >= active else "todo",
        f"{acks} af {active} aktive brugere (seneste 30 dage) har kvitteret for vejledningen, version {GUIDE_VERSION}."
        + ("" if cfg.get("ai_require_ack") else " Kvittering er ikke påkrævet. Slå det til, hvis alle skal have læst vejledningen, før de kan bruge systemet."))
    add("models", "Art. 25 og 53", "Modeller og deres dokumentation",
        "ok" if gov.get("stt_doc") and gov.get("llm_doc") else "todo",
        f"Tale til tekst: {cfg.get('stt_model')}. Sprogmodel: {cfg.get('llm_model')}" + (f" (reserve: {cfg.get('llm_fallback_model')})" if cfg.get("llm_fallback_model") else "")
        + (f". Dokumentation: {gov.get('stt_doc')} og {gov.get('llm_doc')}." if gov.get("stt_doc") and gov.get("llm_doc") else ". Notér, hvor modeludbydernes dokumentation findes (link eller sagsnummer), for begge modeller."))
    add("oversight", "Art. 14, god praksis", "Menneskelig kontrol", "own",
        "Medarbejderen læser og godkender al tekst. Gatewayen kan ikke måle det. Skriv det ind i jeres retningslinjer, især for journaler, afgørelser og breve til borgere.")
    add("quality", "Art. 72, god praksis", "Overvågning af kvaliteten",
        "ok" if q["calls"] == 0 or (q["error_rate"] <= 0.05 and q["fallback_rate"] <= 0.10) else "todo",
        f"Seneste 30 dage: {q['calls']} kald, fejl i {q['error_rate']:.1%}, og værnet har brugt den rå tekst i {q['fallback_rate']:.1%} af dikteringerne. "
        + ("Det er inden for grænserne (5 % og 10 %)." if q["calls"] == 0 or (q["error_rate"] <= 0.05 and q["fallback_rate"] <= 0.10) else "Det er over grænserne (5 % og 10 %). Se på modellerne."))
    open_inc = store.open_incidents()
    add("incidents", "Art. 73, god praksis", "Hændelser og fejl", "ok" if not open_inc else "todo",
        "Brugere kan melde fejl i AI-tekst fra appen, og I kan skrive hændelser ind her. " + (f"{open_inc} hændelser er ikke afsluttet." if open_inc else "Ingen åbne hændelser."))
    add("register", "God praksis", "Jeres oversigt over AI-systemer", "own",
        "Hent AI-systemkortet her på siden, og læg det i jeres oversigt. Det er lavet ud fra opsætningen og er altid opdateret.")
    add("gdpr", "GDPR", "Databeskyttelse", "own", "AI-forordningen ændrer ikke GDPR. I er dataansvarlige for lyd og tekst og vurderer selv behovet for en konsekvensanalyse. Gatewayen gemmer hverken lyd eller tekst.")
    return {"version": version, "guide_version": GUIDE_VERSION, "items": items, "public_key": signer.public,
            "counts": {"ok": sum(i["state"] == "ok" for i in items), "todo": sum(i["state"] == "todo" for i in items), "own": sum(i["state"] == "own" for i in items)},
            "acks": acks, "active_users": active, "quality": q, "style_warnings": warns}


def system_card(store, cfg: dict, signer: Signer, version: str) -> str:
    """AI-systemkortet: det, organisationen lægger i sin oversigt over AI-systemer. Markdown."""
    c, b, gov = compliance(store, cfg, signer, version), cfg.get("branding") or {}, cfg.get("governance") or {}
    state = {"ok": "Opfyldt", "todo": "Mangler", "own": "Eget ansvar"}
    lines = [
        f"# AI-systemkort: {b.get('product_name') or 'Talt'}", "",
        f"Dannet {time.strftime('%d-%m-%Y %H:%M')} af Talt Gateway {version}. Kortet er lavet ud fra opsætningen og loggen i gatewayen.", "",
        "## Systemet", "",
        "| Felt | Indhold |", "|---|---|",
        f"| Navn | {b.get('product_name') or 'Talt'} |",
        f"| Organisation | {b.get('org_name') or 'Ikke oplyst'} |",
        f"| Kontakt for AI-systemet | {gov.get('contact') or 'Ikke oplyst'} |",
        "| Bygget på | Talt fra DigitalViden ApS (Talt Offentlig Licens) |",
        "| Formål | Diktering: medarbejderens tale laves om til tekst og renses sprogligt. Omskrivning af markeret tekst efter instruktion. Referat af længere tekst. |",
        "| Ikke beregnet til | Vurdering, scoring eller profilering af personer, genkendelse af følelser, identifikation på stemmen, automatiske afgørelser, optagelse af andre uden deres viden |",
        "| Risikoklasse | Begrænset risiko (gennemsigtighed, artikel 50). Ikke højrisiko ved tilsigtet brug |",
        f"| Tale til tekst | {cfg.get('stt_model')} på {_host(cfg.get('stt_url'))} |",
        f"| Sprogmodel | {cfg.get('llm_model')}" + (f" (reserve: {cfg.get('llm_fallback_model')})" if cfg.get("llm_fallback_model") else "") + f" på {_host(cfg.get('llm_url'))} |",
        f"| Modellernes dokumentation | {gov.get('stt_doc') or 'Ikke noteret'}; {gov.get('llm_doc') or 'Ikke noteret'} |",
        "| Data | Lyd og tekst behandles i gatewayen og gemmes ikke. Loggen indeholder antal, varighed, fejl, AI-mærker (id og aftryk) og kvitteringer |",
        "| Menneskelig kontrol | Medarbejderen læser og godkender al tekst |",
        f"| Mærkning | Usynligt mærke i referater: {'til' if cfg.get('ai_text_mark', True) else 'fra'}. Signeret mærke i alle svar. Log med aftryk: {'til' if cfg.get('ai_log', True) else 'fra'}. Synlig linje i referater: {'til' if cfg.get('ai_visible_note', True) else 'fra'} |",
        f"| Offentlig nøgle til mærket | {signer.public} (Ed25519) |",
        f"| Vejledning til brugere | Version {GUIDE_VERSION}. {c['acks']} af {c['active_users']} aktive brugere har kvitteret. Kvittering påkrævet: {'ja' if cfg.get('ai_require_ack') else 'nej'} |",
        "", "## Status på kravene", "", "| Krav | Regel | Status | Bemærkning |", "|---|---|---|---|",
    ]
    lines += [f"| {i['title']} | {i['article']} | {state[i['state']]} | {i['text'].replace('|', '/')} |" for i in c["items"]]
    lines += ["", "## Brug og kvalitet de seneste 30 dage", "", "| Type | Antal | Minutter lyd | Fejl | Rå tekst brugt |", "|---|---|---|---|---|"]
    for k, v in sorted(store.totals(30).items()):
        lines.append(f"| {k} | {v['count']} | {v['audio_minutes']} | {v['errors']} | {v['raw_fallbacks']} |")
    lines += ["", "## Hændelser og ændringer (seneste 50)", "", "| Tid | Type | Tekst | Status |", "|---|---|---|---|"]
    for e in store.events(50):
        lines.append(f"| {time.strftime('%d-%m-%Y %H:%M', time.localtime(e['ts']))} | {e['kind']} | {str(e['text']).replace('|', '/')} | {e['status'] or ''} |")
    lines += ["", "Kortet erstatter ikke jeres egen vurdering. Se AI-FORORDNINGEN.md i kildekoden for baggrunden.", ""]
    return "\n".join(lines)


def _host(url) -> str:
    m = re.match(r"^https?://([^/:]+)", str(url or ""))
    return m.group(1) if m else "ukendt"
