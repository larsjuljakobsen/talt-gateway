# Talt og EU's AI-forordning

Sådan er Talt indrettet efter forordning (EU) 2024/1689 om kunstig intelligens, og det skal I selv gøre, når I tager Talt i brug. Teksten er en vejledning fra udbyderen og ikke juridisk rådgivning. Status pr. 2. december 2026, efter ændringerne i Digital Omnibus (forordning (EU) 2026/1744).

## Kort fortalt

- Talt er et AI-system med **begrænset risiko**. Den er ikke højrisiko og bruger ingen forbudt praksis, når den bruges som tilsigtet.
- **DigitalViden ApS er udbyder.** Organisationen, der tager Talt i brug, er **idriftsætter**.
- To krav gælder i praksis: **gennemsigtighed** (artikel 50) og **AI-færdigheder** hos medarbejderne (artikel 4).
- I opfylder dem ved at følge tjeklisten nederst og give medarbejderne [vejledningen til brugerne](docs/til-brugerne.md).

## Det er Talt beregnet til

En medarbejder dikterer sin egen tekst. Talt laver talen om til tekst med en talemodel og renser teksten sprogligt med en sprogmodel: fyldord fjernes, og der sættes tegn og afsnit. Medarbejderen læser teksten og står inde for den.

Talt er **ikke** beregnet til at:
- genkende følelser eller identificere eller inddele personer ud fra stemmen;
- vurdere, score eller profilere personer;
- træffe eller forberede afgørelser automatisk;
- optage eller transskribere andre uden deres viden;
- levere tekst, som ingen har læst, før den bruges.

Bruger I Talt til noget af det, eller ændrer I den væsentligt, er I uden for den tilsigtede brug. Så skal I selv vurdere reglerne for jeres udgave, og I kan få udbyderens pligter.

## Sådan er Talt klassificeret

| Regel | Vurdering | Sådan er det løst |
|---|---|---|
| Forbudt praksis (artikel 5) | Ikke relevant | Talt manipulerer ikke, scorer ikke og genkender ikke følelser. |
| Højrisiko (artikel 6 og bilag III) | Nej ved tilsigtet brug | Talt skriver medarbejderens egne ord ned og vurderer ikke personer. Det gælder også i sundhedsvæsen, sagsbehandling og forsyning. Reglerne for højrisiko gælder først fra 2. december 2027. |
| Brugeren skal vide, at det er AI (artikel 50, stk. 1) | Opfyldt | Det står i appen under *Om*, i Microsoft Store og i vejledningen til brugerne. |
| Maskinlæsbar mærkning af AI-skabt indhold (artikel 50, stk. 2) | Undtaget for almindelig rensning. Mærket for omskrivning og referat | Rensning er en hjælpefunktion til almindelig redigering og ændrer ikke indholdet. Omskrivning efter instruktion og referater kan ændre mere. Derfor mærker gatewayen alle svar i API'et med feltet `ai` (se nedenfor). |
| Følelsesgenkendelse og biometrisk kategorisering (artikel 50, stk. 3) | Ikke relevant | Talt gør ingen af delene. |
| Tekst, der offentliggøres om forhold af offentlig interesse (artikel 50, stk. 4) | Jeres ansvar | Kravet om at oplyse, at teksten er AI-skabt, gælder ikke, når et menneske har gennemgået indholdet, og en person har ansvaret for offentliggørelsen. Stavekontrol alene tæller ikke som gennemgang. |
| AI-færdigheder (artikel 4) | Jeres ansvar, med materiale fra os | Giv brugerne [vejledningen](docs/til-brugerne.md), og notér, hvem der har fået den. |
| AI-modeller til almen brug (artikel 51 til 56) | Modeludbyderens ansvar | Pligterne ligger hos dem, der udgiver modellerne. I vælger selv modeller. Notér model og version i jeres oversigt. |

### Mærkningen i API'et

Alle svar med tekst fra gatewayen har et felt `ai`:

```json
{"ok": true, "text": "...", "ai": {"system": "Talt Gateway", "kind": "cleanup", "generated": false}}
```

| `kind` | Betydning | `generated` |
|---|---|---|
| `transcription` | Rå tekst fra talemodellen | `false` |
| `cleanup` | Tale til tekst, renset sprogligt | `false` |
| `rewrite` | Tekst omskrevet efter en talt eller skrevet instruktion | `true` |
| `summary` | Referat af en længere tekst | `true` |

Talt til Windows sætter teksten ind som ren tekst i det program, medarbejderen skriver i. Et teknisk mærke kan ikke følge med ren tekst over i et andet program. Derfor er reglen, at medarbejderen læser teksten og står inde for den. Bygger I Talt ind i egne systemer via API'et, kan I gemme feltet `ai` sammen med teksten.

## Det gør DigitalViden som udbyder

- Beskriver den tilsigtede brug og begrænsningerne (denne side og README).
- Oplyser tydeligt i appen, at Talt bruger AI, og at teksten skal læses igennem.
- Mærker svarene maskinlæsbart i API'et.
- Har indbygget værn: svarer sprogmodellen på teksten i stedet for at rense den, forkorter den kraftigt eller fejler den, bruges den rå tekst fra talemodellen.
- Gemmer hverken lyd eller tekst. Statistikken indeholder antal, varighed og fejl, aldrig indhold eller brugere.
- Leverer vejledning til brugerne, så I kan opfylde kravet om AI-færdigheder.
- Følger op på fejl og sikkerhed via Issues og [SECURITY.md](SECURITY.md).

## Det skal I gøre som idriftsætter

1. **Brug Talt som tilsigtet.** Se listen ovenfor.
2. **Fortæl brugerne, at det er AI.** Giv dem [vejledningen](docs/til-brugerne.md), fx ved udrulningen eller på intranettet. Notér, hvem der har fået den. Det er jeres dokumentation for AI-færdigheder.
3. **Fasthold, at medarbejderen læser og står inde for teksten.** Det gælder især journaler, afgørelser og breve til borgere.
4. **Skriv Talt ind i jeres oversigt over AI-systemer.** Forslag til tekst står nedenfor.
5. **Notér modeller og versioner**, og vælg modeller, hvor udbyderen har offentliggjort dokumentation.
6. **Lav egne stilarter med omtanke.** En stilart må sætte teksten op, fx som journalnotat. Den må ikke bede modellen tilføje vurderinger, diagnoser, konklusioner eller andet, medarbejderen ikke har sagt.
7. **Offentliggør I tekst om forhold af offentlig interesse**, så sørg for, at et menneske har gennemgået indholdet, og at en person har ansvaret.
8. **Husk databeskyttelsen.** AI-forordningen ændrer ikke GDPR. I er dataansvarlige for lyd og tekst og vurderer selv behovet for en konsekvensanalyse.

### Forslag til jeres oversigt over AI-systemer

| Felt | Tekst |
|---|---|
| Navn | Talt (evt. jeres eget navn) |
| Formål | Diktering: medarbejderens tale laves om til tekst og renses sprogligt |
| Udbyder | DigitalViden ApS. Drift: egen organisation |
| Modeller | Talemodel og sprogmodel, som I har valgt, med version |
| Risikoklasse | Begrænset risiko (gennemsigtighed, artikel 50). Ikke højrisiko |
| Data | Lyd og tekst behandles på egen server og gemmes ikke |
| Menneskelig kontrol | Medarbejderen læser og godkender al tekst |
| Oplysning til brugere | Vejledning udleveret, og oplysning i appen |

## Frister

| Dato | Hvad |
|---|---|
| 2. februar 2025 | Forbud (artikel 5) og AI-færdigheder (artikel 4) gælder |
| 2. august 2026 | Gennemsigtighed (artikel 50) gælder. Tilsynet med AI-færdigheder begynder |
| 2. december 2026 | Maskinlæsbar mærkning gælder også systemer, der var på markedet før 2. august 2026 |
| 2. december 2027 | Krav til højrisikosystemer i bilag III |

I Danmark fører Digitaliseringsstyrelsen, Datatilsynet og Domstolsstyrelsen tilsyn.

## Kilder

- AI-forordningen: https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- Kommissionens spørgsmål og svar om artikel 50: https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act
- Kommissionens retningslinjer om artikel 50 (C/2026/6005): https://eur-lex.europa.eu/eli/C/2026/6005
- Kommissionens spørgsmål og svar om AI-færdigheder: https://digital-strategy.ec.europa.eu/en/faqs/ai-literacy-questions-answers
- Digitaliseringsstyrelsens vejledning om AI-færdigheder: https://digst.dk/media/dlhcbfk0/vejledning-i-ai-faerdigheder.pdf
