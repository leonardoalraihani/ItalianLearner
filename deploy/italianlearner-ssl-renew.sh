#!/bin/bash
set -euo pipefail

CERT_DIR=/etc/ssl/italianlearner
DOMAIN=leonardc.duckdns.org
IP=84.234.99.120
DAYS=90
RENEW_IF_DAYS_LEFT=30
KEY="$CERT_DIR/privkey.pem"
CERT="$CERT_DIR/fullchain.pem"
CONF="$CERT_DIR/openssl.cnf"
FORCE="${1:-}"

mkdir -p "$CERT_DIR"
umask 077

needs_renew=1
if [[ "$FORCE" != "--force" && -f "$CERT" ]]; then
  if openssl x509 -checkend $((RENEW_IF_DAYS_LEFT * 86400)) -noout -in "$CERT" >/dev/null 2>&1; then
    needs_renew=0
    echo "Certificate still valid for more than ${RENEW_IF_DAYS_LEFT} days; skipping"
    openssl x509 -in "$CERT" -noout -dates
  fi
fi

if [[ "$needs_renew" -eq 0 ]]; then
  exit 0
fi

cat > "$CONF" <<CNFEOF
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
x509_extensions = v3_req

[dn]
C = NL
O = Italian B1 Trainer
CN = $DOMAIN

[v3_req]
basicConstraints = CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @alt_names

[alt_names]
DNS.1 = $DOMAIN
DNS.2 = localhost
IP.1 = $IP
IP.2 = 127.0.0.1
CNFEOF

TMP_KEY="$(mktemp)"
TMP_CERT="$(mktemp)"
cleanup() { rm -f "$TMP_KEY" "$TMP_CERT"; }
trap cleanup EXIT

openssl req -x509 -nodes -newkey rsa:2048 \
  -keyout "$TMP_KEY" \
  -out "$TMP_CERT" \
  -days "$DAYS" \
  -config "$CONF"

install -m 600 "$TMP_KEY" "$KEY"
install -m 644 "$TMP_CERT" "$CERT"

if command -v nginx >/dev/null && systemctl is-active --quiet nginx; then
  if nginx -t >/dev/null 2>&1; then
    systemctl reload nginx
  fi
fi

echo "Renewed self-signed cert for $DOMAIN (valid ${DAYS}d) at $(date -Is)"
openssl x509 -in "$CERT" -noout -subject -dates -ext subjectAltName 2>/dev/null || true
