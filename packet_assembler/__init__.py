"""Minimal policy-gated Build Authority Packet assembler.

The pipeline is split into small, single-responsibility modules so that
parsing, sequence allocation, assembly, policy evaluation and hashing can be
read, tested and reasoned about in isolation:

    parsing   -> read and validate the YAML component definition
    counter   -> allocate an atomic, concurrency-safe packet sequence number
    assembly  -> build the packet dict from the component + runtime metadata
    policy    -> named RULE-0xx functions + a fail-closed gate
    hashing   -> deterministic SHA-256 over the packet ("signing" step)
"""

__version__ = "test-assembler-v0.1"
