# Minimal Policy-Gated Packet Assembler

Engineer #1 Screening Task — a small command-line tool that ingests a YAML
component definition, assembles a "micro-packet", runs it through a fail-closed
policy gate, and either emits a hashed (signed) packet or a structured rejection.

It is a deliberately simplified stand-in for the real Build Machine flow:
**ingest → assemble → policy gate → sign → release**.

---

## Requirements

- Python 3.10 or later (developed and tested on 3.12)
- [`PyYAML`](https://pypi.org/project/PyYAML/) — the only third-party dependency
- `sqlite3` — part of the Python standard library, nothing to install

## Setup

```bash
# optional but recommended
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt  # i.e. pip install pyyaml
```

## Usage

```bash
# Assemble a packet from a YAML component
python assemble.py <component.yaml> [--db PATH]

# Independently verify a produced packet's integrity hash
python verify_packet.py <packet.json>
```

- `--db` selects the SQLite file that stores the atomic packet counter.
  It defaults to `packet_counter.db` in the working directory and is created
  on first use. Delete it to reset sequence numbering.

### Exit codes

| Code | Meaning                                              | Output stream |
|------|------------------------------------------------------|---------------|
| `0`  | Packet passed the gate; hashed packet printed        | stdout        |
| `1`  | Packet rejected by the policy gate; structured error | stdout        |
| `2`  | Input could not be read/parsed (bad path/YAML)       | stderr        |

## Reproduce every test case

```bash
python tests/run_tests.py
```

This runs Tests 1–5 and an extra concurrency stress check. Each functional case
uses its own throwaway database so its sequence starts at `001`.

---

## Repository layout

```
assemble.py                 CLI entry point (ingest → assemble → gate → hash)
verify_packet.py            Independent hash verification / tamper detection
requirements.txt            PyYAML
packet_assembler/
  parsing.py                Step 1 — YAML ingestion + input validation
  counter.py                Atomic, concurrency-safe SQLite sequence counter
  assembly.py               Step 2 — build the packet from component + metadata
  policy.py                 Step 3 — named RULE-0xx functions + fail-closed gate
  hashing.py                Step 4 — deterministic SHA-256 ("signing" stand-in)
  pipeline.py               Orchestration (assemble → gate → hash|reject)
  errors.py                 Typed input error
tests/
  inputs/*.yaml             The four component variants used by the test cases
  run_tests.py              Reproduces all five tests + concurrency check
```

Parsing, policy evaluation and packet generation are separate modules, and each
policy rule is its own named function, as the brief asks.

## The policy gate

Seven independent rules run on every packet. The gate is **fail-closed**: the
packet is released only if *all* rules pass, and a failure lists *every* broken
rule in one pass (rules never short-circuit each other).

| Rule      | Check |
|-----------|-------|
| RULE-001  | `component_id` present and matches `C-NNN` (three digits) |
| RULE-002  | `release` is exactly `Release1-MVP` |
| RULE-003  | `owns` non-empty and free of `TBD`/`TODO` placeholder text |
| RULE-004  | `does_not_own` non-empty and not the value `None` |
| RULE-005  | `fail_closed_behaviour` non-empty and mentions rejected/blocked/denied/refused |
| RULE-006  | `acceptance_tests` is a non-empty list |
| RULE-007  | `assembled_at` is a valid ISO 8601 UTC timestamp ending in `Z` |

---

## Test outputs

All captured from an actual run (`python tests/run_tests.py`). Timestamps and
hashes are real and therefore reflect the moment of the run.

### Test 1 — valid C-007 component → pass, exit 0

```json
{
  "packet_id": "BAP-20260713-001",
  "component_id": "C-007",
  "component_name": "Sentinel Request Gateway",
  "release": "Release1-MVP",
  "owns": "Inbound request authentication, rate limiting, structured request logging",
  "does_not_own": "Downstream service routing, payload transformation, response caching",
  "fail_closed_behaviour": "If the gateway is unavailable, all inbound requests are rejected with HTTP 503. No requests are passed downstream without gateway validation.",
  "cr_authority": "BFS-SPEC-003 Section 4.2",
  "zones": [
    "Zone-External"
  ],
  "acceptance_tests": [
    "AT-REQ-001",
    "AT-REQ-002",
    "AT-REQ-004"
  ],
  "assembled_at": "2026-07-13T02:49:20Z",
  "assembler_version": "test-assembler-v0.1",
  "packet_hash": "sha256:62dd1d740ab457cf333fb63f9d1478c68faafc6f455a1ab02fffcd8e4f46d291"
}
[exit code: 0]
```

### Test 2 — `does_not_own: "None"` → RULE-004 fails, exit 1

```json
{
  "status": "rejected",
  "error": "policy_gate_failed",
  "packet_id": "BAP-20260713-001",
  "failed_rules": [
    {
      "rule": "RULE-004",
      "reason": "does_not_own must state explicit non-responsibilities; 'None' is not acceptable"
    }
  ]
}
[exit code: 1]
```

### Test 3 — `acceptance_tests: []` → RULE-006 fails, exit 1

```json
{
  "status": "rejected",
  "error": "policy_gate_failed",
  "packet_id": "BAP-20260713-001",
  "failed_rules": [
    {
      "rule": "RULE-006",
      "reason": "acceptance_tests must be a non-empty list"
    }
  ]
}
[exit code: 1]
```

### Test 4 — `release: "Release2"` → RULE-002 fails, exit 1

```json
{
  "status": "rejected",
  "error": "policy_gate_failed",
  "packet_id": "BAP-20260713-001",
  "failed_rules": [
    {
      "rule": "RULE-002",
      "reason": "release must be exactly 'Release1-MVP', got 'Release2'"
    }
  ]
}
[exit code: 1]
```

### Test 5 — run Test 1 twice on one database → sequence increments

```
run 1: packet_id = BAP-20260713-001  [exit 0]
run 2: packet_id = BAP-20260713-002  [exit 0]
```

### Extra — concurrency stress (20 overlapping processes, one database)

Not required by the brief, but the counter spec stresses correctness *under
concurrent execution*, so this proves it directly rather than by assertion:

```
launched            : 20 concurrent assemblies
distinct packet_ids : 20 (expected 20)
duplicates          : NONE
sequence range      : BAP-20260713-001 -> BAP-20260713-020
```

### Extra — integrity verification (the point of the hash)

```
# untampered packet
verified: true            [exit 0]

# after editing one field of the packet JSON
stored_hash     : sha256:95de0e41f2677c421d76159062e4dceaf6dc9b1ad906c09348c6a9b758b021f8
recomputed_hash : sha256:ba9f4b11bcf56171e18968c65ce13c3cc394f95532b7d6bf86946019152f9046
verified: false           [exit 1]
```

---

## Design decisions

- **Atomic counter via `BEGIN IMMEDIATE`.** The packet id sequence lives in
  SQLite. Each allocation runs inside a `BEGIN IMMEDIATE` transaction, which
  takes the database write lock *up front* rather than lazily. A second process
  allocating at the same time blocks on that lock (bounded by `busy_timeout`)
  until the first commits, so the read-modify-write can't interleave and two
  packets can never share an id. `RETURNING` reads the new value inside the same
  transaction. The concurrency check above exercises this with 20 real
  overlapping processes.

- **Fail-closed, full-report gate.** Every rule always runs; the packet is
  released only if all pass. Failures collect *all* reasons in one pass so an
  operator sees everything wrong at once instead of fixing-and-rerunning. Each
  rule is a small named function (`rule_00N_*`) returning `(rule, passed,
  reason)` — easy to read, test and extend, and not a generic schema validator.

- **Deterministic hashing.** The hash is `sha256` over
  `json.dumps(body, sort_keys=True, separators=(",", ":"))`, computed over the
  packet body *excluding* `packet_hash` itself, so a released packet can be
  re-verified. Sorting keys and fixing separators means whitespace or key order
  can never change the digest — the property that makes signing meaningful.

- **Separation of concerns.** Parsing / assembly / policy / hashing are distinct
  modules; `pipeline.py` wires them together and takes an injected clock and db
  path so the whole flow is testable without touching the wall clock.

- **Timestamps in ISO 8601 UTC** ending in `Z`, matching the programme's stated
  logging convention.

## Assumptions

- **The sequence is per UTC day.** `packet_id` is `BAP-YYYYMMDD-NNN`; I read the
  date prefix as scoping the sequence, so `NNN` restarts at `001` each UTC day.
  (Switching to a single global sequence would be a one-line change to the
  counter key.)
- **A rejected packet still consumes a sequence number.** Assembly (Step 2)
  precedes the gate (Step 3), so the id is allocated before validation. I kept
  that order from the brief; it also means every assembly *attempt* is uniquely
  identifiable in an audit trail. That is why Test 2–4 above show a `packet_id`
  in their error output. Allocating only on success would instead be a small
  reordering in `pipeline.py`.
- **Placeholder and keyword checks are case-insensitive substring matches**
  (e.g. `TBD`, `rejected`). This is the pragmatic reading; a stricter
  word-boundary match would be easy to add if required.
- **`does_not_own: "None"` is rejected case-insensitively** — `none`, `None` and
  `NONE` are all treated as the disallowed "no explicit non-responsibilities"
  value.

## Deliberately simplified

- **Signing is a SHA-256 hash, not real Sigstore.** The brief asks to *simulate*
  signing and show the integrity property; `verify_packet.py` demonstrates
  tamper detection. In the real Build Machine this stage becomes Cosign keyless
  signing with a Rekor transparency record — the hash here is the same
  content-integrity primitive that signing attests to.
- **No packaging/CLI framework.** Standard-library `argparse` only; the brief
  says extra frameworks won't improve the score, and I agree they'd add noise.
- **State is a local SQLite file.** Correct and sufficient for a single host,
  which is all the counter requirement calls for.

## Robustness / error handling

- Missing file, unreadable file, invalid YAML and a missing/!mapping
  `component` block are all converted to a single structured `invalid_input`
  error (exit 2, on stderr) instead of a traceback.
- Missing individual fields don't crash assembly — they become `None` and are
  caught by the relevant policy rule, so the failure is reported as policy
  feedback rather than an exception.
- The counter uses a bounded `busy_timeout`, so contention waits rather than
  erroring.

---

## Self-reported time

- **Started:**  2026-07-13T02:35Z
- **Submitted:** 2026-07-13T05:05Z
- **Total:** ~2.5 hours — design, implementation, the five test cases, the
  concurrency check, and this README.

**What was straightforward:** the parsing, assembly and the seven policy rules —
they map cleanly onto small functions, and the fail-closed "run all, report all"
shape kept the gate simple.

**What was harder than expected:** getting the counter genuinely correct *under
concurrency* rather than just sequential. The naive `SELECT` then `UPDATE` has a
race; `BEGIN IMMEDIATE` + `RETURNING` closes it, and I added the 20-process
stress check specifically to prove there are no duplicate ids rather than assert
it. Deciding whether a rejected packet should consume a sequence number was the
main genuine judgement call — I documented the choice and its alternative above.
