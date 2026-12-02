# Talt til Windows

Hold en tast nede, tal, og slip. Den rensede tekst står der, hvor markøren er, i alle programmer. Appen taler med organisationens egen [Talt Gateway](../gateway) og logger ind med Windows-kontoen (Entra ID), så brugeren ikke ser et login.

Bygget på Talt fra DigitalViden ApS. Talt Offentlig Licens 1.0.

## Sådan bruges den

| | |
|---|---|
| **Hold højre Ctrl** og tal | Slip for at indsætte teksten |
| **Tryk to gange** på højre Ctrl | Håndfri diktering. Tryk én gang for at stoppe |
| **Esc** mens den lytter | Fortryd |
| Ikonet i proceslinjen | Stil, sprog, "Indsæt seneste tekst igen", indstillinger |

Genvejen kan skiftes til Ctrl + Windows eller højre Alt. En lille kapsel nederst på skærmen viser, at Talt lytter. Den tager aldrig fokus fra det program, man skriver i.

Lange dikteringer sendes i bidder, mens man taler, og renses samlet, når man slipper. Fejler en bid, sendes hele optagelsen, så teksten ikke går tabt.

**Omskriv markeret tekst** (slås til i indstillinger): er der markeret tekst, når man begynder at tale, bliver det sagte brugt som instruktion, fx "gør det mere formelt". Funktionen bruger Ctrl+C og er derfor slået fra som standard, fordi Ctrl+C afbryder kørende kommandoer i terminaler.

## Udrulning (IT)

1. **Gateway:** sæt Talt Gateway op (se `gateway/README.md`) og registrér appen i Entra (`gateway/docs/entra.md`).
2. **Pakke:** kør GitHub-workflowet *Talt til Windows* med organisationens navn og udgiver. Det giver:
   - `Talt.msix`, signeret med jeres certifikat (secrets `SIGN_PFX` og `SIGN_PFX_PASSWORD`) eller et testcertifikat;
   - `Talt-Windows-exe.zip`, en enkelt exe-fil uden installation, til test.
3. **Intune:** læg `Talt.msix` op som *Line-of-business app*, og tildel den til de grupper, der har rollen Talt.User.
4. **Politikker:** importér `admx/Talt.admx` (med `da-DK` og `en-US`) i Intune under *Import ADMX* eller i gruppepolitik, og sæt mindst **Serverens adresse**. Resten (klient-id, scope og udseende) henter appen fra gatewayen.

| Politik (`HKLM\SOFTWARE\Policies\DigitalViden\Talt`) | Type | Virkning |
|---|---|---|
| `GatewayUrl` | tekst | Gatewayens adresse |
| `LockGateway` | 1/0 | Brugeren kan ikke ændre adressen |
| `Hotkey` | `RightCtrl`, `CtrlWin`, `RightAlt` | Fast genvej |
| `DisableRewrite` | 1/0 | Slår omskrivning af markeret tekst fra |
| `StartWithWindows` | 1/0 | Tvinger start med Windows til eller fra |

**Mikrofon:** Windows skal tillade, at skrivebordsapps bruger mikrofonen (Indstillinger › Beskyttelse af personlige oplysninger › Mikrofon). Kan sættes centralt med Intune.

**Testcertifikat:** bruges testcertifikatet, skal `Talt-testcertifikat.cer` installeres under *Lokal computer › Betroede personer*, før MSIX-pakken kan installeres.

## Data

- Lyd sendes kun til organisationens egen gateway og gemmes ikke på pc'en.
- Udklipsholderen bruges et øjeblik til at indsætte teksten. Det gamle indhold lægges tilbage, og teksten markeres, så den ikke havner i Windows' udklipshistorik eller sky.
- Logbogen i `%LOCALAPPDATA%\Talt\talt.log` indeholder kun hændelser og fejl, aldrig tekst.
- Indstillinger ligger i `%APPDATA%\Talt\settings.json`.

## Udvikling

```bash
dotnet test Talt.Core.Tests                         # opdeling, WAV og (med TALT_TEST_GATEWAY) hele flowet mod en gateway
dotnet build Talt.Windows -c Release                # kan også bygges på Mac og Linux (EnableWindowsTargeting)
dotnet publish Talt.Windows -c Release -r win-x64 --self-contained -p:PublishSingleFile=true -o out
```

| Mappe og fil | Indhold |
|---|---|
| `Talt.Core/` | platformsuafhængigt: gateway-klient, opdeling i bidder, WAV, indstillinger. Testes på alle platforme |
| `Talt.Windows/TaltApp.cs` | ikonet i proceslinjen, start og stop af diktering |
| `Talt.Windows/Hotkey.cs` | systemdækkende genvej (lavniveau-tastaturkrog) |
| `Talt.Windows/Recorder.cs` | optagelse i 16 kHz mono (NAudio) |
| `Talt.Windows/Paster.cs` | indsættelse via udklipsholderen og Ctrl+V |
| `Talt.Windows/AuthService.cs` | login med Entra via WAM (MSAL) |
| `Talt.Windows/Overlay.cs`, `SettingsWindow.cs` | kapslen og indstillingerne |
| `Talt.Windows/Policy.cs` | politikker fra Intune og gruppepolitik |
| `packaging/` | MSIX-manifest og ikoner |
| `admx/` | politikskabeloner |
