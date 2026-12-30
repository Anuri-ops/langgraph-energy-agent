# OAuth 2.0, OIDC and SSO identity lab

The optional resource server adds a standards-based OAuth 2.0 Authorization Code flow with S256 PKCE, OpenID Connect identity verification, and role-based API access using a disposable Keycloak realm. The same IdP session enables a second independent public client to obtain an authorization code with prompt=none, without repeating credentials. The separate API adapter checks issuer, audience, signature, expiry, token type, authorized client and required realm role. Existing API-key mode is untouched.

This is a local enterprise-style lab, not a production identity deployment. It uses a pinned Keycloak container in development mode bound to loopback, synthetic users, a temporary realm file and no real credentials. Do not expose it, reuse the test credentials, use HTTP outside loopback, or treat a locally issued JWT as company SSO. Production needs HTTPS, trusted real IdP configuration, key rotation policies, session/logout, MFA, audit/rate limiting and operational monitoring.

## Automated validation

The workflow creates a fresh realm and randomly generated credential, starts Keycloak, checks JWT unit tests, tests genuine authorization-code+PKCE exchanges, nonce verification, SSO across two clients in a real headless browser, invalid tokens, role rejection and an authorized request with the underlying paid LLM mocked. It deletes the temporary container and realm file at completion.

## Local reproduction (Linux/bash with Docker; PowerShell users can use WSL)

```bash
python -m pip install -r requirements-dev.txt 'playwright>=1.50,<2'
python -m playwright install chromium
export OIDC_LAB_PASSWORD="$(openssl rand -hex 32)"
realm_dir="$(mktemp -d)"
python -m enterprise_auth.realm "$realm_dir/energy-lab-realm.json"
chmod 755 "$realm_dir"
chmod 644 "$realm_dir/energy-lab-realm.json"
docker run -d --name energy-idp -p 127.0.0.1:8080:8080 -v "$realm_dir:/opt/keycloak/data/import:ro" quay.io/keycloak/keycloak:26.8.4 start-dev --import-realm --hostname=http://127.0.0.1:8080
# Wait for the realm OIDC discovery endpoint to be ready.
python -m enterprise_auth.smoke
docker rm -f energy-idp
rm -rf "$realm_dir"
unset OIDC_LAB_PASSWORD
```

The optional API can also be started locally via ENERGY_OIDC_LAB=1 and uvicorn enterprise_auth.api:app --host 127.0.0.1 --port 8000. Valid real /ask requests to the existing agent may incur model charges; use the smoke test for cost-free verification. The local lab does not provision Microsoft Entra ID or Azure services.

Reference: https://www.keycloak.org/getting-started/getting-started-docker
