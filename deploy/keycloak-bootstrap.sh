#!/bin/bash
set -euo pipefail
set -a
# shellcheck disable=SC1091
. /opt/keycloak/credentials.env
set +a

TOKEN=$(curl -sf -X POST "http://127.0.0.1:8080/auth/realms/master/protocol/openid-connect/token" \
  -d "client_id=admin-cli" \
  -d "username=${KEYCLOAK_ADMIN}" \
  -d "password=${KEYCLOAK_ADMIN_PASSWORD}" \
  -d "grant_type=password" | jq -r .access_token)
test -n "$TOKEN" && test "$TOKEN" != "null"
echo "got admin token"

AUTH="Authorization: Bearer ${TOKEN}"
CT="Content-Type: application/json"
BASE="http://127.0.0.1:8080/auth/admin/realms"

if ! curl -sf -H "$AUTH" "${BASE}/${KC_REALM}" >/dev/null; then
  curl -sf -X POST -H "$AUTH" -H "$CT" "http://127.0.0.1:8080/auth/admin/realms" \
    -d "{\"realm\":\"${KC_REALM}\",\"enabled\":true,\"displayName\":\"Italian B1 Trainer\",\"registrationAllowed\":false,\"loginWithEmailAllowed\":true,\"duplicateEmailsAllowed\":false,\"resetPasswordAllowed\":false,\"editUsernameAllowed\":false,\"bruteForceProtected\":true}"
  echo "realm created"
else
  echo "realm exists"
fi

CLIENT_PAYLOAD=$(jq -n \
  --arg cid "$ITALIANLEARNER_CLIENT_ID" \
  --arg secret "$ITALIANLEARNER_CLIENT_SECRET" \
  --arg base "$PUBLIC_BASE_URL" \
  '{
    clientId: $cid,
    name: "Italian B1 Trainer",
    enabled: true,
    publicClient: false,
    secret: $secret,
    protocol: "openid-connect",
    standardFlowEnabled: true,
    directAccessGrantsEnabled: true,
    serviceAccountsEnabled: false,
    redirectUris: [($base + "/oidc/callback/")],
    webOrigins: [$base],
    attributes: {
      "pkce.code.challenge.method": "S256",
      "post.logout.redirect.uris": ($base + "/*")
    }
  }')

EXISTING=$(curl -sf -H "$AUTH" "${BASE}/${KC_REALM}/clients?clientId=${ITALIANLEARNER_CLIENT_ID}" | jq -r '.[0].id // empty')
if [ -z "$EXISTING" ]; then
  curl -sf -X POST -H "$AUTH" -H "$CT" "${BASE}/${KC_REALM}/clients" -d "$CLIENT_PAYLOAD"
  echo "client created"
else
  curl -sf -X PUT -H "$AUTH" -H "$CT" "${BASE}/${KC_REALM}/clients/${EXISTING}" -d "$CLIENT_PAYLOAD"
  echo "client updated"
fi

USER_EXISTS=$(curl -sf -H "$AUTH" "${BASE}/${KC_REALM}/users?username=${ITALIANLEARNER_USER}" | jq -r '.[0].id // empty')
if [ -z "$USER_EXISTS" ]; then
  curl -sf -X POST -H "$AUTH" -H "$CT" "${BASE}/${KC_REALM}/users" \
    -d "{\"username\":\"${ITALIANLEARNER_USER}\",\"enabled\":true,\"email\":\"learner@leonardc.duckdns.org\",\"emailVerified\":true,\"firstName\":\"Italian\",\"lastName\":\"Learner\"}"
  USER_ID=$(curl -sf -H "$AUTH" "${BASE}/${KC_REALM}/users?username=${ITALIANLEARNER_USER}" | jq -r '.[0].id')
  curl -sf -X PUT -H "$AUTH" -H "$CT" "${BASE}/${KC_REALM}/users/${USER_ID}/reset-password" \
    -d "{\"type\":\"password\",\"value\":\"${ITALIANLEARNER_PASSWORD}\",\"temporary\":false}"
  echo "user created"
else
  curl -sf -X PUT -H "$AUTH" -H "$CT" "${BASE}/${KC_REALM}/users/${USER_EXISTS}/reset-password" \
    -d "{\"type\":\"password\",\"value\":\"${ITALIANLEARNER_PASSWORD}\",\"temporary\":false}"
  echo "user password reset"
fi

curl -sf "http://127.0.0.1:8080/auth/realms/${KC_REALM}/.well-known/openid-configuration" \
  | jq -r '.issuer, .authorization_endpoint, .token_endpoint'
echo "Keycloak realm bootstrap complete"
