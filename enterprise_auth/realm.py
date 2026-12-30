"""Generate a disposable Keycloak realm; no credentials committed to Git."""
import argparse
import json
import os
from pathlib import Path


def client(client_id, audience=True):
    return {
        "clientId": client_id, "enabled": True, "protocol": "openid-connect",
        "publicClient": True, "fullScopeAllowed": True, "standardFlowEnabled": True, "directAccessGrantsEnabled": False,
        "implicitFlowEnabled": False, "serviceAccountsEnabled": False,
        "redirectUris": [f"http://127.0.0.1:8766/callback/{client_id}"],
        "attributes": {"pkce.code.challenge.method": "S256"},
        "defaultClientScopes": ["basic", "profile", "email"],
        "protocolMappers": [{
            "name": "energy realm roles", "protocol": "openid-connect",
            "protocolMapper": "oidc-usermodel-realm-role-mapper",
            "config": {"multivalued": "true", "claim.name": "realm_access.roles",
                       "jsonType.label": "String", "access.token.claim": "true",
                       "id.token.claim": "false", "userinfo.token.claim": "false"},
        }] + ([{
            "name": "energy-api audience", "protocol": "openid-connect",
            "protocolMapper": "oidc-audience-mapper",
            "config": {"included.custom.audience": "energy-api", "access.token.claim": "true",
                       "id.token.claim": "false"},
        }] if audience else []),
    }


def build_realm(secret):
    if not secret or len(secret) < 16:
        raise ValueError("Use a randomly generated lab credential of at least 16 characters")
    users = []
    for name, roles in [("reader", ["energy-reader"]), ("viewer", [])]:
        users.append({"username": name, "enabled": True, "emailVerified": True,
            "firstName": "Lab", "lastName": name, "email": f"{name}@example.invalid",
            "credentials": [{"type": "password", "value": secret, "temporary": False}],
            "realmRoles": roles})
    return {"realm": "energy-lab", "enabled": True, "sslRequired": "none",
        "registrationAllowed": False, "resetPasswordAllowed": False,
        "accessTokenLifespan": 300, "roles": {"realm": [{"name": "energy-reader"}]},
        "clients": [client("energy-app-a"), client("energy-app-b"), client("energy-wrong-audience", False)],
        "users": users}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    secret = os.environ.get("OIDC_LAB_PASSWORD", "")
    # Exclusively create a file; never overwrite another realm and never print secrets.
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(build_realm(secret), file, indent=2)


if __name__ == "__main__":
    main()
