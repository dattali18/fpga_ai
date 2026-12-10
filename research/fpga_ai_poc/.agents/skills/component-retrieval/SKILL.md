---
name: component-retrieval
description: Discover reusable arithmetic IP, then enforce manifest compatibility.
---

# Retrieval

1. Inspect `uv run fpga-ai catalog` (descriptions and tags support semantic interpretation by the coding agent).
2. Produce a short ranked candidate shortlist by functionality, without changing requirements.
3. Use `uv run fpga-ai match <spec.json>` for deterministic capability checks.
4. A valid requirement does not imply a library capability. Incompatibility must be reported at this stage, not suppressed by changing the request.
5. Select only candidates with `compatible: true`. If absent, report reasons and stop.
6. Do not implement new RTL, edit library RTL, or compose multiple components.

The semantic stage is agent reasoning over manifest descriptions, **not** embeddings or an external retrieval API.
