# Bidrag til Talt

Tak, fordi I vil gøre Talt bedre. Forbedringer, som én organisation laver, kommer alle de andre til gode.

## Fejl og ønsker

Opret et [issue](https://github.com/larsjuljakobsen/talt-gateway/issues) og beskriv:

- hvad I gjorde, hvad I forventede, og hvad der skete;
- versionen af gatewayen (står i styringsmodulet) og af appen (står under *Om* i indstillingerne);
- hvilke modeller I bruger.

Send aldrig lyd, tekst fra borgere eller patienter, nøgler eller interne adresser i et issue.

## Kode

1. Lav en fork, og opret en gren til ændringen.
2. Kør testene, før I sender:
   - gateway: `cd gateway && pip install -r requirements.txt pytest && python -m pytest -q`
   - Windows: `cd windows && dotnet test Talt.Core.Tests`
3. Send en pull request mod `main` med en kort beskrivelse af, hvad ændringen gør, og hvorfor.

Hold ændringerne små og afgrænsede. Én ting pr. pull request er nemmest at gennemgå. Større ændringer, fx nye funktioner i appen eller ændringer i API'et, er nemmest at aftale i et issue først.

## Rettigheder

Ved at sende en ændring giver I DigitalViden ApS ret til at bruge, ændre og udgive den, også under andre licenser, jf. punkt 6 i [licensen](LICENSE). I indestår samtidig for, at I har ret til at give den ret, også på jeres arbejdsgivers vegne. Ændringen udgives derefter for alle under Talt Offentlig Licens.

## Udgivelser

DigitalViden gennemgår pull requests og udgiver nye versioner under [Releases](https://github.com/larsjuljakobsen/talt-gateway/releases). Gatewayen bygges automatisk som Docker-image ved hver udgivelse.
