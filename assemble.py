#!/usr/bin/env python3
"""CLI entry point: assemble a policy-gated Build Authority Packet.

Usage:
    python assemble.py <component.yaml> [--db PATH]

Exit codes:
    0  packet assembled, passed the policy gate, hashed and printed to stdout
    1  packet rejected by the policy gate (structured JSON printed to stdout)
    2  input could not be read/parsed (structured JSON printed to stderr)
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from packet_assembler import parsing, pipeline
from packet_assembler.errors import InputError

DEFAULT_DB = "packet_counter.db"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Assemble a policy-gated Build Authority Packet from a YAML component."
    )
    parser.add_argument("input", help="Path to the YAML component definition")
    parser.add_argument(
        "--db",
        default=DEFAULT_DB,
        help=f"SQLite counter database path (default: {DEFAULT_DB})",
    )
    args = parser.parse_args(argv)

    try:
        component = parsing.load_component(args.input)
    except InputError as exc:
        json.dump(
            {"status": "error", "error": "invalid_input", "reason": str(exc)},
            sys.stderr,
            indent=2,
        )
        sys.stderr.write("\n")
        return 2

    now = datetime.now(timezone.utc)
    exit_code, output = pipeline.assemble_and_gate(component, db_path=args.db, now=now)

    json.dump(output, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
