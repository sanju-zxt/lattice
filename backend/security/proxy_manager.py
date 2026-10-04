"""Lattice Proxy Manager — registry of domains configured for quantum-safe TLS.

What this is: a validated registry that records, per domain, the hybrid key
exchange that *should* be negotiated, and refuses configurations it cannot
honestly describe.

What this is not: a TLS terminator. Registering a domain here does not open a
socket, load a certificate, or negotiate anything. The actual termination is the
nginx configuration in ``proxy/nginx.conf``, which requests ``X25519MLKEM768``.
That is why every record carries ``tls_negotiated: None`` and a ``limitation``
string: this layer states what is *requested*, and the handshake is the only
thing that can report what was actually *agreed*.

Reporting a configured algorithm as though it were an observed one is the exact
overstatement this product exists to remove, so the distinction is carried in the
data rather than in a footnote.
"""
from __future__ import annotations

import re
from datetime import datetime

from engines import quantum_engine

# The hybrid group: classical X25519 for today's clients, ML-KEM-768 for the
# quantum adversary. Both halves are required, which is the point.
DEFAULT_KEX = "X25519MLKEM768"
TLS_V1_3_SUITES = ("TLS_AES_256_GCM_SHA384", "TLS_CHACHA20_POLY1305_SHA256")

_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))+$"
)


class LatticeProxyManager:
    def __init__(self) -> None:
        self._proxies: dict[str, dict] = {}

    # ------------------------------------------------------------------
    @staticmethod
    def _normalise(domain: str) -> str:
        """Strip a scheme and any path, then validate the hostname."""
        candidate = domain.strip().lower()
        for prefix in ("https://", "http://"):
            if candidate.startswith(prefix):
                candidate = candidate[len(prefix):]
        candidate = candidate.split("/")[0].split(":")[0]
        if not candidate:
            raise ValueError("domain is required")
        if not _DOMAIN_RE.match(candidate):
            raise ValueError(f"{domain!r} is not a valid fully-qualified domain name")
        return candidate

    @staticmethod
    def _validate_kex(kex: str) -> str:
        """Refuse a key exchange we cannot describe honestly.

        A hybrid group must actually contain ML-KEM. ``X25519`` on its own is
        classical, and registering it here as "quantum safe" would be false.
        """
        candidate = kex.strip()
        if not candidate:
            raise ValueError("key exchange is required")
        if "MLKEM" not in candidate.upper().replace("-", "").replace("_", ""):
            raise ValueError(
                f"{kex!r} contains no ML-KEM group, so it offers no post-quantum "
                f"protection. Use a hybrid group such as {DEFAULT_KEX}."
            )
        return candidate

    def _assessment(self, kex: str):
        """What the quantum engine says about the configured group."""
        return quantum_engine.assess(kex)

    # ------------------------------------------------------------------
    def add_domain(
        self,
        domain: str,
        origin_server: str,
        origin_port: str = "443",
        *,
        kex: str = DEFAULT_KEX,
        user_id: str | None = None,
    ) -> dict:
        name = self._normalise(domain)
        group = self._validate_kex(kex)
        if not origin_server or not origin_server.strip():
            raise ValueError("origin_server is required")

        pid = name
        if pid in self._proxies:
            return {**self._public(pid), "status": "already-registered"}

        assessment = self._assessment(group)
        self._proxies[pid] = {
            "proxy_id": pid,
            "domain": name,
            "origin_server": origin_server.strip(),
            "origin_port": str(origin_port),
            "requested_kex": group,
            "requested_ciphers": ":".join(TLS_V1_3_SUITES),
            "tls_version": "TLSv1.3",
            # Computed, not asserted: what this group is worth against a quantum
            # attacker, and which algorithm does the work.
            "post_quantum_effective_bits": assessment.post_quantum_effective_bits,
            "quantum_algorithm": assessment.quantum_algorithm,
            "quantum_rationale": assessment.rationale,
            "post_quantum_protection": "hybrid",
            # The honest part: nothing here has been negotiated yet.
            "tls_negotiated": None,
            "verified": False,
            "requests_proxied": 0,
            "status": "configured",
            "user_id": user_id,
            "created_at": datetime.utcnow().isoformat(),
            "verification_instructions": (
                "Confirm the live handshake, do not assume it: "
                "openssl s_client -connect <domain> -groups X25519MLKEM768 "
                "-servername <domain>"
            ),
            "limitation": (
                "This registry records the requested key exchange; it does not "
                "terminate TLS or open sockets. Termination is nginx in proxy/. "
                "Stock nginx:alpine has no ML-KEM support and will fall back to a "
                "classical group, so the handshake must be verified against a "
                "PQ-enabled build."
            ),
        }
        return self._public(pid)

    def _public(self, pid: str) -> dict:
        p = self._proxies[pid]
        return {k: v for k, v in p.items() if k != "user_id"}

    def get_proxy_status(self, domain: str, *, user_id: str | None = None) -> dict:
        try:
            pid = self._normalise(domain)
        except ValueError:
            return {"proxy_id": domain, "status": "invalid-domain", "domain": domain}
        if pid not in self._proxies or not self._visible(pid, user_id):
            # Same answer as "absent" so a caller cannot probe for another
            # tenant's domain.
            return {"proxy_id": pid, "status": "not-configured", "domain": pid}
        return self._public(pid)

    def _visible(self, pid: str, user_id: str | None) -> bool:
        owner = self._proxies[pid].get("user_id")
        if user_id is None or owner is None:
            return True
        return str(owner) == str(user_id)

    def list_proxies(self, *, user_id: str | None = None) -> list[dict]:
        return [self._public(pid) for pid in sorted(self._proxies)
                if self._visible(pid, user_id)]

    def remove_domain(self, domain: str, *, user_id: str | None = None) -> dict:
        try:
            pid = self._normalise(domain)
        except ValueError:
            return {"domain": domain, "status": "invalid-domain"}
        if pid not in self._proxies or not self._visible(pid, user_id):
            return {"domain": domain, "status": "not-found"}
        del self._proxies[pid]
        return {"domain": pid, "status": "removed"}

    def set_algorithm(self, domain: str, algorithm: str) -> dict:
        pid = self._normalise(domain)
        if pid not in self._proxies:
            raise ValueError("Proxy not configured for this domain")
        group = self._validate_kex(algorithm)
        assessment = self._assessment(group)
        record = self._proxies[pid]
        record["requested_kex"] = group
        record["post_quantum_effective_bits"] = assessment.post_quantum_effective_bits
        record["quantum_algorithm"] = assessment.quantum_algorithm
        # Changing the request invalidates whatever was observed before.
        record["tls_negotiated"] = None
        record["verified"] = False
        return self._public(pid)


# module-level singleton
proxy_manager = LatticeProxyManager()