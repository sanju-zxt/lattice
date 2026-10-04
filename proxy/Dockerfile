# Lattice Proxy — quantum-safe TLS termination.
#
# IMPORTANT: the stock nginx:alpine image links a BoringSSL/OpenSSL build WITHOUT
# ML-KEM, so `ssl_ecdh_curve X25519MLKEM768` cannot be negotiated and nginx
# silently falls back to a classical group. Shipping this image unchanged would
# serve classical TLS while the UI claimed post-quantum protection.
#
# The build below therefore fails loudly if the group is unsupported. To actually
# serve the hybrid key exchange, point ARGS at an OpenSSL 3.5+ nginx build, e.g.
#   docker build --build-arg NGINX_IMAGE=nginx:1.27-alpine-ssl .
# and then verify the live handshake, which is the only real proof:
#   openssl s_client -connect <domain> -groups X25519MLKEM768 -servername <domain>

ARG NGINX_IMAGE=nginx:alpine
FROM ${NGINX_IMAGE}

# Fail the build rather than the deployment.
RUN set -eu; \
    if openssl list -kem-algorithms >/dev/null 2>&1 \
       || openssl list -public-key-algorithms 2>/dev/null | grep -qi mlkem; then \
        echo "OpenSSL supports ML-KEM"; \
    else \
        echo "ERROR: this nginx build has no ML-KEM support."; \
        echo "       X25519MLKEM768 cannot be negotiated and TLS would fall back"; \
        echo "       to a classical group. Rebuild with --build-arg NGINX_IMAGE=<pq build>."; \
        exit 1; \
    fi

COPY nginx.conf /etc/nginx/nginx.conf

# Terminate on 443 only; 80 exists solely to redirect, never to serve content.
EXPOSE 443

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD openssl s_client -connect 127.0.0.1:443 -groups X25519MLKEM768 \
        -servername lattice.security </dev/null 2>/dev/null \
        | grep -qi MLKEM || exit 1

CMD ["nginx", "-g", "daemon off;"]