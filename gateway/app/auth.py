"""Login via OIDC (fx Microsoft Entra ID). Talt har kun to roller, Bruger og Admin,
og de tildeles i identitetsløsningen, ikke i Talt."""
import hashlib
import os
from dataclasses import dataclass

import jwt
from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool


@dataclass
class User:
    owner: str          # hash af brugerens id, bruges kun til at holde bidder af samme diktering sammen
    is_admin: bool
    name: str = ""


def _env_list(name: str, default: str = "") -> list[str]:
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


class Auth:
    def __init__(self):
        self.mode = os.environ.get("AUTH_MODE", "oidc").lower()   # oidc | none (kun til test)
        self.issuers = _env_list("OIDC_ISSUER")
        self.audiences = _env_list("OIDC_AUDIENCE")
        self.authority = os.environ.get("OIDC_AUTHORITY", self.issuers[0] if self.issuers else "")
        self.client_id = os.environ.get("OIDC_CLIENT_ID", self.audiences[0] if self.audiences else "")
        self.scope = os.environ.get("OIDC_SCOPE", "")
        self.role_claim = os.environ.get("ROLE_CLAIM", "roles")
        self.role_user = os.environ.get("ROLE_USER", "Talt.User")
        self.role_admin = os.environ.get("ROLE_ADMIN", "Talt.Admin")
        self.allow_all = os.environ.get("ALLOW_ALL_USERS", "false").lower() == "true"
        jwks_url = os.environ.get("OIDC_JWKS_URL", "")
        if self.mode == "oidc":
            if not self.issuers or not self.audiences:
                raise RuntimeError("AUTH_MODE=oidc kræver OIDC_ISSUER og OIDC_AUDIENCE")
            if not jwks_url:
                import httpx
                conf = httpx.get(self.authority.rstrip("/") + "/.well-known/openid-configuration", timeout=15).json()
                jwks_url = conf["jwks_uri"]
            self.jwks = jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)

    def client_config(self) -> dict:
        return {"mode": self.mode, "authority": self.authority, "client_id": self.client_id, "scope": self.scope}

    def _decode(self, token: str) -> dict:
        key = self.jwks.get_signing_key_from_jwt(token).key
        return jwt.decode(token, key, algorithms=["RS256", "RS384", "RS512", "ES256", "ES384"],
                          audience=self.audiences, issuer=self.issuers, leeway=60,
                          options={"require": ["exp", "iss", "aud"]})

    async def user(self, req: Request, admin: bool = False) -> User:
        if self.mode == "none":
            return User(owner="dev", is_admin=True, name="test")
        h = req.headers.get("authorization", "")
        if not h.lower().startswith("bearer "):
            raise HTTPException(401, {"error": "Log ind for at bruge Talt", "code": "auth"})
        try:
            claims = await run_in_threadpool(self._decode, h[7:].strip())
        except Exception:  # noqa: BLE001
            raise HTTPException(401, {"error": "Login er udløbet eller ugyldigt", "code": "auth"})
        roles = claims.get(self.role_claim) or []
        if isinstance(roles, str):
            roles = roles.split()
        is_admin = self.role_admin in roles
        is_user = is_admin or self.role_user in roles or self.allow_all
        if not is_user or (admin and not is_admin):
            raise HTTPException(403, {"error": "Du har ikke adgang", "code": "role"})
        uid = str(claims.get("oid") or claims.get("sub") or "")
        owner = hashlib.sha256(uid.encode()).hexdigest()[:24]
        return User(owner=owner, is_admin=is_admin, name=str(claims.get("name") or ""))
