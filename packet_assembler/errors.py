"""Typed input error.

Malformed input (bad path, invalid YAML, missing `component` block) raises
InputError, which the CLI turns into exit code 2. A policy failure is not an
error here -- it's an expected gate outcome, reported as JSON with exit code 1.
"""


class InputError(Exception):
    """Raised when the input cannot be read or parsed into a component."""
