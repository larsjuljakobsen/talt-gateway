# Talt og EU's AI-forordning

Sådan er Talt indrettet efter forordning (EU) 2024/1689 om kunstig intelligens, og det skal I selv gøre, når I tager Talt i brug. Teksten er en vejledning fra DigitalViden ApS og ikke juridisk rådgivning. Status pr. 11. december 2026, efter ændringerne i Digital Omnibus (forordning (EU) 2026/1744), Kommissionens retningslinjer om artikel 50 (C/2026/6005) og adfærdskodeksen om mærkning af AI-skabt indhold fra juni 2026.

## Kort fortalt

- Talt er et AI-system med **begrænset risiko**. Den er ikke højrisiko og bruger ingen forbudt praksis, når den bruges som tilsigtet.
- To krav gælder i praksis: **gennemsigtighed** (artikel 50) og **AI-færdigheder** hos medarbejderne (artikel 4).
- **Kravene er bygget ind i gatewayen.** Tekst, en sprogmodel har skrevet, mærkes af sig selv. Brugeren får at vide, at det er AI. Alle kan kontrollere en tekst på gatewayens side `/ai`. Fanen *AI-forordningen* i styringsmodulet viser, hvad der er opfyldt, og hvad der mangler noget fra jer.
- I skal selv gøre fire ting: skrive jeres navn og en kontakt ind, bekræfte den tilsigtede brug, notere modellernes dokumentation og sørge for, at brugerne får vejledningen. Resten sker af sig selv.

## Hvem er udbyder, og hvem er idriftsætter?

| Sådan bruger I Talt | DigitalViden ApS | Jer |
|---|---|---|
| Uændret og under navnet Talt | Udbyder af softwaren | Idriftsætter |
| Under jeres eget navn eller med egne ændringer | Leverandør af kildekoden | I kan blive udbyder af jeres udgave |

Den, der sætter et AI-system i drift under sit eget navn, er udbyder efter forordningens artikel 3, nr. 3. Kommissionens retningslinjer siger det samme om den, der ændrer et system og tager det i brug under eget navn (punkt 11). Kører I Talt med jeres eget navn på appen, bør I derfor regne med, at udbyderens pligter efter artikel 50 er jeres.

Derfor er gatewayen bygget, så udbyderens pligter bliver opfyldt af den, der driver den. Mærket på teksten bærer jeres systemnavn og jeres organisations navn, det er signeret med jeres egen nøgle, og loggen ligger hos jer. DigitalViden får ingen data.

## Det er Talt beregnet til

En medarbejder dikterer sin egen tekst. Talt laver talen om til tekst med en talemodel og renser teksten sprogligt med en sprogmodel: fyldord fjernes, og der sættes tegn og afsnit. Medarbejderen kan også få en markeret tekst skrevet om efter en instruktion og få et referat af en længere tekst. Medarbejderen læser teksten og står inde for den.

Talt er **ikke** beregnet til at:
- genkende følelser eller identificere eller inddele personer ud fra stemmen;
- vurdere, score, rangordne eller profilere personer, fx ansøgere, medarbejdere, elever eller borgere;
- træffe eller forberede afgørelser automatisk;
- optage eller transskribere andre uden deres viden;
- levere tekst, som ingen har læst, før den bruges.

Bruger I Talt til noget af det, eller ændrer I den væsentligt, er I uden for den tilsigtede brug. Så skal I selv vurdere reglerne for jeres udgave, herunder om den bliver højrisiko efter bilag III.

Gatewayen har to værn mod det:
- Referater laves med en fast regel til modellen: gengiv, hvad der blev sagt, og vurdér aldrig de personer, der taler eller bliver omtalt.
- Egne stilarter, der ser ud til at bede modellen vurdere personer, slutte noget om følelser, stille diagnoser, forberede afgørelser eller tilføje indhold, bliver vist som en advarsel i fanen *AI-forordningen*. Advarslen stopper ikke stilarten. Beslutningen er jeres.

## Sådan er Talt klassificeret

| Regel | Vurdering | Sådan er det løst |
|---|---|---|
| Forbudt praksis (artikel 5) | Ikke relevant ved tilsigtet brug | Talt manipulerer ikke, scorer ikke og genkender ikke følelser. Værnet i referater holder modellen fra at slutte noget om følelser og personlighed. |
| Højrisiko (artikel 6 og bilag III) | Nej ved tilsigtet brug | Talt skriver medarbejderens egne ord ned og vurderer ikke personer. Det gælder også i sundhedsvæsen, sagsbehandling og forsyning. Reglerne for højrisiko i bilag III gælder fra 2. december 2027. |
| Brugeren skal vide, at det er AI (artikel 50, stk. 1 og 5) | Opfyldt af gatewayen og appen | Appen viser oplysningen ved første brug og under *Om*. Brugeren kvitterer for vejledningen. Referater slutter med en synlig linje. Siden `/ai` forklarer det for alle. Ren diktering falder efter retningslinjerne uden for stk. 1 (punkt 31), men oplysningen gives alligevel. |
| Maskinlæsbar mærkning af AI-skabt tekst (artikel 50, stk. 2) | Opfyldt af gatewayen | Se "Mærkningen" nedenfor. Transskription og sproglig rensning er almindelig redigering og mærkes ikke som AI-skabt (retningslinjerne, punkt 92). Omskrivning, egne stilarter, Prompt og referat mærkes. |
| Kontrol af mærket (artikel 50, stk. 2) | Opfyldt af gatewayen | Siden `/ai` og `POST /api/ai/verify`, uden login og uden at teksten forlader browseren. |
| Følelsesgenkendelse og biometrisk kategorisering (artikel 50, stk. 3) | Ikke relevant | Talt gør ingen af delene. |
| Tekst, der offentliggøres om forhold af offentlig interesse (artikel 50, stk. 4) | Jeres ansvar | Kravet om at oplyse, at teksten er AI-skabt, gælder ikke, når et menneske har gennemgået indholdet, og en person har ansvaret for offentliggørelsen. Stavekontrol alene tæller ikke som gennemgang (retningslinjerne, punkt 134 til 138). Den synlige linje under referater hjælper jer, hvis teksten sendes videre uændret. |
| AI-færdigheder (artikel 4) | Jeres ansvar, med værktøj fra gatewayen | Vejledningen ligger på `/vejledning`. Appen viser den første gang, og gatewayen tæller kvitteringerne. I kan kræve kvittering, før systemet kan bruges. |
| AI-modeller til almen brug (artikel 51 til 56) | Modeludbyderens ansvar | I vælger selv modeller. Notér, hvor deres dokumentation findes, i fanen *AI-forordningen*. Model og version står i AI-systemkortet. |

## Mærkningen

Tekst, en sprogmodel har skrevet, mærkes i tre lag. De supplerer hinanden, fordi intet enkelt lag holder til alt.

1. **Usynligt mærke i teksten.** Referater får en kort række tegn uden bredde sidst på op til 12 linjer. Tegnene ses ikke, men følger med, når teksten kopieres. Mærket bærer en udgave, en type og et id på 48 bit med kontrolsum. Det tåler ikke alt: et program, der fjerner usynlige tegn, fjerner også mærket. Derfor er der to lag mere.
2. **Signeret mærke.** Alle svar fra gatewayen har feltet `ai`. For tekst, modellen har skrevet, indeholder det et mærke, der er signeret med gatewayens egen nøgle (Ed25519). Bygger I Talt ind i egne systemer, kan I gemme mærket sammen med teksten eller lægge det i filens egenskaber.
3. **Aftryk i loggen.** Gatewayen gemmer mærkets id, typen, modellen, tidspunktet og aftryk af teksten: de første 12 bytes af SHA-256 for hele teksten og for hver linje på mindst 60 tegn, efter at store bogstaver, tegnsætning og punkttegn er fjernet. Selve teksten og brugeren gemmes ikke. Aftrykkene gemmes i to år. Med dem kan en kopieret linje genkendes, også når det usynlige mærke er væk.

### Feltet `ai`

```json
{"ok": true, "text": "...", "ai": {"system": "Eksempel Diktering", "provider": "Region Eksempel", "kind": "summary",
  "generated": true, "model": "gemma4:26b", "id": "a1b2c3d4e5f6", "created": "2026-12-11T10:00:00Z",
  "mark": "talt-ai1.<indhold>.<signatur>"}}
```

| `kind` | Betydning | `generated` | Usynligt mærke i teksten | I loggen |
|---|---|---|---|---|
| `transcription` | Rå tekst fra talemodellen, eller stilarten Ordret | `false` | Nej | Nej |
| `cleanup` | Tale til tekst, renset sprogligt | `false` | Nej | Nej |
| `rewrite` | Tekst omskrevet efter en talt eller skrevet instruktion | `true` | Nej | Ja |
| `restyle` | Diktering skrevet om af en egen stilart eller stilarten Prompt | `true` | Nej | Ja |
| `summary` | Referat af en længere tekst | `true` | Ja | Ja |

Omskrivninger og stilarter sættes ind ved markøren i det program, medarbejderen skriver i. Dér kan usynlige tegn ødelægge arbejdet, fx i kode, kommandoer og felter med kontrol af indholdet. Derfor får den tekst kun det signerede mærke og aftrykket i loggen. Det er en afvejning efter artikel 50, stk. 2, som kræver løsninger, så vidt det er teknisk muligt. Bygger I Talt ind i et system, hvor teksten havner i et dokument, kan I selv sætte det usynlige mærke med `aiact.watermark`.

### Formatet

- Det usynlige mærke: U+2063, så 30 tegn fra rækken U+200B, U+200C, U+200D, U+2060 (to bit pr. tegn), så U+2063. Indhold: udgave (1), type (0 `summary`, 1 `notes`, 2 `draft`, 3 `answer`), 6 bytes id og 1 byte kontrolsum (summen af id-bytes plus type plus 1, modulo 256).
- Det signerede mærke: `talt-ai1`, punktum, indholdet som JSON i base64url, punktum, Ed25519-signaturen over de to første dele i base64url. Indholdet har felterne `sys`, `by`, `kind`, `gen`, `model`, `id` og `t`.
- Den offentlige nøgle står på `/ai` og i `GET /api/ai/info`.
- Samme format bruges i Talts egen tjeneste til private. Koden ligger i `gateway/app/aiact.py` og er afprøvet mod de samme faste prøver som tjenestens kode.

### Kontrol

`POST /api/ai/verify` med `{"ids": [...], "hashes": [...], "mark": "..."}` svarer med de mærker, der findes i loggen, og om et signeret mærke er ægte. Siden `/ai` gør det for mennesker: sæt en tekst ind, eller vælg en Word- eller tekstfil. Teksten bliver i browseren. Kun mærke-id'er og aftryk sendes. Kontrollen kræver ikke login og er begrænset til 30 forespørgsler i minuttet pr. adresse.

Et svar uden fund betyder ikke, at et menneske har skrevet teksten. Mærket kan være fjernet, teksten kan være rettet, eller den kan komme fra et andet system.

### Det kan slås fra

I fanen *AI-forordningen* kan det usynlige mærke, den synlige linje og loggen slås fra hver for sig. Det bør I kun gøre, hvis I mærker teksten på anden måde. Statussen for kravet skifter til "Mangler", og ændringen står i ændringsloggen.

## Styring i gatewayen

Fanen *AI-forordningen* i styringsmodulet samler det, I skal kunne vise frem:

- **Status på kravene.** Tolv punkter med tilstanden Opfyldt, Mangler eller Jeres ansvar, hver med regel og en forklaring ud fra den aktuelle opsætning.
- **Ansvar og tilsigtet brug.** Kontakt for AI-systemet, henvisning til modellernes dokumentation og en bekræftelse af den tilsigtede brug med dato og navn.
- **Mærkning og oplysning.** Kontakterne til mærke, synlig linje, log og kvittering.
- **Kvitteringer.** Hvor mange af de aktive brugere, der har kvitteret for den gældende version af vejledningen. Som standard gemmes kun et aftryk af brugerens id. I kan vælge at gemme navnet.
- **Kvalitet.** Andel fejl og andel dikteringer, hvor værnet måtte bruge den rå tekst i stedet for modellens. Over 5 % fejl eller 10 % rå tekst giver status "Mangler".
- **Hændelser og ændringer.** Brugernes meldinger om fejl i AI-tekst (fra appens menu), hændelser I selv skriver ind, og en log over alle ændringer af opsætningen med tidspunkt og hvem. Nøgler, logo, ordliste og stilarters tekst skrives ikke i loggen.
- **AI-systemkort.** En Markdown-fil med systemets navn, formål, risikoklasse, modeller, mærkning, status på kravene, brug og hændelser. Den er lavet til jeres oversigt over AI-systemer og er altid dannet ud fra den aktuelle opsætning.

Det gemmer gatewayen til det formål: mærke-id'er med aftryk, aftryk af aktive brugeres id med seneste dato, kvitteringer, hændelser og ændringslog. Lyd og tekst gemmes stadig aldrig.

## Det gør DigitalViden som udbyder af softwaren

- Beskriver den tilsigtede brug og begrænsningerne (denne side, README og vejledningen).
- Har bygget mærkning, kontrol, oplysning, kvittering, værn og styring ind, så de virker uden opsætning.
- Har indbygget værn i rensningen: svarer sprogmodellen på teksten i stedet for at rense den, forkorter den kraftigt eller fejler den, bruges den rå tekst fra talemodellen.
- Gemmer hverken lyd eller tekst og modtager ingen data fra jeres gateway.
- Leverer vejledning til brugerne, så I kan opfylde kravet om AI-færdigheder.
- Følger op på fejl og sikkerhed via Issues og [SECURITY.md](SECURITY.md).

## Det skal I gøre

1. **Skriv jeres navn og en kontakt ind.** Organisationens navn under *Udseende* og kontakten under *AI-forordningen*. De står i mærket og på `/ai`.
2. **Bekræft den tilsigtede brug** i fanen *AI-forordningen*, og hold øje med advarsler om egne stilarter.
3. **Notér modellernes dokumentation.** Vælg modeller, hvor udbyderen har offentliggjort dokumentation.
4. **Sørg for, at brugerne får vejledningen.** Appen viser den første gang. Slå kravet om kvittering til, hvis alle skal have læst den. I må gerne tilpasse `gateway/app/static/vejledning.html`. Hæv `GUIDE_VERSION` i `aiact.py`, når I ændrer den væsentligt, så brugerne kvitterer igen.
5. **Fasthold, at medarbejderen læser og står inde for teksten.** Det gælder især journaler, afgørelser og breve til borgere.
6. **Lad mærkningen være slået til**, og fjern ikke mærket fra tekst, I sender videre.
7. **Læg AI-systemkortet i jeres oversigt over AI-systemer.**
8. **Følg hændelserne.** Luk dem, når de er behandlet. Alvorlige fejl i selve programmet melder I til DigitalViden.
9. **Offentliggør I tekst om forhold af offentlig interesse**, så sørg for, at et menneske har gennemgået indholdet, og at en person har ansvaret.
10. **Husk databeskyttelsen.** AI-forordningen ændrer ikke GDPR. I er dataansvarlige for lyd og tekst og vurderer selv behovet for en konsekvensanalyse.

## Forbehold

- Det usynlige mærke i tekst er skrøbeligt, og der findes endnu ingen fælles europæisk standard for mærkning af tekst. Adfærdskodeksen regner med en fælles løsning for vandmærker senest 2. februar 2027. Talts format er åbent og beskrevet ovenfor, så det kan skiftes ud, når standarden kommer.
- Sprogmodeller, som I selv kører, kan give mulighed for et statistisk vandmærke i selve ordvalget. Det bruger Talt ikke, fordi gatewayen skal virke med enhver OpenAI-kompatibel server.
- DigitalViden har ikke underskrevet adfærdskodeksen. Den er frivillig. Uden underskrift skal udbyderen selv kunne vise, at løsningen er tilstrækkelig. Denne side og AI-systemkortet er lavet til det.
- Vurderingen af, at rensning er almindelig redigering, og at omskrivning ved markøren kan nøjes med to lag, er DigitalVidens. Få den set efter af jeres egen jurist, hvis I er i tvivl.

## Frister

| Dato | Hvad |
|---|---|
| 2. februar 2025 | Forbud (artikel 5) og AI-færdigheder (artikel 4) gælder |
| 2. august 2026 | Gennemsigtighed (artikel 50) gælder |
| 2. december 2026 | Maskinlæsbar mærkning gælder også systemer, der var på markedet før 2. august 2026 |
| 2. februar 2027 | Adfærdskodeksens frist for en fælles løsning for vandmærker |
| 2. december 2027 | Krav til højrisikosystemer i bilag III |

Overtrædelse af artikel 50 kan give bøder på op til 15 mio. euro eller 3 % af den årlige omsætning. Digitaliseringsstyrelsen er centralt kontaktpunkt for AI-forordningen i Danmark.

## Kilder

- AI-forordningen, konsolideret efter Digital Omnibus: https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/dan/pdf
- Kommissionens retningslinjer om artikel 50 (C/2026/6005): https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=OJ%3AC_202606005
- Adfærdskodeksen om gennemsigtighed for AI-skabt indhold: https://digital-strategy.ec.europa.eu/en/policies/code-practice-ai-generated-content
- Kommissionens side om retningslinjerne: https://digital-strategy.ec.europa.eu/policies/guidelines-transparency-ai-generated-content
- Kommissionens eksempler på højrisiko inden for ansættelse: https://ai-act-service-desk.ec.europa.eu/en/employment-0
- Dansk Industris overblik over frister: https://www.danskindustri.dk/vi-radgiver-dig/virksomhedsregler-og-varktojer/ai/aiact-overblik-over-eus-lovgivning-om-kunstig-intelligens/
