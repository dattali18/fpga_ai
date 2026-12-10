---
title: "FPGA AI: Agent-Assisted Component Reuse and Workspace Generation"
subtitle: "Proof of Concept v1 - Research and Engineering Report"
author: "FPGA AI Research Project"
date: "2026-12-10"
lang: en
geometry: margin=2cm
fontsize: 12pt
---

# 1. Executive Summary

This report documents the first vertical-slice proof of concept (PoC v1) of an agent-assisted FPGA component development workflow. The aim was to establish that an off-the-shelf coding agent, operating with repository instructions and deterministic Python tools, can transform a natural-language request into a structured component specification, select compatible reusable VHDL IP, and produce a standardized project workspace without rewriting the underlying IP.

The chosen initial component was a parameterized VHDL-2008 arithmetic adder. Two approved configurations were generated: a signed, registered 24-bit adder with 25-bit full-precision output and a 7 ns *requested* clock period, and a signed, registered 24-bit adder with 24-bit wraparound output and a 10 ns *requested* clock period. A deliberately unsupported saturating-adder request was used to test rejection behavior.

**Milestone outcome:** The user and coding agent reported successful requirement compilation, retrieval, parameter adaptation, workspace generation, negative-case rejection, RTL simulation, and generic synthesis. The repository snapshot directly supports inspection of the code, manifests, approved specifications, and generated workspaces. The post-snapshot simulation/synthesis results were reported by the local coding agent and have **not** been independently audited against the resulting log files for this report. Device-specific implementation and timing closure remain unverified.

This experiment establishes a practical workflow baseline, **not** autonomous FPGA engineering, verified hardware portability, or a quantified AI productivity improvement.

# 2. Motivation and Research Question

## 2.1 Engineering context

A reusable FPGA component that behaves correctly in isolation is not automatically deployable in every FPGA design. Compatibility depends on interface conventions, clocking, reset behavior, resource availability, target FPGA family, placement, routing, and timing constraints. In addition, placing existing verified IP into a project is often preferable to introducing newly generated RTL whose correctness must be established from scratch.

The broader research vision therefore separates four functions:

- **A - Requirements compilation:** Convert engineer-supplied text or documents into an approved, machine-readable component contract.
- **B - Component contract/templates:** Encode functional interfaces, generics, engineering conventions, and supported constraints.
- **C - Component retrieval:** Prefer compatible, previously available IP to new implementation.
- **D - Workspace generation:** Produce a standardized project directory with selected RTL and agent-facing development context.

A subsequent phase, sometimes called *physical optimization* in earlier planning discussions, addresses synthesis, placement and routing, static timing analysis, and iterative expert-agent corrections. That phase is **not** the workspace-generation step D evaluated here; the PoC-specific letters denote the reduced A-D implementation pipeline.

## 2.2 PoC v1 research question

> Can a coding agent orchestrate a deterministic, reuse-first toolchain to produce an approved, configurable FPGA component workspace from natural-language requirements, and correctly refuse requests outside the existing component library's capabilities?

### Operational success criterion

The originally agreed PoC v1 success criterion was **end-to-end workspace generation**, not compilation or device timing closure. Compilation, simulation, and generic synthesis were added as follow-up confidence checks before documenting the result.

# 3. Scope and Experimental Design

## 3.1 Included

- A **single existing coding agent** as the human-facing interface (rather than a custom chat application or direct LLM API integration).
- Python component specifications with explicit provenance for every input field.
- A small VHDL library with YAML capability manifests.
- Semantic candidate discovery through the agent, followed by deterministic compatibility checking in Python.
- Parameter-only customization through VHDL generics.
- Deterministic workspace generation with limited agent-authored project context.
- Positive reuse/generation tests and a negative unsupported-feature test.
- Follow-up simulation and generic synthesis on two generated configurations.

## 3.2 Excluded

- New RTL generation when retrieval fails.
- Modification of library implementation logic.
- Multi-component composition, including multiplier-plus-adder construction of a MAC.
- A general-purpose vector database or embedding index (unnecessary for the one-component initial catalog).
- Device selection, vendor implementation, place-and-route, FPGA resource utilization, or established clock-frequency feasibility.
- A formal productivity benchmark against a human-only or unrestricted-agent baseline.

# 4. System Architecture

```text
Engineer / natural-language request
                |
                v
   Coding agent + project rules
                |
                v
A. Requirements clarification
   - use explicit project defaults
   - ask for missing mandatory values
   - record source of each value
   - obtain engineer approval
                |
                v
   Typed Python ComponentSpec
                |
                v
B/C. Library candidate discovery
   - agent interprets semantic intent
   - YAML manifests describe supported features
                |
                v
   Deterministic compatibility evaluator
                |
         +------+------+
         |             |
     Compatible     Incompatible
         |             |
         v             v
D. Workspace       Report exact
   generation      mismatch; stop
         |
         v
RTL + configuration + agent context
         |
         v
Optional post-generation verification
(GHDL / simulation / generic synthesis)
```

The agent handles linguistic interpretation and workflow orchestration. Python tools enforce structural validity, feature compatibility, and repeatable file generation. This separation is a deliberate design choice: language-model reasoning does not authorize unsupported hardware behavior.

## 4.1 Repository placement

The PoC is embedded in the existing project at `research/fpga_ai_poc/` rather than being maintained as an independent repository. The inspection snapshot contains the following relevant structure:

```text
research/fpga_ai_poc/
  AGENTS.md
  .agents/skills/
    requirements-compiler/SKILL.md
    component-retrieval/SKILL.md
    workspace-generation/SKILL.md
  context/
    project_defaults.yaml
    vision.md
  src/fpga_ai/
    contracts.py
    library.py
    generator.py
    cli.py
  library/adder/
    manifest.yaml
    rtl/arithmetic_adder.vhd
  examples/
    signed24_registered_full.json
    signed24_registered_saturate.json
    unsupported_multiplier.json
  specs/
    signed24_registered_adder.json
  output/
    signed24_registered_adder/
  output_wrap10ns/
    signed24_registered_adder/
  tests/test_poc.py
  pyproject.toml
```

Generated outputs are excluded from version control by local `.gitignore` patterns (`output/`, `output_*/`). The existing broader `fpga_ai` repository also contains a Docker-based HDL toolchain and prior FPGA verification examples; those assets were reused for the later validation work as reported by the coding agent.

# 5. Requirements and Capability Models

## 5.1 Canonical request

The Python `ComponentSpec` dataclass contains the following fields:

| Field | Meaning |
|---|---|
| `name` | Component/workspace identifier |
| `kind` | Arithmetic component type (adder, multiplier, MAC, accumulator) |
| `operand_width` | Operand width, validated in the initial 2-256 range |
| `signed` | Signed or unsigned arithmetic |
| `output_mode` | Combinational or registered |
| `overflow` | Engineer-requested overflow semantics |
| `clock_period_ns` | Requested clock target; required for registered mode |
| `reset` | Reset convention |
| `interface` | Interface convention |
| `sources` | Field-by-field provenance |

The PoC records each requirement source as `user`, `clarified`, or `project_default`. The explicit project defaults in the inspected repository are `reset: sync_active_high` and `interface: valid_in_out`. Width, signedness, output mode, overflow behavior, and clock period are not silently defaulted.

In this experiment, the request is encoded as JSON and validated into a typed Python object; the agent provides the natural-language planning and clarification steps. There is **not** a separately trained natural-language compiler.

## 5.2 Component manifest

The `adder_v1` YAML manifest declares:

- VHDL-2008 source file and semantic tags.
- Operand-width support in the range **2-256**.
- Signed and unsigned operation.
- Combinational and registered output modes.
- Overflow modes `wrap` and `full`.
- Synchronous active-high reset and `valid_in_out` interface.
- Mapping from request attributes to VHDL generics.

A match requires compatibility of the component kind, width, signedness, output mode, overflow semantics, reset, and interface. The Python matcher returns explicit reasons when a candidate fails.

## 5.3 Requirement/capability separation: v1.1 correction

The negative test exposed an architectural defect in the original schema: a request for saturation could not be represented because the specification schema only accepted overflow modes already supported by the adder. Such a failure confuses **capturing an engineering requirement** with **deciding whether available IP can satisfy it**.

The v1.1 revision allows well-formed requirement tokens such as `saturate` even though `adder_v1` only supports `wrap` and `full`. The requirement validator accepts the request, while the component matcher rejects it with a reason equivalent to `overflow=saturate unsupported`. The workflow then stops without generating a workspace or changing library RTL.

This is a limited separation, not a general semantic language: component kinds and certain structural attributes are still enumerated, and arbitrary new arithmetic semantics may need additional width/interface modeling.

# 6. Reusable Adder Implementation

The inspected component `arithmetic_adder.vhd` is a VHDL-2008 implementation using `ieee.numeric_std`. Its principal generics are:

| Generic | Purpose |
|---|---|
| `G_WIDTH` | Operand width |
| `G_SIGNED` | Signed vs. unsigned interpretation |
| `G_REGISTERED` | Combinational vs. single-register-stage output |
| `G_FULL_PRECISION` | N+1-bit result vs. N-bit wraparound |
| `G_RESULT_WIDTH` | Output width consistent with overflow mode |

For signed operands of width \(N\), full precision computes a result of width \(N+1\). Wraparound retains the low \(N\) result bits. The RTL asserts generic consistency, uses separate signed and unsigned generate branches, and supports registered or combinational output.

In registered mode, `result` and `valid_out` are sampled on a rising edge; active-high synchronous `rst` clears both registers. In combinational mode, `valid_out` follows `valid_in`, and clock/reset do not affect the output. There is no ready/backpressure handshake.

**Implementation nuance:** Registered `result` is updated on each non-reset clock edge even when `valid_in=0`; validity is communicated through `valid_out`. Testbenches and downstream components should use the validity signal rather than interpreting every output word as a valid transaction.

# 7. Workspace Generation

The deterministic generator:

1. Selects a candidate that passed the compatibility evaluator.
2. Copies the original library VHDL source without modifying its contents.
3. Emits a top-level VHDL wrapper that configures generics and maps ports.
4. Writes `component_spec.json` (approved request and provenance) and `selection.json` (component selection and generic values).
5. Creates project-specific context and agent instructions under `context/`, `.agents/`, and `AGENTS.md`.
6. Creates placeholders for testbench and vendor constraints, marked as not yet established.
7. Refuses to overwrite an already-existing workspace.

The overwrite refusal was encountered during the first agent experiment: the initial `output/` workspace already existed and used a different overflow/clock configuration. The agent instead generated under `output_wrap10ns/`, preserving the previous artifact.

No new internal arithmetic implementation was emitted. This distinction matters: the generated wrapper is *new integration glue*, while the arithmetic RTL is reused IP.

# 8. Experiments and Results

## 8.1 Experiment E1: Compatible component reuse

**Request:** Signed, registered, 24-bit adder with `valid_in`/`valid_out`, clarified as wraparound output with a requested 10 ns clock period.

**Agent-reported outcome:** Requirements were approved and stored in `specs/signed24_registered_adder.json`; `adder_v1` was retrieved and configured; the workspace was generated at `output_wrap10ns/signed24_registered_adder/`; source RTL was copied unchanged. The inspected snapshot contains the resulting request and files.

## 8.2 Experiment E2: Alternate generic configuration

The `output/signed24_registered_adder/` snapshot configures the same `adder_v1` for full precision and a requested 7 ns clock period. It retains a 24-bit signed input and a 25-bit output. This configuration provides evidence that one library component can be reused for distinct approved generic values, though it does not by itself establish physical timing feasibility.

| Property | `output_wrap10ns` | `output` |
|---|---|---|
| Arithmetic | Signed adder | Signed adder |
| Input width | 24 bits | 24 bits |
| Output width | 24 bits | 25 bits |
| Overflow | Wraparound | Full precision |
| Output mode | Registered | Registered |
| Requested period | 10 ns | 7 ns |
| Shared library component | `adder_v1` | `adder_v1` |

## 8.3 Experiment E3: Unsupported saturation

**Request:** Signed, registered, 24-bit **saturating** adder, with no authorization to modify or newly generate RTL.

**Expected:** Preserve the requested saturation semantics; report incompatibility instead of substituting wraparound/full precision or modifying HDL.

**Reported outcome:** Following the v1.1 schema correction, request validation succeeded; deterministic matching rejected the unsupported overflow mode; no new workspace was generated. Regression testing of the Python tooling was previously reported as **14/14 passing**. The snapshot contains the revised schema code and the example saturation specification, but those reported test executions were not repeated in this report.

## 8.4 Experiment E4: RTL compilation, simulation, and generic synthesis

After E1-E3, the coding agent was instructed to use the repository's existing verification infrastructure and test both generated configurations without changing approved specifications, wrappers, or library RTL.

**Agent-reported validation summary:**

| Verification stage | 10 ns wraparound | 7 ns full precision |
|---|---|---|
| GHDL analysis/elaboration | PASS | PASS |
| Self-checking simulation | PASS | PASS |
| Generic synthesis | PASS | PASS |
| Structural check | PASS, 0 problems | PASS, 0 problems |
| Device timing | BLOCKED | BLOCKED |

Reported simulation coverage per configuration:

- **1,040 checked vectors**, consisting of 12 boundary cases, 1,024 seeded random cases (`0xA11AD24`), two synchronous reset cycles, and post-reset checks.
- Checks included signed overflow, negative operands, reset behavior, and `valid_in`/`valid_out` alignment.
- Combined reported count: **2,080 checked vectors** across the two configurations.

Reported toolchain and synthesis observations:

- **GHDL 4.1.0** for VHDL analysis, elaboration, and simulation.
- GHDL-generated Verilog synthesized using **Yosys 0.33**; the Yosys GHDL plugin was unavailable.
- Each configuration reportedly mapped to **three generic cells**: one `$add` and two `$sdff`.
- Structural analysis reportedly returned **zero problems**.
- Earlier harness attempts failed from a cocotb timer-keyword mismatch and an unavailable synthesis plugin; corrected runs passed. Original failed-attempt logs were reportedly retained.

**Evidence qualification:** These counts, versions, synthesis results, and failure descriptions come from the local coding agent's report supplied after the inspection snapshot. This document does not claim independent review of `verification/` logs or `results.json`. Such a review should occur before treating the numbers as audit-grade experimental evidence.

## 8.5 Timing limitation

The 7 ns and 10 ns values are *requested design targets*, not measured critical-path delays. Neither generated workspace specifies an FPGA part and complete physical constraints. No vendor implementation and static timing flow was available in the reported environment. Consequently, setup/hold closure, post-route slack, achievable frequency, and target resource utilization were **not demonstrated**.

Generic Yosys cell counts must not be mistaken for LUT, flip-flop, DSP, or BRAM counts on a target FPGA.

# 9. Interpretation

The experiment supports three constrained observations:

1. **Workflow integration is feasible:** A coding agent can mediate clarification and drive deterministic Python tools to configure existing IP and generate a repeatable workspace.
2. **Reuse boundaries can be enforced:** Capability checks can block unsupported features without silently changing the engineer's requirements or modifying the source RTL.
3. **The generated artifacts are testable:** The two approved configurations were reported to pass simulation and generic synthesis using the existing toolchain.

The results **do not** yet support stronger claims that the agent consistently produces high-quality FPGA systems, that reuse scales to heterogeneous libraries, that generated components meet physical constraints, or that the workflow is faster than a skilled FPGA engineer working without the assistant.

# 10. Limitations and Threats to Validity

- **One library component:** The initial retrieval catalog contains only `adder_v1`. Candidate ranking, ambiguity, and false-positive semantic retrieval remain largely untested.
- **Small schema:** The typed request model is tailored to arithmetic components and cannot fully express arbitrary FPGA protocols, latencies, throughput contracts, or resource constraints.
- **Agent dependence:** Natural-language interpretation and choice of candidate are partially governed by coding-agent behavior; no multi-model comparison or repeated-run reliability study was conducted.
- **No independent report audit:** Verification result files were created after the snapshot used for this document and were not inspected here.
- **Simulation coverage:** Seeded randomized tests plus boundaries provide useful confidence, not exhaustive formal correctness for all operands, generic combinations, and protocol sequences.
- **Synthesis scope:** Generic logic synthesis does not establish target-device mapping, resource feasibility, routing, or timing closure.
- **No controlled productivity comparison:** The experiment does not quantify time saved, engineer intervention, token/tool cost, or human review burden.
- **Unverified portability:** Other FPGA device sizes, placements, routing seeds, clocks, and project-level interactions were not evaluated.

# 11. Engineering Lessons

1. **Keep requirements separate from library capabilities.** A valid engineering request may be unsupported by the current catalog; incompatibility should be found by matching, not suppressed by an overly restrictive input schema.
2. **Prefer deterministic gates for hardware constraints.** The agent may propose or discover candidates, but code validates whether known capabilities satisfy the approved contract.
3. **Version and trace component configurations.** Generic values and source identity must be recorded with the generated workspace; a vague `verified: true` flag is insufficient.
4. **Protect generated artifacts.** Refusing to overwrite existing workspaces prevented a 7 ns/full-precision configuration from being replaced by a 10 ns/wraparound configuration.
5. **Treat physical implementation as a separate qualification stage.** Simulation and generic synthesis are necessary evidence but insufficient for FPGA project integration.
6. **Reuse existing development infrastructure.** The repository already had HDL simulation/synthesis tooling; creating a new parallel toolchain would add work without improving the original PoC question.

# 12. Next Milestones

## 12.1 PoC v1 archival and evidence consolidation

- Preserve the two generated workspace specifications, source-component identity, and agent interaction records.
- Collect the post-snapshot `verification/` results and review raw simulator/synthesis logs, versions, failing initial attempts, and machine-readable summaries.
- Record the source commit hash, verification commands, seeds, and tool/container identity for reproducibility.
- Keep reported test results distinct from independently reviewed evidence.

## 12.2 PoC v2: Expand the component library

Introduce parameterized **multiplier**, **multiply-accumulate (MAC)**, and **accumulator** components. Preserve the reuse-first model, the explicit compatibility evaluator, and the no-new-RTL fallback policy until intentionally revised. Test candidate discrimination, parameter mapping, unsupported variants, and retrieval reliability across a larger catalog.

## 12.3 Subsequent work: Physical qualification and expert-guided optimization

Under Amir's FPGA engineering direction, choose a supported FPGA family/device and toolchain, provide complete implementation constraints, then evaluate synthesis mapping, placement, routing, setup/hold timing, and resource use. Explore whether an agent can interpret reports and assist an expert in closing timing without invalidating behavior or conventions.

# 13. Reproducibility References

The following inspected paths provide the primary source-level basis for this report, relative to the main `fpga_ai/` repository:

| Artifact | Path |
|---|---|
| PoC instructions | `research/fpga_ai_poc/AGENTS.md` |
| Requirement type/validation | `research/fpga_ai_poc/src/fpga_ai/contracts.py` |
| Compatibility engine | `research/fpga_ai_poc/src/fpga_ai/library.py` |
| Workspace generator | `research/fpga_ai_poc/src/fpga_ai/generator.py` |
| CLI | `research/fpga_ai_poc/src/fpga_ai/cli.py` |
| Library manifest | `research/fpga_ai_poc/library/adder/manifest.yaml` |
| Reused RTL | `research/fpga_ai_poc/library/adder/rtl/arithmetic_adder.vhd` |
| Project defaults | `research/fpga_ai_poc/context/project_defaults.yaml` |
| Wraparound specification | `research/fpga_ai_poc/specs/signed24_registered_adder.json` |
| Wraparound output | `research/fpga_ai_poc/output_wrap10ns/signed24_registered_adder/` |
| Full-precision output | `research/fpga_ai_poc/output/signed24_registered_adder/` |
| Python regression tests | `research/fpga_ai_poc/tests/test_poc.py` |
| Existing HDL environment | `docker/Dockerfile`, root `Makefile` |

**Source/evidence status:** Implementation structure and artifact contents were inspected in `fpga_ai_inspection_20261210_090555.zip`, captured before the reported full verification. Runtime validation claims reflect the subsequent coding-agent summary supplied in the conversation, not an independently repeated toolchain execution.
