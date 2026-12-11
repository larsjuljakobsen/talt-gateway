# Talt Gateway

Diktering med organisationens egne modeller. Brugeren holder en tast nede, taler og slipper, og den rensede tekst står der, hvor markøren er. Gatewayen sender lyden til jeres egen tale til tekst-model, renser teksten med jeres egen sprogmodel og sender den tilbage. **Lyd og tekst gemmes aldrig.**

Bygget på Talt fra DigitalViden ApS. Gratis for offentlige myndigheder og offentlige virksomheder i EU og EØS under Talt Offentlig Licens (se `LICENSE`).

```
Talt-app (Windows, Mac, iPhone)  ──  Entra ID-login  ──>  Talt Gateway (denne container)
                                                            ├── Tale til tekst: OpenAI /audio/transcriptions
                                                            │     (Speaches/faster-whisper, Røst, Hviske, Whisper)
                                                            ├── Rensning: OpenAI /chat/completions
                                                            │     (Ollama eller vLLM med Gemma 4, Azure OpenAI m.fl.)
                                                            ├── Styringsmodul på /admin (kun rollen Talt.Admin)
                                                            └── SQLite i /data: opsætning og statistik, aldrig indhold
```

## Kom i gang på 10 minutter

```bash
cp .env.example .env            # til en hurtig test: sæt AUTH_MODE=none
docker compose up -d            # henter ghcr.io/larsjuljakobsen/talt-gateway
docker compose exec ollama ollama pull gemma4:26b
open http://localhost:8080/admin   # Status › Test nu
```

Med `AUTH_MODE=none` er der intet login, og alle er admin. Brug det kun på egen maskine.

Til drift: opsæt Entra som beskrevet i [docs/entra.md](docs/entra.md), sæt `AUTH_MODE=oidc`, og sæt en reverse proxy med TLS foran port 8080.

## Modeller

Alt kan ændres i styringsmodulet under **Modeller** uden genstart. Begge forbindelser følger OpenAI-standarden, så gatewayen kan pege på næsten alt.

| Opgave | Forslag | Bemærkning |
|---|---|---|
| Tale til tekst | `Systran/faster-whisper-large-v3` i Speaches | Fungerer med det samme |
| Tale til tekst, dansk | Røst v3 (CoRal, Alexandra Instituttet), Hviske v3 | Skal konverteres til CTranslate2-format for at køre i Speaches, eller køres i en anden OpenAI-kompatibel server |
| Rensning | `gemma4:26b` (MoE, ca. 4B aktive parametre) i Ollama | Hurtig og god til dansk. `gemma4:31b` giver lidt bedre sprog, men er langsommere |
| Referater | Samme som rensning, eller en større model | Sættes i feltet *Model til referater* |

Tænker modellen højt (thinking), fjerner gatewayen tankerne fra svaret. Vil I slå det fra i modellen, kan I fx skrive `{"reasoning_effort":"none"}` i *Ekstra parametre*.

Gatewayen har samme værn som Talts egen server: svarer modellen på teksten, kommenterer den lydkvaliteten, forkorter den teksten kraftigt eller fejler den, så bruges den rå transskription. Brugeren får altid tekst.

## Styringsmodulet (/admin)

Kun brugere med rollen **Talt.Admin**.

- **Status:** test af begge modeller med den gemte opsætning.
- **Modeller:** adresser, modelnavne, nøgler, tidsgrænser.
- **Sprog og ordliste:** standardsprog, længste diktering, fælles ordliste med fagord og navne (lægges oven i brugerens egen).
- **Stilarter:** slå de indbyggede til og fra, og lav organisationens egne (fx *Journalnotat*). Instruktionen fortæller modellen, hvordan teksten skal se ud.
- **Udseende:** produktnavn, organisation, farver, logo og supporttekst. Appen henter det ved start.
- **Statistik:** antal, minutter lyd, fejl og svartid pr. dag. Ingen indhold og ingen brugere.
- **AI-forordningen:** status på hvert krav, ansvar og tilsigtet brug, mærkning, kvitteringer for vejledningen, hændelser og ændringslog, og AI-systemkortet til jeres oversigt over AI-systemer.

Uden login: `/ai` (sådan bruges AI, og kontrol af om en tekst er skrevet af AI i systemet) og `/vejledning` (vejledningen til brugerne).

## API

Samme handlinger som Talts egen server, så appen kun skal have en anden adresse og et login. Alle kald kræver `Authorization: Bearer <access token>` med rollen Talt.User eller Talt.Admin.

| Kald | Indhold | Svar |
|---|---|---|
| `GET /api/config` | | udseende, stilarter, sprog, grænser |
| `POST /api?a=transcribe&mode=normal&lang=da&dur_ms=` | lyd (m4a eller wav) | `{text, language}` |
| `POST /api?a=transcribe&mode=rewrite&sel_len=N` | N bytes markeret tekst (UTF-8) + lyd | `{text, instruction}` |
| `POST /api?a=stt&sid=<uuid>&seq=0&lang=da&spoken=` | én bid lyd af en lang diktering | `{text, spoken}` (rå tekst) |
| `POST /api?a=finish` | `{sid, text, mode, spoken, vocab, instruction, selection}` | `{text}` (renset samlet) |
| `POST /api?a=rewrite` | `{text, instruction, lang}` | `{text}` |
| `POST /api?a=condense` | `{text, title, lang}` | `{text}` (referat med AI-mærke) |
| `POST /api?a=ack` | `{}` | brugeren kvitterer for vejledningen |
| `POST /api?a=report` | `{category, text}` | brugeren melder en fejl i AI-tekst |
| `GET /api/ai/info` (uden login) | | system, organisation, offentlig nøgle, modeller |
| `POST /api/ai/verify` (uden login) | `{ids, hashes, mark}` | mærker fundet i loggen, og om et signeret mærke er ægte |

`mode` er en af stilarterne fra `/api/config`: `normal`, `casual`, `formal`, `mail`, `notes`, `prompt`, `verbatim`, organisationens egne `custom:<id>`, eller `custom` med brugerens egen stil i headeren `x-talt-instruction` (base64). Brugerens egen ordliste sendes i `x-talt-vocab` (base64).

Lange dikteringer sendes i bidder til `stt`, mens brugeren taler, og renses samlet i `finish`, når brugeren er færdig. Så kommer teksten hurtigt, også efter flere minutters tale. Bidderne er bundet til den bruger, der sendte dem.

Alle svar med tekst har feltet `ai` med `system`, `provider`, `kind` og `generated`. Har sprogmodellen skrevet teksten (`rewrite`, `restyle`, `summary`), er `generated` sand, og feltet har også `id`, `created`, `model` og et signeret `mark`. Referater bærer desuden et usynligt mærke i teksten og en synlig linje til sidst. Det er mærkningen efter AI-forordningens artikel 50, se [AI-FORORDNINGEN.md](../AI-FORORDNINGEN.md). `GET /api/config` har `ai_notice`, som appen viser brugeren, og `ai` med vejledningens version og om brugeren har kvitteret.

Fejl har formen `{error, code}`: `auth` (401), `role` (403), `bad_chunk` (400), `too_long` (413), `ack_required` (428, når organisationen kræver kvittering for vejledningen), `rate` (429), `backend` (502).

Interaktiv dokumentation: `/api/docs`.

## Drift

- **Data:** `/data/talt.db` indeholder opsætning (inkl. nøgler til modellerne) og daglig statistik. Tag backup af volumen `talt-data`.
- **Logning:** kun handling, tid og fejl. Aldrig lyd, tekst eller brugernavne.
- **Skalering:** én container klarer mange brugere, fordi det tunge arbejde sker i modelserverne. Kører I flere kopier på samme database, ser de ændringer i opsætningen inden for 15 sekunder.
- **Sikkerhed:** containeren kører som almindelig bruger. Tokens kontrolleres mod issuer, audience, udløb og signatur. Kun tildelte brugere kan logge ind, når `appRoleAssignmentRequired` er slået til i Entra.

## Udvikling

```bash
pip install -r requirements.txt pytest
python -m pytest -q          # tests med falske modelservere og et selvlavet login
AUTH_MODE=none DATA_PATH=./dev.db STT_URL=http://localhost:8000/v1 LLM_URL=http://localhost:11434/v1 \
  uvicorn app.main:app --reload --port 8080
```

| Fil | Indhold |
|---|---|
| `app/main.py` | API og styringsmodulets endpoints |
| `app/auth.py` | OIDC-login og roller |
| `app/backends.py` | forbindelser til modellerne |
| `app/clean.py` | rensning og værn |
| `app/prompts.py` | prompts til rensning, omskrivning og referat |
| `app/store.py` | opsætning og statistik i SQLite |
| `app/static/admin.html` | styringsmodulet |

## Licens

Talt Offentlig Licens 1.1. Alle må læse kildekoden. Brug i drift kræver, at organisationen er berettiget: offentlige myndigheder, offentlige virksomheder (fx statslige og kommunale selskaber inden for transport, energi og forsyning) og overvejende offentligt finansierede institutioner i EU og EØS. De må bruge, ændre, videreudvikle og dele Talt gratis, og retten er varig. Leverandører må drive Talt for dem, også som hostet tjeneste. Ingen må sælge Talt eller bygge det ind i produkter til andre. Den, der tager Talt i brug, overtager ansvaret for den i sin egen drift. Teksten "Bygget på Talt fra DigitalViden ApS" skal blive stående. Se `LICENSE`.
