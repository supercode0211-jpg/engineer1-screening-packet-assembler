"""Step 4 - deterministic packet hash (the signing stand-in).

The real Build Machine signs with Cosign and logs to Rekor. What makes signing
meaningful is a reproducible content hash, which is what we do here: sha256 over
json.dumps(..., sort_keys=True) with a fixed separator, so key order and stray
whitespace can't change the digest. Hashed over the packet minus packet_hash
itself, so a released packet stays verifiable.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict

HASH_FIELD = "packet_hash"


def canonical_json(packet: Dict[str, Any]) -> str:
    """Serialise the packet body deterministically, ignoring ``packet_hash``."""
    body = {key: value for key, value in packet.items() if key != HASH_FIELD}
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_hash(packet: Dict[str, Any]) -> str:
    """Return ``sha256:<hex>`` for the packet body."""
    digest = hashlib.sha256(canonical_json(packet).encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def verify_hash(packet: Dict[str, Any]) -> bool:
    """Return True if the packet's ``packet_hash`` matches its recomputed hash."""
    claimed = packet.get(HASH_FIELD)
    return isinstance(claimed, str) and claimed == compute_hash(packet)
