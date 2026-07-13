#!/usr/bin/env python3
"""Independently verify a produced packet's integrity hash.

Usage:
    python verify_packet.py <packet.json>

Recomputes the deterministic SHA-256 over the packet body and compares it to
the stored ``packet_hash``. This demonstrates the point of the signing step:
any party can confirm a packet has not been altered since assembly.

Exit codes: 0 = hash matches, 1 = mismatch/tampered, 2 = unreadable input.
"""

from __future__ import annotations

import argparse
import json
import sys

from packet_assembler import hashing


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Verify a packet's integrity hash.")
    parser.add_argument("packet", help="Path to a packet JSON file from assemble.py")
    args = parser.parse_args(argv)

    try:
        with open(args.packet, "r", encoding="utf-8") as handle:
            packet = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        json.dump({"error": "could not read packet", "reason": str(exc)}, sys.stderr, indent=2)
        sys.stderr.write("\n")
        return 2

    verified = hashing.verify_hash(packet)
    json.dump(
        {
            "packet_id": packet.get("packet_id"),
            "stored_hash": packet.get(hashing.HASH_FIELD),
            "recomputed_hash": hashing.compute_hash(packet),
            "verified": verified,
        },
        sys.stdout,
        indent=2,
    )
    sys.stdout.write("\n")
    return 0 if verified else 1


if __name__ == "__main__":
    raise SystemExit(main())
