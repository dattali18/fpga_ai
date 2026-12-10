# FPGA AI — Agent-first vertical-slice PoC

**PoC milestone:** natural-language request → approved Python component contract → semantic candidate discovery → deterministic compatibility validation → generated VHDL-2008 workspace. Initial library: a single configurable adder.

This is **not** a stand-alone LLM application. Use an existing coding agent (Codex, Claude Code, Antigravity) to follow `AGENTS.md`; invoke deterministic Python tools from the agent. No model API keys required.

## Quick start

```sh
uv sync --extra dev
uv run fpga-ai catalog
uv run fpga-ai validate examples/signed24_registered_full.json
uv run fpga-ai match examples/signed24_registered_full.json
uv run fpga-ai generate examples/signed24_registered_full.json --component-id adder_v1
uv run pytest -q
```

Python alternative (after `pip install -e '.[dev]'`): `python -m fpga_ai <command>`.

The example represents already clarified inputs and **illustrates provenance**, not actual approval by a specific engineer. For interactive use, the coding agent must ask the engineer for unresolved parameters and obtain approval of the final contract.

### Try this in your coding agent

> Read `AGENTS.md` and relevant skills. I want a signed 24-bit registered adder with valid_in/valid_out. Compile the requirements and ask me for anything missing, using only documented project defaults. Show me the final specification for approval. Then discover reusable IP, validate compatibility, and generate the workspace. Do not generate new RTL or claim functional/timing verification.

### Command behavior

- `catalog`: structured summaries of YAML library manifests.
- `validate <spec.json>`: enforce canonical Python dataclass and provenance.
- `match <spec.json>`: explicit incompatibility reasons; exit code 2 if no compatible component.
- `generate <spec.json> [--component-id adder_v1] [--context-file notes.md]`: deterministic wrapper and project scaffold. Stops on mismatches and refuses overwrites.

### Repository layout

```text
AGENTS.md                     Portable coding-agent entrypoint
.agents/skills/               Three focused agent skills
context/                      Scope and explicit project defaults
src/fpga_ai/                  Python contracts, matching, CLI, workspace generator
library/adder/                VHDL-2008 source and YAML manifest
examples/                     Example canonical requests
tests/                        Python contract, matching, generation tests
output/                       Ignored generated workspaces
```

### Generated workspace

```text
output/signed24_registered_adder/
  AGENTS.md
  component_spec.json
  selection.json
  README.md
  rtl/arithmetic_adder.vhd
  rtl/signed24_registered_adder.vhd
  context/component.md
  context/agent_notes.md
  .agents/skills/validate-workspace.md
  constraints/README.md
  tb/README.md
```

### Scope and limitations

- Adapter changes VHDL **generics only**. No RTL transformations or composition.
- `G_WIDTH` 2–256; `G_SIGNED` signed/unsigned; `G_REGISTERED` registered/combinational; `G_FULL_PRECISION` N+1 versus N-bit wrap.
- `clk`, synchronous active-high `rst`, `valid_in` and `valid_out`. Reset is ignored in combinational mode (there is no state).
- `clock_period_ns` is a requested constraint recorded in metadata. No device constraints or timing closure are generated or established.
- Single-component matching: unsupported request fails clearly, never silently triggers HDL generation.
- No simulation or synthesis is **required** by milestone A. Optional GHDL smoke check is possible if available.
- Generated workspaces include verification TODOs; they are **not qualified** for FPGA deployment.
- Current schema models arithmetic needs from the adder experiment; additional component kinds may require revisiting semantic fields (e.g., multiplier output width and latency).

### v1.1: Requirement/capability separation

The approved request schema is intentionally **not** constrained by the current IP catalog's capabilities. A requested `overflow: saturate` or `interface: ready_valid` is valid input even if no library component supports it. YAML manifests determine compatibility; unsupported requests produce explicit mismatch reasons and no workspace. This extends requirement values for `overflow`, `reset`, and `interface` to lowercase snake_case tokens; the PoC still has a deliberately small arithmetic contract and does not model arbitrary hardware features yet.

```sh
uv run fpga-ai validate examples/signed24_registered_saturate.json
uv run fpga-ai match examples/signed24_registered_saturate.json   # incompatible; exit 2
uv run pytest -q
```

`result_width` is only derivable for currently defined arithmetic semantics (`full`, `wrap`, `saturate`). Unknown overflow tokens remain valid requirements, but require a formal width rule before code generation is possible.
