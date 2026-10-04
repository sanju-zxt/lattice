#!/usr/bin/env bash
# Lattice Reverse Proxy — install the quantum-safe TLS terminator.
#
# Run on an Ubuntu/Debian host. This script REFUSES to report success unless the
# server can actually negotiate the hybrid group. An nginx built without ML-KEM
# silently falls back to a classical key exchange, and a fallback that still
# prints "quantum safe" is worse than no proxy at all.

set -euo pipefail

PQ_GROUP="X25519MLKEM768"

echo "Lattice Proxy Setup"
echo "===================="

if ! command -v nginx &> /dev/null; then
    echo "Installing nginx..."
    sudo apt-get update && sudo apt-get install -y nginx
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# ---------------------------------------------------------------- certificates
# Honest note on the certificate: this is ECDSA P-256, a classical algorithm.
# Post-quantum *key exchange* (forward secrecy) is what the hybrid group provides,
# and that is what defends traffic already recorded today. A classical
# certificate still authenticates the server, and replacing that requires ML-DSA
# certificates in the TLS stack, which no mainstream server supports yet.
# Lattice mints ML-DSA-65 attestations separately for that purpose -- see the CA
# layer. Do not describe this certificate as post-quantum.
mkdir -p /etc/nginx/ssl
if [ ! -f /etc/nginx/ssl/lattice.key ]; then
    echo "Generating self-signed ECDSA P-256 certificate (classical, see note above)..."
    sudo openssl ecparam -name prime256v1 -genkey -noout \
        -out /etc/nginx/ssl/lattice.key
    sudo openssl req -new -x509 -days 365 \
        -key /etc/nginx/ssl/lattice.key \
        -out /etc/nginx/ssl/lattice.crt \
        -subj "/CN=lattice.security/O=Lattice PQC/C=US"
    sudo chmod 600 /etc/nginx/ssl/lattice.key
fi

# ------------------------------------------------------- capability gate (key)
# Ask the installed OpenSSL whether it knows the group at all. Without this the
# only symptom of a classical-only build is a config that looks right.
if openssl list -kem-algorithms >/dev/null 2>&1 \
   || openssl list -public-key-algorithms 2>/dev/null | grep -qi mlkem; then
    echo "OpenSSL reports ML-KEM support."
else
    echo ""
    echo "ERROR: this host's OpenSSL has no ML-KEM support, so ${PQ_GROUP}"
    echo "       cannot be negotiated. nginx would silently fall back to a"
    echo "       classical group and the proxy would NOT be quantum safe."
    echo "       Install OpenSSL 3.5+ (or an OpenSSL build with ML-KEM) and rerun."
    echo "       Continuing anyway would make this product lie."
    exit 1
fi

# ----------------------------------------------------------------- install conf
# nginx.conf here is a COMPLETE configuration (it has its own events{} and
# http{} blocks), so it replaces the main file. Copying it into
# sites-enabled/ instead is rejected by nginx with "events directive is not
# allowed here".
echo "Installing nginx.conf..."
sudo cp "$SCRIPT_DIR/nginx.conf" /etc/nginx/nginx.conf

echo "Testing configuration..."
sudo nginx -t

sudo systemctl enable nginx
sudo systemctl reload nginx

# ------------------------------------------------- live handshake verification
echo ""
echo "Verifying the live handshake (this is the only proof)..."
# Wait briefly for the listener to come up.
for _ in $(seq 1 10); do
    if echo | openssl s_client -connect 127.0.0.1:443 \
        -groups "${PQ_GROUP}" -servername lattice.security >/dev/null 2>&1; then
        break
    fi
    sleep 1
done

NEGOTIATED="$(echo | openssl s_client -connect 127.0.0.1:443 \
    -groups "${PQ_GROUP}" -servername lattice.security 2>/dev/null \
    | grep -i "Negotiated TLS1.3 group" | head -1 || true)"

if echo "${NEGOTIATED}" | grep -qi "MLKEM"; then
    echo "VERIFIED: ${NEGOTIATED}"
    echo ""
    echo "Lattice Proxy installed and serving ${PQ_GROUP}."
else
    echo ""
    echo "WARNING: the handshake did not negotiate ${PQ_GROUP}."
    echo "         Observed: ${NEGOTIATED:-<none reported>}"
    echo "         The configuration requests the hybrid group, but this server"
    echo "         is not yet delivering it. Do not advertise this host as"
    echo "         quantum safe until this reads VERIFIED."
    exit 1
fi

echo ""
echo "Remaining manual steps:"
echo "  1. Replace the self-signed certificate with a real one (certbot)."
echo "  2. Point the upstream in nginx.conf at your backend."
echo "  3. Re-run the handshake check after any TLS change:"
echo "       openssl s_client -connect <domain> -groups ${PQ_GROUP} \\"
echo "         -servername <domain>"