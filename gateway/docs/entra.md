# Opsætning i Microsoft Entra ID

Talt bruger én app-registrering med to app-roller: **Talt.User** (må diktere) og **Talt.Admin** (må også bruge styringsmodulet). Rollerne tildeles brugere eller grupper i Entra. Talt har ingen brugerstyring selv.

Kommandoerne bruger Azure CLI (`az login` med en konto, der må oprette app-registreringer). Erstat `talt.example.dk` med gatewayens adresse.

## 1. Opret app-registreringen med roller

```bash
cat > roles.json <<'EOF'
[
  {"allowedMemberTypes":["User"],"displayName":"Talt-bruger","description":"Må diktere med Talt","value":"Talt.User","isEnabled":true},
  {"allowedMemberTypes":["User"],"displayName":"Talt-administrator","description":"Må styre Talt Gateway","value":"Talt.Admin","isEnabled":true}
]
EOF
APP_ID=$(az ad app create --display-name "Talt" --sign-in-audience AzureADMyOrg --app-roles @roles.json --query appId -o tsv)
OBJ_ID=$(az ad app show --id $APP_ID --query id -o tsv)
TENANT=$(az account show --query tenantId -o tsv)
echo "Klient-id: $APP_ID  Tenant: $TENANT"
```

## 2. Udstil API'et og version 2-tokens

```bash
SCOPE_ID=$(uuidgen)
az ad app update --id $APP_ID --identifier-uris "api://$APP_ID"
az rest --method PATCH --uri "https://graph.microsoft.com/v1.0/applications/$OBJ_ID" --headers "Content-Type=application/json" --body "{
  \"api\": {\"requestedAccessTokenVersion\": 2, \"oauth2PermissionScopes\": [{
    \"id\": \"$SCOPE_ID\", \"value\": \"access_as_user\", \"type\": \"User\", \"isEnabled\": true,
    \"adminConsentDisplayName\": \"Brug Talt\", \"adminConsentDescription\": \"Lader appen bruge Talt Gateway som den indloggede bruger\",
    \"userConsentDisplayName\": \"Brug Talt\", \"userConsentDescription\": \"Lader appen bruge Talt Gateway på dine vegne\"}]},
  \"spa\": {\"redirectUris\": [\"https://talt.example.dk/admin\"]},
  \"publicClient\": {\"redirectUris\": [\"ms-appx-web://microsoft.aad.brokerplugin/$APP_ID\", \"http://localhost\"]}
}"
```

`spa` er styringsmodulets login i browseren. `publicClient` er Windows-appens login via Windows' egen kontohåndtering (WAM).

## 3. Kræv rolletildeling og giv samtykke for organisationen

```bash
az ad sp create --id $APP_ID
az ad sp update --id $APP_ID --set appRoleAssignmentRequired=true
az ad app permission grant --id $APP_ID --api $APP_ID --scope access_as_user
```

Tildel derefter rollerne til grupper under Enterprise applications › Talt › Users and groups. Med `appRoleAssignmentRequired=true` kan kun tildelte brugere logge ind.

## 4. Udfyld gatewayens .env

```
AUTH_MODE=oidc
OIDC_ISSUER=https://login.microsoftonline.com/<TENANT>/v2.0
OIDC_AUDIENCE=<APP_ID>,api://<APP_ID>
OIDC_CLIENT_ID=<APP_ID>
OIDC_SCOPE=api://<APP_ID>/access_as_user
```

Flere tenants (fx et IT-fællesskab for flere kommuner): opret app-registreringen med `--sign-in-audience AzureADMultipleOrgs`, skriv flere issuers adskilt med komma i `OIDC_ISSUER`, og sæt `OIDC_AUTHORITY` til den tenant, styringsmodulet logger ind via.
