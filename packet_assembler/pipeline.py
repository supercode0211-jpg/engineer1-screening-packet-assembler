"""Orchestration: assemble -> gate -> (hash | reject).

Kept separate from the CLI so the end-to-end flow can be driven directly from
tests with an injected clock and database path.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Tuple

from . import assembly, counter, hashing, policy


def assemble_and_gate(
    component: Dict[str, Any],
    *,
    db_path: str,
    now: datetime,
) -> Tuple[int, Dict[str, Any]]:
    """Run one packet through the pipeline.

    Returns ``(exit_code, output)`` where ``exit_code`` is 0 for a released,
    hashed packet and 1 for a policy rejection. ``now`` must be timezone-aware
    UTC; the same instant drives the packet id date, the counter day-key and
    the ``assembled_at`` timestamp so they can never disagree.
    """
    date_key = now.strftime("%Y%m%d")
    assembled_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Sequence is allocated at assembly time (Step 2 precedes the Step 3 gate),
    # so a rejected packet still consumes a number -- see README assumptions.
    seq = counter.next_sequence(db_path, date_key)
    packet = assembly.assemble_packet(
        component, seq=seq, date_key=date_key, assembled_at=assembled_at
    )

    failed = policy.failures(policy.evaluate(packet))
    if failed:
        return 1, {
            "status": "rejected",
            "error": "policy_gate_failed",
            "packet_id": packet["packet_id"],
            "failed_rules": [
                {"rule": result.rule, "reason": result.reason} for result in failed
            ],
        }

    packet[hashing.HASH_FIELD] = hashing.compute_hash(packet)
    return 0, packet
