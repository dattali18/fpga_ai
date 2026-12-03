---
title: "Workstreams A & C Proof-of-Concept Summary"
author: "Daniel Attali / fpga_ai"
date: "2026-12-03"
lang: en-US
---

# Workstreams A & C Proof-of-Concept Summary

## 1. Objective & Context

To keep engineering momentum while awaiting Track B component contract definitions from Amir, we prototyped **Workstream A (Specification Compiler / Requirements Planner)** and **Workstream C (Component Retrieval & Workspace Generator)** in parallel inside `fpga_ai`.

In preparation for this multi-workstream architecture:

- All Track 1 artifacts (`experiments/`, `context/`, `START_PROMPT.md`) were archived under `archive/track1_dpc/`.
- Unneeded simulation `.log`, waveform (`.vcd`), object (`.o`), and `build/` directories (~4.8 GB) were removed and excluded in `.gitignore` (`*.log`, `build/`, `**/build/`, `workspaces/`), keeping `archive/track1_dpc/` compact at 13 MB with all source RTL, testbenches, manifests, and summaries intact.
- Shared Docker/toolchain infrastructure (`docker/`, `Makefile`, `scripts/`, `research/`, `.agents/`) remains at the repository root.

## 2. Architecture & Components Built

### Workstream A — Requirements Planner (`.agents/skills/requirements_planner/SKILL.md` & `schemas/spec_ir.yaml`)

- **5-Dimension Hardware Audit Checklist:** Audits informal engineer requests across Clocking & Reset, Interfaces, Numerics, Temporal Behavior, and Parameters & Target before emitting a canonical `spec_ir.json`.
- **Single-Batch Clarification & No Silent Assumptions:** Blocking ambiguities are consolidated into one numbered clarification batch with recommended defaults rather than multi-turn guesswork.
- **Explicit Field Provenance:** Every specification field is tagged in `provenance` as `user_explicit`, `user_confirmed_default`, `derived (<formula>)`, or `assumed_needs_expert_review`. Unconfirmed assumptions are surfaced in `expert_review_items` for domain-expert sign-off.
- **Schemas (`schemas/`):** Created `schemas/spec_ir.yaml` and `schemas/component.yaml` to align Spec IR fields with reusable IP component manifests.

### Workstream C — Retrieval & Workspace Generator (`tools/workspace_gen.py` & `library/`)

- **Zero-Dependency Execution:** `tools/workspace_gen.py` uses only the Python 3 standard library (`json`, `pathlib`, `shutil`, `re`, `dataclasses`, `argparse`), requiring no PyYAML or external packages.
- **IP Library (`library/`):** Seeded three reference components, each with `component.yaml`, companion `component.json`, RTL, and `README.md`:
  - `axis_skid_buffer`: VHDL-2008 AXI4-Stream skid buffer (`DATA_WIDTH` 8–64, `II=1`, active-low synchronous reset `rst_n`).
  - `fir_filter_sym`: VHDL-2008 symmetric linear-phase AXI4-Stream FIR filter (`DATA_WIDTH` 8–32, `NUM_TAPS` 4–128, `Q1.15`, `II=1`, active-low synchronous reset `rst_n`).
  - `dpc_matched_filter`: Copied Track 1 M2c DPC RTL (`dpc_pkg.vhd`, `dpc.vhd`) with manifest entries documenting its actual `valid_ready` ports (`ref`, `in`, `out`), active-high `rst`, `ieee.float_pkg` binary32 numerics, and Docker GHDL/Yosys/Series-7 qualification status.
- **Scoring & Scaffolding:** Evaluates functional/tag overlap plus interface protocol, `has_tready`/`has_tlast`, reset polarity/sync, `data_width`, parameter ranges, numerics, and initiation interval to classify `REUSE`, `ADAPT`, or `CREATE`. Generates `workspaces/<component_name>/` (`spec/`, `context/reference_ip/`, `rtl/`, `tb/`, `constraints/`, `scripts/`, `evidence/`, `context/retrieval_decision.md`, and tailored `AGENTS.md`).

## 3. End-to-End PoC Validation Results

`tools/workspace_gen.py` was exercised against three representative specs covering every retrieval branch:

| Spec File | Target Component | Decision | Top Candidate | Key Behavior Observed |
|---|---|---|---|---|
| `specs/fir_reuse_req.json` | `fir_filter_sym_32` | **`REUSE`** | `fir_filter_sym` | Exact match across AXI4-Stream, `rst_n`, `Q1.15`, `II=1`, `DATA_WIDTH=32`, `NUM_TAPS=32`; RTL copied directly into `rtl/`. |
| `specs/dpc_64_req.json` | `dpc_matched_filter_64` | **`ADAPT`** | `dpc_matched_filter` | Functional score 100, total score 65; surfaced **15 exact deltas** (active-high `rst` vs `aresetn`, 3 `valid_ready` 64-bit ports vs 2 `axi4_stream` 32-bit ports, `binary32` vs `Q1.15`, block-buffered vs `II=1`, generic mismatches), **9 `assumed_needs_expert_review` provenance flags**, and **4 `expert_review_items`**. Also staged `axis_skid_buffer` as supporting backpressure IP. |
| `specs/peak_det_create_req.json` | `peak_detector_ts` | **`CREATE`** | `axis_skid_buffer` | No library component met the functional match threshold; generated clean workspace for greenfield RTL implementation. |

## 4. Next Steps for Track B & D Alignment

1. **Schema & Threshold Review with Amir (Track B):** Validate the `schemas/spec_ir.yaml` and `schemas/component.yaml` field contracts, confirm `REUSE` / `ADAPT` / `CREATE` decision boundaries, and resolve the 4 `expert_review_items` in `specs/dpc_64_req.json`.
2. **Adapter / Wrapper Prototyping:** Test an end-to-end `ADAPT` implementation flow inside `workspaces/dpc_matched_filter_64/` using the Docker GHDL 4.1.0 + Yosys 0.33 toolchain (`make smoke-sim` / `make smoke-synth`).
3. **Workstream D Integration:** Connect physical implementation, LUT/DSP/BRAM utilization, and timing reports from Workstream D back into component `qualification` manifests and workspace `evidence/`.
