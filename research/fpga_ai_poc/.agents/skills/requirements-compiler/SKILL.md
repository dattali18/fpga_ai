---
name: requirements-compiler
description: Convert an FPGA arithmetic request into an approved, typed component specification.
---

# Requirements compilation

1. Extract name, kind, operand_width, signed, output_mode, overflow, clock_period_ns, reset, interface.
2. Read `context/project_defaults.yaml`. Apply only declared defaults, with `sources[field] = project_default`.
3. Ask the engineer about any other missing fields; in registered mode clock_period_ns is mandatory.
4. Record each field's provenance (`user`, `clarified`, `project_default`).
5. Present contract for explicit engineer approval.
6. Save JSON and invoke `uv run fpga-ai validate <path>`.
7. Preserve unsupported requirements (for example `overflow: saturate`) in the contract; do not rewrite them as supported alternatives.
8. Never invent constraints or claim acceptance before user review.

Prefer asking a single crisp question at a time.
