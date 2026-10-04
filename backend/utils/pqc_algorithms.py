PQC_REPLACEMENT_MAP = {
    "RSA": {
        "key_exchange": {
            "replace_with": "ML-KEM-768",
            "standard": "FIPS 203",
            "reason": "Lattice-based KEM"
        },
        "signatures": {
            "replace_with": "ML-DSA-65",
            "standard": "FIPS 204",
            "reason": "Lattice-based signature"
        }
    },
    "ECDH": {
        "replace_with": "ML-KEM-768",
        "standard": "FIPS 203"
    },
    "ECDSA": {
        "replace_with": "ML-DSA-65",
        "standard": "FIPS 204"
    },
    "AES-128": {
        "replace_with": "AES-256",
        "standard": "NIST Recommendation"
    }
}

VULNERABLE_KEY_EXCHANGES = [
    "RSA", "DHE", "ECDHE-RSA", "RSA-2048", "RSA-4096"
]

VULNERABLE_SIGNATURE_ALGORITHMS = [
    "sha256WithRSAEncryption",
    "sha384WithRSAEncryption",
    "sha512WithRSAEncryption",
    "ecdsa-with-SHA256",
    "ecdsa-with-SHA384",
    "sha1WithRSAEncryption"
]

BREAK_YEAR_BY_KEY_SIZE = {
    "RSA-512": "2015",
    "RSA-1024": "2020",
    "RSA-2048": "2029",
    "RSA-4096": "2031",
    "ECDSA-256": "2029"
}

VULNERABLE_LIBRARIES = {
    "python": {
        "pycryptodome": {
            "all_versions": True,
            "fix": "Use liboqs-python"
        },
        "rsa": {
            "all_versions": True,
            "fix": "Use liboqs-python ML-DSA"
        },
        "cryptography": {
            "vulnerable_below": "41.0.0",
            "fix": "Upgrade to cryptography>=41.0.0"
        }
    },
    "javascript": {
        "node-forge": {
            "all_versions": True,
            "fix": "Use @noble/post-quantum"
        },
        "jsrsasign": {
            "all_versions": True,
            "fix": "Use liboqs-node"
        }
    }
}