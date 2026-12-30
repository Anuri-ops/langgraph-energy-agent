"""Opt-in OIDC resource server; the existing API-key application is unchanged."""
import os
from functools import lru_cache
from typing import Annotated, Callable

import jwt
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api import AskRequest, AskResponse, get_agent_runner, ask

ISSUER = "http://127.0.0.1:8080/realms/energy-lab"
AUDIENCE = "energy-api"
ALLOWED_CLIENTS = {"energy-app-a", "energy-app-b"}
ROLE = "energy-reader"

bearer = HTTPBearer(auto_error=False)
app = FastAPI(title="Energy Agent OIDC lab", version="0.1.0")


def unauthorized():
    return HTTPException(401, "Invalid or missing access token",
                         headers={"WWW-Authenticate": "Bearer"})


class TokenVerifier:
    def __init__(self, jwks):
        self.jwks = jwks

    def verify(self, token: str) -> dict:
        if not token or len(token) > 16000:
            raise unauthorized()
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
                raise unauthorized()
            key = self.jwks.get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["RS256"], issuer=ISSUER,
                audience=AUDIENCE, options={"require": ["exp", "iat", "iss", "aud", "sub"]})
        except PyJWKClientConnectionError:
            raise HTTPException(503, "Identity provider unavailable") from None
        except PyJWTError:
            raise unauthorized() from None
        # Reject ID tokens and third-party clients, even if signed by this issuer.
        if (claims.get("typ") != "Bearer" or not isinstance(claims.get("azp"), str)
                or claims["azp"] not in ALLOWED_CLIENTS):
            raise unauthorized()
        roles = claims.get("realm_access", {})
        if not isinstance(roles, dict):
            raise unauthorized()
        role_list = roles.get("roles", [])
        if not isinstance(role_list, list) or ROLE not in role_list:
            raise HTTPException(403, "Required role missing")
        return claims


@lru_cache(maxsize=1)
def _configured_verifier():
    # Deliberately fixed loopback issuer; no user-supplied discovery/JWKS URLs.
    return TokenVerifier(jwt.PyJWKClient(
        ISSUER + "/protocol/openid-connect/certs", timeout=5, cache_jwk_set=True, lifespan=60))


def get_verifier():
    if os.getenv("ENERGY_OIDC_LAB") != "1":
        raise HTTPException(503, "OIDC lab is not enabled")
    return _configured_verifier()


def identity(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    verifier: Annotated[TokenVerifier, Depends(get_verifier)],
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()
    return verifier.verify(credentials.credentials)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/identity")
def whoami(claims: Annotated[dict, Depends(identity)]):
    return {"sub": claims["sub"], "client": claims["azp"], "role": ROLE}


@app.post("/ask", response_model=AskResponse)
def ask_oidc(payload: AskRequest, _claims: Annotated[dict, Depends(identity)],
             runner: Annotated[Callable[[str], dict], Depends(get_agent_runner)]):
    return ask(payload, None, runner)
