# Komponenter fra andre

Talt bruger komponenterne herunder. De er omfattet af deres egne licenser og ikke af Talt Offentlig Licens. Versionerne er dem, der blev brugt ved udgivelsen, og kan være nyere i en senere bygning.

## Talt til Windows

| Komponent | Licens | Ophavsret |
|---|---|---|
| [.NET 8 runtime og WPF](https://github.com/dotnet/runtime) | MIT | © .NET Foundation and Contributors |
| [NAudio 2.2.1](https://github.com/naudio/NAudio) | MIT | © Mark Heath |
| [Microsoft.Identity.Client 4.92 (MSAL)](https://github.com/AzureAD/microsoft-authentication-library-for-dotnet) | MIT | © Microsoft Corporation |
| [Microsoft.IdentityModel.Abstractions](https://github.com/AzureAD/azure-activedirectory-identitymodel-extensions-for-dotnet) | MIT | © Microsoft Corporation |
| Microsoft.Identity.Client.NativeInterop | Microsofts licens, som følger med pakken | © Microsoft Corporation |

## Talt Gateway

Docker-imaget indeholder hver pakkes egen licenstekst i `site-packages/<pakke>.dist-info/`.

| Komponent | Licens |
|---|---|
| [FastAPI](https://github.com/fastapi/fastapi), [Pydantic](https://github.com/pydantic/pydantic), [AnyIO](https://github.com/agronholm/anyio), [h11](https://github.com/python-hyper/h11), [PyJWT](https://github.com/jpadilla/pyjwt), [PyYAML](https://pyyaml.org/), annotated-types | MIT |
| [Starlette](https://github.com/Kludex/starlette), [Uvicorn](https://uvicorn.dev/), [HTTPX](https://github.com/encode/httpx), [HTTPCore](https://www.encode.io/httpcore/), [Click](https://github.com/pallets/click/), idna, python-dotenv, pycparser, httptools, websockets | BSD-3-Clause |
| [cryptography](https://github.com/pyca/cryptography) | Apache-2.0 eller BSD-3-Clause |
| [python-multipart](https://github.com/Kludex/python-multipart) | Apache-2.0 |
| sniffio, uvloop, watchfiles | MIT (sniffio og uvloop også Apache-2.0) |
| cffi | MIT-0 |
| [certifi](https://github.com/certifi/python-certifi) | MPL-2.0 |
| typing_extensions og Python 3.12 | PSF-2.0 |
| Grundimaget `python:3.12-slim` (Debian) | Debians pakker med deres egne licenser, se `/usr/share/doc/*/copyright` i imaget |

## Modeller og servere, som gatewayen kan pege på

De følger ikke med Talt. Organisationen henter dem selv og skal selv overholde deres vilkår.

| Komponent | Licens |
|---|---|
| [Speaches](https://github.com/speaches-ai/speaches) og faster-whisper | MIT |
| OpenAI Whisper-modellerne | MIT |
| [Ollama](https://github.com/ollama/ollama) | MIT |
| Gemma 4 | Apache-2.0 |
| Danske talemodeller som Røst og Hviske | Egne vilkår, se modellens side |

## MIT-licensen

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
