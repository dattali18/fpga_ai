"""Deterministic workspace generation; never alters library RTL."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

from .contracts import ComponentSpec, OutputMode
from .library import Candidate


class GenerationError(RuntimeError):
    pass


def generate(spec: ComponentSpec, candidate: Candidate, output_root: Path, context_file: Path | None = None) -> Path:
    if not candidate.compatible:
        raise GenerationError("Cannot generate: candidate failed compatibility checks: " + "; ".join(candidate.reasons))
    if spec.kind.value != "adder" or candidate.manifest.get("id") != "adder_v1":
        raise GenerationError("Only the curated adder_v1 generator is implemented")
    target = output_root / spec.name
    if target.exists():
        raise GenerationError(f"Refusing to overwrite existing workspace: {target}")
    if context_file is not None and (not context_file.is_file() or not context_file.read_text(encoding="utf-8").strip()):
        raise GenerationError("context_file must be an existing nonempty Markdown file")
    rtl = candidate.manifest_path.parent / candidate.manifest["rtl_file"]
    if not rtl.is_file() or not rtl.resolve().is_relative_to(candidate.manifest_path.parent.resolve()):
        raise GenerationError("RTL source missing or outside component library")
    target.mkdir(parents=True)
    try:
        for directory in ("rtl", "tb", "constraints", "context", ".agents/skills"):
            (target / directory).mkdir(parents=True, exist_ok=True)
        shutil.copy2(rtl, target / "rtl" / "arithmetic_adder.vhd")
        requested = spec.to_dict()
        (target / "component_spec.json").write_text(json.dumps(requested, indent=2) + "\n", encoding="utf-8")
        g = {"G_WIDTH": spec.operand_width, "G_SIGNED": spec.signed,
             "G_REGISTERED": spec.output_mode == OutputMode.REGISTERED,
             "G_FULL_PRECISION": spec.overflow == "full",
             "G_RESULT_WIDTH": spec.result_width}
        selection = {"library_component": candidate.manifest["id"], "source_manifest": str(candidate.manifest_path),
                     "source_rtl": str(rtl), "generics": g, "result_width": spec.result_width,
                     "qualification": "UNVERIFIED_IN_TARGET_WORKSPACE"}
        (target / "selection.json").write_text(json.dumps(selection, indent=2) + "\n", encoding="utf-8")
        mapping = ",\n".join(f"      {k} => {'true' if v is True else 'false' if v is False else v}" for k, v in g.items())
        top = f'''library ieee;
use ieee.std_logic_1164.all;

entity {spec.name} is
  port (
    clk       : in  std_logic;
    rst       : in  std_logic;
    valid_in  : in  std_logic;
    a         : in  std_logic_vector({spec.operand_width - 1} downto 0);
    b         : in  std_logic_vector({spec.operand_width - 1} downto 0);
    valid_out : out std_logic;
    result    : out std_logic_vector({spec.result_width - 1} downto 0)
  );
end entity;

architecture rtl of {spec.name} is
begin
  u_adder: entity work.arithmetic_adder
    generic map (
{mapping}
    )
    port map (
      clk => clk, rst => rst, valid_in => valid_in,
      a => a, b => b, valid_out => valid_out, result => result
    );
end architecture;
'''
        (target / "rtl" / f"{spec.name}.vhd").write_text(top, encoding="utf-8")
        (target / "context" / "component.md").write_text(
            f"# {spec.name}\n\nRequest kind: {spec.kind.value}. Width: {spec.operand_width}. "
            f"Signed: {spec.signed}. Output: {spec.output_mode.value}. Overflow: {spec.overflow}.\n\n"
            "The adder is retrieved, not newly designed. Reused RTL must remain unchanged.\n"
            "No simulation, synthesis, timing closure, or hardware qualification has been performed.\n", encoding="utf-8")
        (target / "context" / "agent_notes.md").write_text(
            context_file.read_text(encoding="utf-8") if context_file else
            "# Pending agent-authored project context\n\nThe coding agent should replace this with project-specific "
            "usage guidance, assumptions, and follow-up validation tasks. Do not claim verified timing.\n", encoding="utf-8")
        (target / "AGENTS.md").write_text(
            f"# Agent instructions: {spec.name}\n\n"
            "- Treat `component_spec.json` as approved requirements; provenance is recorded in `sources`.\n"
            "- Do not edit `rtl/arithmetic_adder.vhd` as part of parameter-only adaptation.\n"
            "- `rtl/" + spec.name + ".vhd` instantiates the library component using configured generics.\n"
            "- Review `selection.json` before proposing changes.\n"
            "- Do not claim functional verification, synthesis, timing closure, or portability without evidence.\n"
            "- For subsequent coding tasks, add tests and target-device constraints before hardware use.\n", encoding="utf-8")
        (target / ".agents" / "skills" / "validate-workspace.md").write_text(
            "# Validate this workspace\n\n"
            "1. Inspect `component_spec.json` and `selection.json`.\n"
            "2. Run VHDL-2008 analysis and simulation using an installed HDL simulator.\n"
            "3. Confirm reset and valid latency with tests.\n"
            "4. Synthesize and run static timing analysis for the actual FPGA target.\n"
            "5. Record evidence and tool versions; never infer closure from RTL alone.\n", encoding="utf-8")
        (target / "README.md").write_text(
            f"# {spec.name}\n\nGenerated from library component `adder_v1`.\n\n"
            "Files: `component_spec.json` (approved request), `selection.json` (selected source/generics), "
            "`rtl/` (copied IP and generated wrapper), `context/` (project context), `.agents/` (validation guidance).\n\n"
            "**Status: generated, not simulated or implementation-qualified.**\n\n"
            "GHDL optional smoke test:\n\n"
            f"```sh\nghdl -a --std=08 rtl/arithmetic_adder.vhd rtl/{spec.name}.vhd\n"
            f"ghdl -e --std=08 {spec.name}\n```\n", encoding="utf-8")
        (target / "constraints" / "README.md").write_text(
            f"# Target constraints\n\nRequested clock period: {spec.clock_period_ns} ns.\n"
            "No vendor-specific constraint file is emitted; select target device/toolchain before timing analysis.\n", encoding="utf-8")
        (target / "tb" / "README.md").write_text(
            "# Verification TODO\n\nNo testbench generated for milestone A. "
            "Add testbench for reset, signed/unsigned overflow, and valid latency.\n", encoding="utf-8")
    except Exception:
        shutil.rmtree(target)
        raise
    return target
