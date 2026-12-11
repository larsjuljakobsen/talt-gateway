# Talt til organisationer

Diktering med organisationens egne modeller. Brugeren holder en tast nede, taler og slipper, og den rensede tekst står der, hvor markøren er, i alle programmer. Lyden går kun til organisationens egen server, og intet gemmes hos DigitalViden.

Gratis for offentlige myndigheder og offentlige virksomheder i EU og EØS under [Talt Offentlig Licens](LICENSE).

## Hvem må hvad

| | |
|---|---|
| **Læse kildekoden** | Alle. I må også lave en kopi (fork) på GitHub for at sende forbedringer. |
| **Bruge Talt i drift** | Kun berettigede: offentlige myndigheder (stat, regioner, kommuner og offentligretlige organer), offentlige virksomheder som fx DSB og Energinet, og institutioner, der overvejende er offentligt finansieret, i EU og EØS. Det gælder også, når de driver forretning. |
| **Ændre og dele** | Berettigede må ændre Talt, kalde deres tilpassede udgave, hvad de vil, og give den videre til andre berettigede. Retten er varig. |
| **Leverandører** | Må installere, drive og tilpasse Talt for berettigede, også som hostet tjeneste for flere, og tage betaling for arbejde og drift. |
| **Ikke tilladt** | At sælge Talt, tage betaling for selve softwaren eller bygge den ind i produkter og tjenester til andre end berettigede. Det kræver en kommerciel licens: kontakt@digitalviden.nu |
| **AI-forordningen** | Kravene er bygget ind: mærkning af AI-skabt tekst, oplysning til brugeren, kontrol af tekst og en styringsside med status. Med jeres eget navn på appen kan I blive udbyder af jeres udgave. Se [AI-FORORDNINGEN.md](AI-FORORDNINGEN.md). |
| **Ansvar** | Den organisation, der tager Talt i brug, overtager ansvaret for den i sin egen drift: sikkerhed, modeller, personoplysninger og kontrol af den tekst, Talt danner. |

Talt er ikke open source. Kildekoden er tilgængelig på vilkårene i [licensen](LICENSE), som er den tekst, der gælder.

```
Talt til Windows  ──  Entra ID-login  ──>  Talt Gateway (Docker)
                                             ├── tale til tekst: jeres model (Whisper, Røst, Hviske ...)
                                             ├── rensning: jeres sprogmodel (Gemma, Llama, Azure OpenAI ...)
                                             └── styringsmodul på /admin
```

| Mappe | Indhold |
|---|---|
| [`gateway/`](gateway) | Talt Gateway: serveren, som appen taler med, og styringsmodulet |
| [`windows/`](windows) | Talt til Windows: appen, MSIX-pakken og politikker til Intune og gruppepolitik (ADMX) |

## Kom i gang

Det kræver en server med Docker og et NVIDIA-grafikkort, og adgang til at registrere en app i Microsoft Entra ID.

**1. Start gatewayen med modeller**

```bash
mkdir talt && cd talt
curl -LO https://raw.githubusercontent.com/larsjuljakobsen/talt-gateway/main/gateway/docker-compose.yml
curl -L -o .env https://raw.githubusercontent.com/larsjuljakobsen/talt-gateway/main/gateway/.env.example
# Til en hurtig test: sæt AUTH_MODE=none i .env
docker compose up -d
docker compose exec ollama ollama pull gemma4:26b
```

Åbn `http://<server>:8080/admin` og tryk **Status › Test nu**. Gatewayen hentes som færdigt image fra `ghcr.io/larsjuljakobsen/talt-gateway`.

**2. Brug jeres egne modeller.** Har I allerede modeller kørende, så skriv deres adresser og navne i styringsmodulet under **Modeller**. Begge forbindelser følger OpenAI-standarden (`/audio/transcriptions` og `/chat/completions`), så I kan pege på næsten alt. Speaches og Ollama i `docker-compose.yml` kan så fjernes.

**3. Login.** Registrér appen i Entra ID med rollerne `Talt.User` og `Talt.Admin` som beskrevet i [gateway/docs/entra.md](gateway/docs/entra.md). Sæt `AUTH_MODE=oidc` i `.env`, og sæt en reverse proxy med TLS foran port 8080.

**4. Udrul appen.** Installér *Talt* fra Microsoft Store via Intune eller Firmaportal, eller byg jeres egen pakke med eget navn og certifikat (se [windows/README.md](windows/README.md)). Importér ADMX-skabelonen fra [`windows/admx`](windows/admx), og sæt **Serverens adresse** til jeres gateway. Resten henter appen fra gatewayen.

**5. Tilpas.** I styringsmodulet sætter I fælles ordliste, egne stilarter (fx *Journalnotat*), produktnavn, logo og farver.

Mere i [gateway/README.md](gateway/README.md).

## AI-forordningen

Talt er et AI-system med begrænset risiko efter EU's AI-forordning. Kravene er bygget ind i gatewayen, så den, der driver den, opfylder dem uden selv at bygge noget:

- **Mærkning.** Tekst, en sprogmodel har skrevet (omskrivning, egne stilarter, referat), mærkes af sig selv: et usynligt mærke i referater, et signeret mærke i alle svar og et aftryk i en log. Tale, der kun er skrevet ned og renset, er brugerens egne ord og mærkes ikke.
- **Oplysning.** Appen fortæller ved første brug, at det er AI, og brugeren kvitterer for vejledningen. Referater slutter med en synlig linje.
- **Kontrol.** På gatewayens side `/ai` kan alle tjekke, om en tekst er skrevet af AI i systemet. Teksten forlader ikke browseren.
- **Værn.** Referater gengiver, hvad der blev sagt, og vurderer ikke personer. Egne stilarter, der beder om vurderinger, giver en advarsel.
- **Styring.** Fanen *AI-forordningen* i styringsmodulet viser status på hvert krav, kvitteringer, kvalitet, hændelser og ændringer, og danner et AI-systemkort til jeres oversigt over AI-systemer.

- [Talt og EU's AI-forordning](AI-FORORDNINGEN.md): roller, klassificering, mærkningens format og tjekliste til jer.
- [Sådan bruger du Talt](docs/til-brugerne.md): vejledningen til brugerne. Den vises også i appen og dækker kravet om AI-færdigheder.

## Opdateringer

- **Gatewayen:** `docker compose pull && docker compose up -d`. Nye udgaver får et versionsnummer (fx `v0.2.0`) under [Releases](https://github.com/larsjuljakobsen/talt-gateway/releases). Vil I styre opdateringerne selv, så skriv versionen i stedet for `latest` i `docker-compose.yml`.
- **Appen fra Microsoft Store** opdaterer sig selv. Bygger I selv pakken, så kør byggekæden igen og udrul den nye MSIX.
- Klik **Watch › Custom › Releases** øverst på siden for at få besked om nye udgaver.

## Spørgsmål, fejl og forbedringer

- **Fejl og ønsker:** opret et [issue](https://github.com/larsjuljakobsen/talt-gateway/issues).
- **Spørgsmål og erfaringer mellem organisationer:** brug [Discussions](https://github.com/larsjuljakobsen/talt-gateway/discussions).
- **Bidrag med kode:** send en pull request. Se [CONTRIBUTING.md](CONTRIBUTING.md).
- **Sikkerhedshuller:** skriv til kontakt@digitalviden.nu i stedet for at oprette et issue. Se [SECURITY.md](SECURITY.md).

## In English

Talt lets users dictate into any Windows application using the organisation's own speech recognition and language models. Audio and text are only sent to the organisation's own Talt Gateway and are never stored. Anyone may read the source code. Use in production is limited to public authorities, publicly owned companies and predominantly publicly funded institutions in the EU and EEA, free of charge under the Talt Public Licence (the Danish text in `LICENSE` governs). Talt is source-available, not open source. Quick start: run `gateway/docker-compose.yml`, open `/admin`, point the two OpenAI-compatible connections to your models, register the app in Entra ID (`gateway/docs/entra.md`), and deploy the Windows app from the Microsoft Store or build your own MSIX. Issues and pull requests are welcome.

Bygget på Talt fra DigitalViden ApS · https://digitalviden.nu/apps/talt
