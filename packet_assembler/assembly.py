"""Step 2 - packet assembly.

Builds the packet from the component plus runtime metadata (sequence, UTC date,
timestamp). Values are copied straight across; validation belongs to the policy
gate, not here, so a missing field just becomes None and gets rejected downstream.
"""

from __future__ import annotations

from typing import Any, Dict

from . import __version__

# Single source of truth: the assembler version lives in the package __init__.
ASSEMBLER_VERSION = __version__


def assemble_packet(
    component: Dict[str, Any],
    *,
    seq: int,
    date_key: str,
    assembled_at: str,
) -> Dict[str, Any]:
    """Return the assembled packet dict (without the packet_hash field)."""
    packet_id = f"BAP-{date_key}-{seq:03d}"
    return {
        "packet_id": packet_id,
        "component_id": component.get("id"),
        "component_name": component.get("name"),
        "release": component.get("release"),
        "owns": component.get("owns"),
        "does_not_own": component.get("does_not_own"),
        "fail_closed_behaviour": component.get("fail_closed_behaviour"),
        "cr_authority": component.get("cr_authority"),
        "zones": component.get("zones"),
        "acceptance_tests": component.get("acceptance_tests"),
        "assembled_at": assembled_at,
        "assembler_version": ASSEMBLER_VERSION,
    }
