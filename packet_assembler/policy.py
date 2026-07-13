"""Step 3 - the policy gate.

Each rule is an individually named function that inspects the assembled packet
and returns a :class:`PolicyResult` (pass/fail + human-readable reason). The
gate is *fail-closed*: :func:`evaluate` runs every rule and the packet is only
released if all of them pass. Rules are deliberately independent so one rule's
failure never short-circuits another's evaluation -- the caller gets the full
list of reasons in a single pass.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, NamedTuple

_COMPONENT_ID_RE = re.compile(r"^C-\d{3}$")
_FAIL_CLOSED_KEYWORDS = ("rejected", "blocked", "denied", "refused")
_EXPECTED_RELEASE = "Release1-MVP"


class PolicyResult(NamedTuple):
    rule: str
    passed: bool
    reason: str


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def rule_001_component_id_format(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("component_id")
    if not _is_nonempty_str(value):
        return PolicyResult("RULE-001", False, "component_id is missing or empty")
    if not _COMPONENT_ID_RE.match(value):
        return PolicyResult(
            "RULE-001", False, f"component_id '{value}' does not match format C-NNN"
        )
    return PolicyResult("RULE-001", True, "component_id present and well-formed")


def rule_002_release_exact(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("release")
    if value != _EXPECTED_RELEASE:
        return PolicyResult(
            "RULE-002",
            False,
            f"release must be exactly '{_EXPECTED_RELEASE}', got {value!r}",
        )
    return PolicyResult("RULE-002", True, f"release is '{_EXPECTED_RELEASE}'")


def rule_003_owns_non_empty(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("owns")
    if not _is_nonempty_str(value):
        return PolicyResult("RULE-003", False, "owns is missing or empty")
    lowered = value.lower()
    if "tbd" in lowered or "todo" in lowered:
        return PolicyResult(
            "RULE-003", False, "owns must not contain placeholder text (TBD/TODO)"
        )
    return PolicyResult("RULE-003", True, "owns is populated with no placeholders")


def rule_004_does_not_own_explicit(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("does_not_own")
    if not _is_nonempty_str(value):
        return PolicyResult("RULE-004", False, "does_not_own is missing or empty")
    if value.strip().lower() == "none":
        return PolicyResult(
            "RULE-004",
            False,
            "does_not_own must state explicit non-responsibilities; 'None' is not acceptable",
        )
    return PolicyResult("RULE-004", True, "does_not_own states explicit non-responsibilities")


def rule_005_fail_closed_behaviour(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("fail_closed_behaviour")
    if not _is_nonempty_str(value):
        return PolicyResult("RULE-005", False, "fail_closed_behaviour is missing or empty")
    lowered = value.lower()
    if not any(keyword in lowered for keyword in _FAIL_CLOSED_KEYWORDS):
        return PolicyResult(
            "RULE-005",
            False,
            "fail_closed_behaviour must describe requests being "
            + "/".join(_FAIL_CLOSED_KEYWORDS),
        )
    return PolicyResult("RULE-005", True, "fail_closed_behaviour describes a closed failure mode")


def rule_006_acceptance_tests_present(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("acceptance_tests")
    if not isinstance(value, list) or len(value) == 0:
        return PolicyResult(
            "RULE-006", False, "acceptance_tests must be a non-empty list"
        )
    return PolicyResult("RULE-006", True, f"acceptance_tests has {len(value)} entr(y/ies)")


def rule_007_assembled_at_iso_utc(packet: Dict[str, Any]) -> PolicyResult:
    value = packet.get("assembled_at")
    if not _is_nonempty_str(value) or not value.endswith("Z"):
        return PolicyResult(
            "RULE-007", False, "assembled_at must be an ISO 8601 UTC timestamp ending in 'Z'"
        )
    try:
        # Python's fromisoformat accepts 'Z' only from 3.11; normalise for safety.
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return PolicyResult("RULE-007", False, f"assembled_at '{value}' is not valid ISO 8601")
    if parsed.utcoffset() != timezone.utc.utcoffset(None):
        return PolicyResult("RULE-007", False, "assembled_at is not in UTC")
    return PolicyResult("RULE-007", True, "assembled_at is a valid ISO 8601 UTC timestamp")


# Ordered so failure output reads RULE-001..RULE-007.
POLICY_RULES: List[Callable[[Dict[str, Any]], PolicyResult]] = [
    rule_001_component_id_format,
    rule_002_release_exact,
    rule_003_owns_non_empty,
    rule_004_does_not_own_explicit,
    rule_005_fail_closed_behaviour,
    rule_006_acceptance_tests_present,
    rule_007_assembled_at_iso_utc,
]


def evaluate(packet: Dict[str, Any]) -> List[PolicyResult]:
    """Run every policy rule and return all results (fail-closed: caller must
    treat any non-passing result as a rejection)."""
    return [rule(packet) for rule in POLICY_RULES]


def failures(results: List[PolicyResult]) -> List[PolicyResult]:
    return [result for result in results if not result.passed]
