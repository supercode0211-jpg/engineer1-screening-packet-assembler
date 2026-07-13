#!/usr/bin/env python3
"""Reproduce the five screening test cases, plus a concurrency stress check.

Each functional case runs against its own throwaway database so its packet_id
sequence starts at 001 and the printed output is self-contained. Test 5 shares
one fresh database across two runs to show the atomic counter incrementing.

Run from the repo root:  python tests/run_tests.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUTS = ROOT / "tests" / "inputs"
ASSEMBLE = ROOT / "assemble.py"


def run(input_name: str, db: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(ASSEMBLE), str(INPUTS / input_name), "--db", str(db)],
        capture_output=True,
        text=True,
    )


def banner(title: str) -> None:
    print("=" * 72)
    print(title)
    print("=" * 72)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        cases = [
            ("TEST 1 - valid C-007 (expect: pass, packet + hash, exit 0)",
             "test1_valid.yaml", "t1.db"),
            ("TEST 2 - does_not_own='None' (expect: RULE-004 fails, exit 1)",
             "test2_does_not_own_none.yaml", "t2.db"),
            ("TEST 3 - acceptance_tests=[] (expect: RULE-006 fails, exit 1)",
             "test3_empty_acceptance_tests.yaml", "t3.db"),
            ("TEST 4 - release='Release2' (expect: RULE-002 fails, exit 1)",
             "test4_wrong_release.yaml", "t4.db"),
        ]
        for title, input_name, db_name in cases:
            banner(title)
            proc = run(input_name, tmp_path / db_name)
            sys.stdout.write(proc.stdout)
            sys.stdout.write(proc.stderr)
            print(f"[exit code: {proc.returncode}]\n")

        banner("TEST 5 - run Test 1 twice on one fresh DB (expect: NNN 001 then 002)")
        db5 = tmp_path / "t5.db"
        for attempt in (1, 2):
            proc = run("test1_valid.yaml", db5)
            packet = json.loads(proc.stdout)
            print(f"run {attempt}: packet_id = {packet['packet_id']}  [exit {proc.returncode}]")
        print()

        banner("CONCURRENCY CHECK - 20 overlapping processes, one fresh DB")
        dbc = tmp_path / "conc.db"
        procs = [
            subprocess.Popen(
                [sys.executable, str(ASSEMBLE), str(INPUTS / "test1_valid.yaml"),
                 "--db", str(dbc)],
                stdout=subprocess.PIPE,
                text=True,
            )
            for _ in range(20)
        ]
        ids = [json.loads(p.communicate()[0])["packet_id"] for p in procs]
        unique = sorted(set(ids))
        duplicates = sorted({pid for pid in ids if ids.count(pid) > 1})
        print(f"launched            : {len(ids)} concurrent assemblies")
        print(f"distinct packet_ids : {len(unique)} (expected {len(ids)})")
        print(f"duplicates          : {'NONE' if not duplicates else duplicates}")
        print(f"sequence range      : {unique[0]} -> {unique[-1]}")


if __name__ == "__main__":
    main()
