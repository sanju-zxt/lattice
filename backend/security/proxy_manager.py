"""Lattice Proxy Manager — virtual PQC TLS proxy registry.

Configures the Deploy dimension (Nginx + X25519MLKEM768 / ChaCha20-Poly1305).
The manager tracks registered domains; the actual proxy runs from the
`proxy/` directory (nginx.conf + Dockerfile). In-memory per CLI exercise,
pluggable to Redis/Postgres in production.
"""
from datetime import datetime


class LatticeProxyManager:
    def __init__(self):
        self._proxies: dict[str, dict] = {}

    def add_domain(self, domain: str, origin_server: str, origin_port: str = "443") -> dict:
        if "/" in domain:
            domain = domain.replace("https://", "").replace("http://", "").split("/")[0]
        pid = domain.replace(".", "-")
        if pid in self._proxies:
            return {"proxy_id": pid, "status": "already-registered", "domain": domain}
        self._proxies[pid] = {
            "proxy_id": pid,
            "domain": domain,
            "origin_server": origin_server,
            "origin_port": origin_port,
            "algorithm": "X25519MLKEM768",
            "kex": "X25519MLKEM768",
            "ciphers": "TLS_AES_256_GCM_SHA384:TLS_CHACHA20_POLY1305_SHA256",
            "tls_version": "TLSv1.3",
            "requests_proxied": 0,
            "status": "active",
            "dns_instructions": {
                "type": "A",
                "target": "127.0.0.1",
                "note": "Point your site's DNS here (or to this server's IP) to route traffic through the Lattice proxy.",
            },
            "created_at": datetime.utcnow().isoformat(),
        }
        return self._public(pid)

    def _public(self, pid: str) -> dict:
        p = self._proxies[pid]
        return {k: v for k, v in p.items() if k != "secret"}

    def get_proxy_status(self, domain: str) -> dict:
        pid = domain.replace(".", "-")
        if pid not in self._proxies:
            return {"proxy_id": pid, "status": "not-configured", "domain": domain}
        return self._public(pid)

    def list_proxies(self) -> list[dict]:
        return [self._public(pid) for pid in self._proxies]

    def remove_domain(self, domain: str) -> dict:
        pid = domain.replace(".", "-")
        if pid not in self._proxies:
            return {"domain": domain, "status": "not-found"}
        self._proxies.pop(pid, None)
        return {"domain": domain, "status": "removed"}

    def set_algorithm(self, domain: str, algorithm: str) -> dict:
        pid = domain.replace(".", "-")
        if pid not in self._proxies:
            raise ValueError("Proxy not configured for this domain")
        self._proxies[pid]["algorithm"] = algorithm
        self._proxies[pid]["kex"] = algorithm if "MLKEM" in algorithm else "X25519"
        return self._public(pid)


# module-level singleton
proxy_manager = LatticeProxyManager()