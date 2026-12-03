#!/usr/bin/env python3
"""Workstream C: Component Retrieval & Workspace Generator (Python stdlib only)."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent

# Weighted domain/algorithm keywords to distinguish core DSP matches from generic terms.
HIGH_VALUE_TOKENS = {
    "dpc",
    "matched",
    "radar",
    "compression",
    "pulse",
    "complex",
    "iq",
    "fir",
    "skid",
    "buffer",
}
STOP_WORDS = {
    "a",
    "an",
    "and",
    "at",
    "block",
    "computing",
    "for",
    "from",
    "in",
    "into",
    "of",
    "on",
    "operating",
    "or",
    "over",
    "providing",
    "stage",
    "tap",
    "taps",
    "the",
    "to",
    "using",
    "with",
}


@dataclass
class CandidateEval:
    """Evaluation summary of one library component against the target Spec IR."""

    comp_id: str
    comp_dir: Path
    manifest: dict[str, Any]
    functional_score: int
    compatibility_score: int
    total_score: int
    matched_tokens: list[str] = field(default_factory=list)
    matches: list[str] = field(default_factory=list)
    deltas: list[str] = field(default_factory=list)


def tokenize(text: str) -> set[str]:
    """Extract normalized alphanumeric tokens, stripping common stop words."""
    raw = re.findall(r"[a-z0-9]+", text.lower())
    tokens: set[str] = set()
    for tok in raw:
        if tok in STOP_WORDS or tok.isdigit():
            continue
        tokens.add(tok)
        if "_" in tok:
            tokens.update(p for p in tok.split("_") if p and p not in STOP_WORDS)
    # Also expand snake_case from original string before punctuation strip
    for snake in re.findall(r"[a-z0-9_]+", text.lower()):
        if "_" in snake:
            for part in snake.split("_"):
                if part and not part.isdigit() and part not in STOP_WORDS:
                    tokens.add(part)
    return tokens


def extract_spec_tokens(spec: dict[str, Any]) -> set[str]:
    """Collect semantic tokens from spec metadata, summary, tags, and numerics."""
    meta = spec.get("metadata", {})
    numerics = spec.get("numerics", {})
    parts = [
        str(meta.get("component_name", meta.get("name", ""))),
        str(meta.get("domain", "")),
        str(spec.get("functional_summary", "")),
        str(numerics.get("input_format", numerics.get("format", ""))),
    ]
    return tokenize(" ".join(parts))


def extract_comp_tokens(comp: dict[str, Any]) -> set[str]:
    """Collect semantic tokens from component id, metadata, tags, and summary."""
    meta = comp.get("metadata", {})
    numerics = comp.get("numerics", {})
    parts = [
        str(comp.get("id", "")),
        str(meta.get("name", "")),
        str(comp.get("functional_summary", "")),
        " ".join(str(t) for t in comp.get("tags", [])),
        str(numerics.get("format", "")),
    ]
    return tokenize(" ".join(parts))


def normalize_reset(clocking: dict[str, Any]) -> tuple[str, str, bool]:
    """Normalize flat or nested reset fields to (name, polarity, is_sync)."""
    reset = clocking.get("reset")
    if isinstance(reset, dict):
        name = str(reset.get("name", "rst"))
        polarity = str(reset.get("polarity", "unknown"))
        sync_val = reset.get("sync", True)
    else:
        name = str(clocking.get("reset_name", "rst"))
        polarity = str(clocking.get("reset_polarity", "unknown"))
        sync_val = clocking.get("reset_sync", True)

    if isinstance(sync_val, str):
        is_sync = sync_val.strip().lower() in {"true", "sync", "synchronous", "1", "yes"}
    else:
        is_sync = bool(sync_val)
    return name, polarity, is_sync


def resolve_width(raw_width: Any, comp_params: dict[str, Any]) -> tuple[int | None, int | None]:
    """Resolve an interface width (int or parameter name) to (min_w, max_w)."""
    if isinstance(raw_width, int):
        return raw_width, raw_width
    if isinstance(raw_width, str) and raw_width in comp_params:
        pdef = comp_params[raw_width]
        if isinstance(pdef, dict):
            return pdef.get("min"), pdef.get("max")
    return None, None


def evaluate_interfaces(
    spec_ifaces: list[dict[str, Any]],
    comp_ifaces: list[dict[str, Any]],
    comp_params: dict[str, Any],
) -> tuple[list[str], list[str], int]:
    """Compare spec interfaces against component interfaces."""
    matches: list[str] = []
    deltas: list[str] = []
    points = 0

    if len(spec_ifaces) != len(comp_ifaces):
        deltas.append(
            f"Interface count mismatch: spec requires {len(spec_ifaces)} "
            f"({', '.join(i.get('name', '?') for i in spec_ifaces)}), "
            f"component exposes {len(comp_ifaces)} "
            f"({', '.join(i.get('name', '?') for i in comp_ifaces)})."
        )
    else:
        matches.append(f"Interface count matches ({len(spec_ifaces)}).")
        points += 5

    comp_by_dir: dict[str, list[dict[str, Any]]] = {}
    for ci in comp_ifaces:
        comp_by_dir.setdefault(str(ci.get("direction", "")), []).append(ci)

    for si in spec_ifaces:
        sname = si.get("name", "?")
        sdir = str(si.get("direction", ""))
        sproto = str(si.get("protocol", ""))
        swidth = si.get("data_width")
        stready = si.get("has_tready")
        stlast = si.get("has_tlast")

        candidates = comp_by_dir.get(sdir, [])
        if not candidates:
            deltas.append(f"Interface '{sname}' ({sdir}): no matching direction in component.")
            continue

        # Pick best-matching direction candidate (preferring protocol match).
        ci = next((c for c in candidates if c.get("protocol") == sproto), candidates[0])
        cname = ci.get("name", "?")
        cproto = str(ci.get("protocol", ""))

        if cproto == sproto:
            matches.append(f"Interface '{sname}' -> '{cname}': protocol '{sproto}' matches.")
            points += 10
        else:
            deltas.append(
                f"Interface '{sname}' vs '{cname}': protocol mismatch "
                f"(spec='{sproto}', component='{cproto}')."
            )

        if stready is not None:
            ctready = ci.get("has_tready")
            if ctready == stready:
                matches.append(f"Interface '{sname}' -> '{cname}': has_tready={stready} matches.")
                points += 5
            else:
                deltas.append(
                    f"Interface '{sname}' vs '{cname}': has_tready mismatch "
                    f"(spec={stready}, component={ctready})."
                )

        if stlast is not None:
            ctlast = ci.get("has_tlast")
            if ctlast == stlast:
                matches.append(f"Interface '{sname}' -> '{cname}': has_tlast={stlast} matches.")
                points += 3
            else:
                deltas.append(
                    f"Interface '{sname}' vs '{cname}': has_tlast mismatch "
                    f"(spec={stlast}, component={ctlast})."
                )

        if isinstance(swidth, int):
            w_min, w_max = resolve_width(ci.get("data_width"), comp_params)
            if w_min is not None and w_max is not None and w_min <= swidth <= w_max:
                matches.append(
                    f"Interface '{sname}' -> '{cname}': data_width={swidth} within [{w_min}, {w_max}]."
                )
                points += 7
            else:
                deltas.append(
                    f"Interface '{sname}' vs '{cname}': data_width mismatch "
                    f"(spec={swidth}, component={ci.get('data_width')})."
                )

    return matches, deltas, points


def evaluate_parameters(
    spec_params: dict[str, Any], comp_params: dict[str, Any]
) -> tuple[list[str], list[str], int]:
    """Compare spec parameters against component generic definitions."""
    matches: list[str] = []
    deltas: list[str] = []
    points = 0

    for pname, pval in spec_params.items():
        if pname not in comp_params:
            deltas.append(f"Parameter '{pname}={pval}': not exposed by component.")
            continue
        pdef = comp_params[pname]
        if isinstance(pval, int) and isinstance(pdef, dict):
            pmin = pdef.get("min")
            pmax = pdef.get("max")
            ok_min = pmin is None or (isinstance(pmin, int) and pval >= pmin)
            ok_max = pmax is None or (isinstance(pmax, int) and pval <= pmax)
            if ok_min and ok_max:
                matches.append(f"Parameter '{pname}={pval}' within [{pmin}, {pmax}].")
                points += 8
            else:
                deltas.append(
                    f"Parameter '{pname}={pval}' out of component range [{pmin}, {pmax}]."
                )
        else:
            matches.append(f"Parameter '{pname}' present in component.")
            points += 4

    # Flag required component parameters with no default that spec does not supply.
    for cname, cdef in comp_params.items():
        if cname not in spec_params and isinstance(cdef, dict) and cdef.get("default") is None:
            deltas.append(
                f"Component generic '{cname}' has no default and is absent from spec parameters."
            )

    return matches, deltas, points


def evaluate_numerics_and_temporal(
    spec: dict[str, Any], comp: dict[str, Any]
) -> tuple[list[str], list[str], int]:
    """Compare numeric representation and temporal throughput/latency contracts."""
    matches: list[str] = []
    deltas: list[str] = []
    points = 0

    s_num = spec.get("numerics", {})
    c_num = comp.get("numerics", {})
    s_fmt = str(s_num.get("input_format", s_num.get("format", ""))).lower()
    c_fmt = str(c_num.get("format", "")).lower()
    if s_fmt and c_fmt:
        # Treat Q1.15 and fixed_q15 as compatible fixed-point format families.
        s_is_q15 = "q1.15" in s_fmt or "q15" in s_fmt
        c_is_q15 = "q1.15" in c_fmt or "q15" in c_fmt
        if s_fmt == c_fmt or (s_is_q15 and c_is_q15):
            matches.append(f"Numeric format compatible (spec='{s_fmt}', component='{c_fmt}').")
            points += 10
        else:
            deltas.append(f"Numeric format mismatch (spec='{s_fmt}', component='{c_fmt}').")

    s_tmp = spec.get("temporal", {})
    c_tmp = comp.get("temporal", {})
    s_ii = s_tmp.get("initiation_interval")
    c_ii = c_tmp.get("initiation_interval")
    if s_ii is not None:
        if c_ii == s_ii:
            matches.append(f"Initiation interval II={s_ii} matches.")
            points += 10
        else:
            deltas.append(
                f"Initiation interval mismatch (spec II={s_ii}, component II={c_ii})."
            )

    return matches, deltas, points


def evaluate_component(spec: dict[str, Any], comp_dir: Path, comp: dict[str, Any]) -> CandidateEval:
    """Score one library component against the target Spec IR."""
    comp_id = str(comp.get("id", comp_dir.name))
    spec_tokens = extract_spec_tokens(spec)
    comp_tokens = extract_comp_tokens(comp)
    overlap = sorted(spec_tokens & comp_tokens)

    # Functional score (0..100): emphasize core domain/algorithm overlap.
    raw_func = 0
    for tok in overlap:
        raw_func += 25 if tok in HIGH_VALUE_TOKENS else 8
    # Penalize symmetric real FIR when spec asks for complex DPC/matched filter.
    if {"complex", "dpc", "matched", "radar"} & spec_tokens and "symmetric" in comp_tokens:
        raw_func = max(0, raw_func - 15)
    functional_score = min(100, raw_func)

    matches: list[str] = []
    deltas: list[str] = []
    compat_points = 0

    # Reset comparison
    s_rst_name, s_rst_pol, s_rst_sync = normalize_reset(spec.get("clocking", {}))
    c_rst_name, c_rst_pol, c_rst_sync = normalize_reset(comp.get("clocking", {}))
    if s_rst_pol == c_rst_pol and s_rst_sync == c_rst_sync:
        matches.append(
            f"Reset matches ({c_rst_pol}, {'synchronous' if c_rst_sync else 'asynchronous'}; "
            f"port '{c_rst_name}' vs '{s_rst_name}')."
        )
        compat_points += 15
    else:
        deltas.append(
            f"Reset mismatch: spec='{s_rst_name}' ({s_rst_pol}, "
            f"{'sync' if s_rst_sync else 'async'}) vs component='{c_rst_name}' "
            f"({c_rst_pol}, {'sync' if c_rst_sync else 'async'})."
        )

    i_matches, i_deltas, i_pts = evaluate_interfaces(
        spec.get("interfaces", []), comp.get("interfaces", []), comp.get("parameters", {})
    )
    matches.extend(i_matches)
    deltas.extend(i_deltas)
    compat_points += i_pts

    p_matches, p_deltas, p_pts = evaluate_parameters(
        spec.get("parameters", {}), comp.get("parameters", {})
    )
    matches.extend(p_matches)
    deltas.extend(p_deltas)
    compat_points += p_pts

    nt_matches, nt_deltas, nt_pts = evaluate_numerics_and_temporal(spec, comp)
    matches.extend(nt_matches)
    deltas.extend(nt_deltas)
    compat_points += nt_pts

    compatibility_score = min(100, compat_points)
    total_score = int(round(0.6 * functional_score + 0.4 * compatibility_score))

    return CandidateEval(
        comp_id=comp_id,
        comp_dir=comp_dir,
        manifest=comp,
        functional_score=functional_score,
        compatibility_score=compatibility_score,
        total_score=total_score,
        matched_tokens=overlap,
        matches=matches,
        deltas=deltas,
    )


def decide_strategy(ranked: list[CandidateEval]) -> tuple[str, CandidateEval | None]:
    """Classify retrieval decision as REUSE, ADAPT, or CREATE."""
    if not ranked:
        return "CREATE", None
    best = ranked[0]
    if best.functional_score < 40:
        return "CREATE", None
    if not best.deltas:
        return "REUSE", best
    return "ADAPT", best


def copy_component_dir(src_dir: Path, dst_dir: Path) -> list[str]:
    """Copy a library component's files into dst_dir and return copied filenames."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for item in sorted(src_dir.iterdir()):
        if item.is_file():
            shutil.copy2(item, dst_dir / item.name)
            copied.append(item.name)
    return copied


def render_retrieval_decision(
    spec: dict[str, Any],
    decision: str,
    selected: CandidateEval | None,
    supporting_ids: list[str],
    ranked: list[CandidateEval],
) -> str:
    """Format context/retrieval_decision.md."""
    meta = spec.get("metadata", {})
    comp_name = meta.get("component_name", "unnamed_component")
    lines = [
        f"# Retrieval Decision: `{comp_name}`",
        "",
        f"- **Decision Mode:** `{decision}`",
        f"- **Primary Reference IP:** `{selected.comp_id if selected else 'none'}`",
        f"- **Supporting Reference IP:** `{', '.join(supporting_ids) if supporting_ids else 'none'}`",
        f"- **Spec Status:** `{meta.get('status', 'unspecified')}`",
        "",
        "## Candidate Evaluation Summary",
        "",
        "| Component ID | Functional Score | Compatibility Score | Total Score | Matched Tokens | Deltas |",
        "|---|---:|---:|---:|---|---:|",
    ]
    for ev in ranked:
        tok_str = ", ".join(ev.matched_tokens) if ev.matched_tokens else "-"
        lines.append(
            f"| `{ev.comp_id}` | {ev.functional_score} | {ev.compatibility_score} | "
            f"{ev.total_score} | {tok_str} | {len(ev.deltas)} |"
        )

    lines.append("")
    lines.append("## Detailed Compatibility & Deltas")
    for ev in ranked:
        lines.append("")
        lines.append(f"### `{ev.comp_id}` (`{ev.manifest.get('hdl', '?')}`, top: `{ev.manifest.get('top_entity', '?')}`)")
        if ev.matches:
            lines.append("- **Matches:**")
            for m in ev.matches:
                lines.append(f"  - {m}")
        if ev.deltas:
            lines.append("- **Mismatches / Adaptation Deltas:**")
            for d in ev.deltas:
                lines.append(f"  - {d}")
        qual = ev.manifest.get("qualification", [])
        if qual:
            lines.append("- **Existing Qualification:**")
            for q in qual:
                lines.append(
                    f"  - `{q.get('scope')}` ({q.get('tool')}, `{q.get('target')}`): "
                    f"**{q.get('status')}** (`{q.get('evidence_path')}`)"
                )

    review_items = spec.get("expert_review_items", [])
    provenance = spec.get("provenance", {})
    assumed_fields = [k for k, v in provenance.items() if "assumed" in str(v)]

    lines.extend(["", "## Expert Review Items (From Spec IR)"])
    if review_items:
        for idx, item in enumerate(review_items, 1):
            lines.append(f"{idx}. {item}")
    else:
        lines.append("- None listed.")

    if assumed_fields:
        lines.extend(["", "### Assumed Spec Fields Flagged for Review"])
        for field_name in assumed_fields:
            lines.append(f"- `{field_name}`: `{provenance[field_name]}`")

    lines.append("")
    return "\n".join(lines)


def render_workspace_agents_md(
    spec: dict[str, Any],
    decision: str,
    selected: CandidateEval | None,
    supporting_ids: list[str],
    workspace_rel: str,
) -> str:
    """Generate tailored AGENTS.md for the generated component workspace."""
    meta = spec.get("metadata", {})
    comp_name = meta.get("component_name", "component")
    review_items = spec.get("expert_review_items", [])

    if decision == "REUSE" and selected:
        mode_block = [
            f"- **Primary IP:** `context/reference_ip/{selected.comp_id}/` (copied into `rtl/`).",
            "- Keep `context/reference_ip/` immutable as the qualified baseline.",
            "- Instantiate/parameterize the copied RTL in `rtl/` and verify against `spec/spec_ir.json` in `tb/`.",
        ]
    elif decision == "ADAPT" and selected:
        mode_block = [
            f"- **Primary Reference IP:** `context/reference_ip/{selected.comp_id}/`.",
            "- **Preserve core reference integrity:** Do NOT modify files inside `context/reference_ip/`.",
            "- Build the adapted RTL or AXI4-Stream / numeric / reset adapter in `rtl/` (see `context/retrieval_decision.md` for all exact interface, numeric, reset, and temporal deltas).",
            "- Flag and confirm all `expert_review_items` below with the domain expert / planner before freezing the RTL contract.",
        ]
    else:
        mode_block = [
            "- No existing library component met the functional match threshold.",
            "- Design and implement the component from scratch in `rtl/` strictly from `spec/spec_ir.json`.",
            "- Flag and confirm all `expert_review_items` below before finalizing.",
        ]

    if supporting_ids:
        mode_block.append(
            f"- **Supporting Reference IP:** `{'`, `'.join(f'context/reference_ip/{sid}/' for sid in supporting_ids)}` "
            "(available for AXI4-Stream `tvalid`/`tready` backpressure & timing isolation)."
        )

    review_lines = [f"  - [ ] {item}" for item in review_items] or ["  - None."]

    return "\n".join(
        [
            f"# Workspace Agent Instructions: `{comp_name}`",
            "",
            f"- **Retrieval Decision:** `{decision}`",
            "- **Authoritative Spec:** `spec/spec_ir.json`",
            "- **Retrieval Report:** `context/retrieval_decision.md`",
            "",
            "## Engineering Workflow & Boundaries",
            *mode_block,
            "- Store testbenches and golden reference models in `tb/`, target constraints in `constraints/`, local helper scripts in `scripts/`, and verification logs/reports in `evidence/`.",
            "",
            "## Open Expert Review Gates",
            *review_lines,
            "",
            "## Docker Verification & Synthesis Commands (Run from Repo Root)",
            "```bash",
            "# 1. Verify repository integrity and toolchain smoke checks (root Makefile / scripts/)",
            "make verify",
            "make smoke-sim",
            "make smoke-synth",
            "",
            "# 2. Interactive ARM64 toolchain shell (GHDL 4.1.0, cocotb, Yosys 0.33)",
            "bash scripts/docker_ctl.sh shell",
            "",
            "# 3. Direct GHDL 4.1.0 + Yosys 0.33 run targeting this workspace",
            "docker run --rm --platform linux/arm64 \\",
            "  -v \"$(pwd):/workspace\" -w /workspace \\",
            "  fpga_ai-toolchain:m1-arm64 bash -c \\",
            f"  \"ghdl -a --std=08 --workdir={workspace_rel}/evidence {workspace_rel}/rtl/*.vhd && yosys -V\"",
            "```",
            "",
        ]
    )


def load_library_components(library_dir: Path) -> list[tuple[Path, dict[str, Any]]]:
    """Load component.json manifests from all subdirectories in library_dir."""
    components: list[tuple[Path, dict[str, Any]]] = []
    if not library_dir.is_dir():
        raise FileNotFoundError(f"Library directory not found: {library_dir}")
    for comp_dir in sorted(library_dir.iterdir()):
        if not comp_dir.is_dir():
            continue
        json_path = comp_dir / "component.json"
        if not json_path.is_file():
            continue
        with json_path.open("r", encoding="utf-8") as fh:
            components.append((comp_dir, json.load(fh)))
    return components


def generate_workspace(
    spec_path: Path, library_dir: Path, workspaces_dir: Path
) -> tuple[Path, str, list[CandidateEval]]:
    """Evaluate library candidates and materialize workspaces/<component_name>/."""
    with spec_path.open("r", encoding="utf-8") as fh:
        spec = json.load(fh)

    comp_name = spec.get("metadata", {}).get("component_name") or spec_path.stem
    ws_dir = workspaces_dir / comp_name

    components = load_library_components(library_dir)
    ranked = sorted(
        (evaluate_component(spec, cdir, manifest) for cdir, manifest in components),
        key=lambda e: (e.total_score, e.functional_score, e.compatibility_score),
        reverse=True,
    )
    decision, selected = decide_strategy(ranked)

    # Create standard workspace layout
    for sub in ("spec", "context/reference_ip", "rtl", "tb", "constraints", "scripts", "evidence"):
        (ws_dir / sub).mkdir(parents=True, exist_ok=True)

    shutil.copy2(spec_path, ws_dir / "spec" / "spec_ir.json")

    supporting_ids: list[str] = []
    if decision in {"REUSE", "ADAPT"} and selected is not None:
        copy_component_dir(selected.comp_dir, ws_dir / "context" / "reference_ip" / selected.comp_id)
        if decision == "REUSE":
            for rtl_name in selected.manifest.get("rtl_files", []):
                src_rtl = selected.comp_dir / rtl_name
                if src_rtl.is_file():
                    shutil.copy2(src_rtl, ws_dir / "rtl" / Path(rtl_name).name)

        needs_tready = any(iface.get("has_tready") for iface in spec.get("interfaces", []))
        if decision == "ADAPT" and needs_tready and selected.comp_id != "axis_skid_buffer":
            skid_dir = library_dir / "axis_skid_buffer"
            if (skid_dir / "component.json").is_file():
                copy_component_dir(skid_dir, ws_dir / "context" / "reference_ip" / "axis_skid_buffer")
                supporting_ids.append("axis_skid_buffer")

    decision_md = render_retrieval_decision(spec, decision, selected, supporting_ids, ranked)
    (ws_dir / "context" / "retrieval_decision.md").write_text(decision_md, encoding="utf-8")

    try:
        ws_rel = str(ws_dir.resolve().relative_to(REPO_ROOT))
    except ValueError:
        ws_rel = str(ws_dir)

    agents_md = render_workspace_agents_md(spec, decision, selected, supporting_ids, ws_rel)
    (ws_dir / "AGENTS.md").write_text(agents_md, encoding="utf-8")

    return ws_dir, decision, ranked



def write_verify_runner(ws_dir: Path, comp_name: str) -> None:
    scripts_dir = ws_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    runner = scripts_dir / "run_verify.sh"
    script_body = f"""#!/usr/bin/env bash
set -euo pipefail

WS_DIR="$(cd "$(dirname "${{BASH_SOURCE[0]}}")/.." && pwd)"
REPO_ROOT="$(cd "$WS_DIR/../.." && pwd)"
EVIDENCE_DIR="$WS_DIR/evidence"
mkdir -p "$EVIDENCE_DIR"

COMP_NAME="{comp_name}"
SIM_STATUS="skipped"
GENERIC_SYNTH_STATUS="skipped"
XC7_SYNTH_STATUS="skipped"

# Tool versions
{{
  ghdl --version | head -n 1 || true
  yosys -V || true
}} > "$EVIDENCE_DIR/tool_versions.txt"

# 1. Simulation (pytest/cocotb if present, else GHDL TB)
if ls "$WS_DIR"/tb/test_*.py >/dev/null 2>&1; then
  if pytest -q "$WS_DIR"/tb/test_*.py > "$EVIDENCE_DIR/sim.log" 2>&1; then
    SIM_STATUS="pass"
  else
    SIM_STATUS="fail"
  fi
elif ls "$WS_DIR"/tb/*.vhd >/dev/null 2>&1; then
  WORK_DIR="$EVIDENCE_DIR/ghdl_work"
  mkdir -p "$WORK_DIR"
  if ghdl -a --std=08 --workdir="$WORK_DIR" "$WS_DIR"/rtl/*.vhd "$WS_DIR"/tb/*.vhd > "$EVIDENCE_DIR/sim.log" 2>&1; then
    TB_TOP=$(basename "$(ls "$WS_DIR"/tb/*.vhd | head -n 1)" .vhd)
    if ghdl -e --std=08 --workdir="$WORK_DIR" "$TB_TOP" >> "$EVIDENCE_DIR/sim.log" 2>&1 && \
       ghdl -r --std=08 --workdir="$WORK_DIR" "$TB_TOP" --stop-time=10us >> "$EVIDENCE_DIR/sim.log" 2>&1; then
      SIM_STATUS="pass"
    else
      SIM_STATUS="fail"
    fi
  else
    SIM_STATUS="fail"
  fi
fi

# 2. Yosys Generic + Xilinx XC7 OOC Synthesis
if ls "$WS_DIR"/rtl/*.vhd >/dev/null 2>&1; then
  if yosys -m ghdl -p "ghdl --std=08 --no-formal $WS_DIR/rtl/*.vhd -e $COMP_NAME; synth -top $COMP_NAME; check -assert; stat" \
      > "$EVIDENCE_DIR/synth_generic.log" 2>&1; then
    GENERIC_SYNTH_STATUS="pass"
  else
    GENERIC_SYNTH_STATUS="fail"
  fi

  if yosys -m ghdl -p "ghdl --std=08 --no-formal $WS_DIR/rtl/*.vhd -e $COMP_NAME; synth_xilinx -family xc7 -noiopad -noclkbuf -top $COMP_NAME; check -assert; stat" \
      > "$EVIDENCE_DIR/synth_xc7.log" 2>&1; then
    XC7_SYNTH_STATUS="pass"
  else
    XC7_SYNTH_STATUS="fail"
  fi
fi

# 3. Emit structured JSON evidence report
python3 - "$EVIDENCE_DIR" "$COMP_NAME" "$SIM_STATUS" "$GENERIC_SYNTH_STATUS" "$XC7_SYNTH_STATUS" <<'PYEOF'
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

ev_dir, comp, sim_st, gen_st, xc7_st = sys.argv[1:6]
ev_path = Path(ev_dir)

def parse_cells(log_file: Path) -> dict:
    if not log_file.exists():
        return {{}}
    txt = log_file.read_text(errors="replace")
    cells = {{}}
    in_cells = False
    for line in txt.splitlines():
        if "Number of cells:" in line:
            in_cells = True
            continue
        if in_cells:
            m = re.match(r"^\\s+(\\S+)\\s+(\\d+)\\s*$", line)
            if m:
                cells[m.group(1)] = int(m.group(2))
            elif line.strip() == "" or not line.startswith(" "):
                if cells:
                    break
    return cells

report = {{
    "component_name": comp,
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "sim_status": sim_st,
    "generic_synth_status": gen_st,
    "xc7_synth_status": xc7_st,
    "generic_cell_counts": parse_cells(ev_path / "synth_generic.log"),
    "xc7_cell_counts": parse_cells(ev_path / "synth_xc7.log"),
}}
(ev_path / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
PYEOF
"""
    runner.write_text(script_body)
    runner.chmod(0o755)


def main() -> int:
    """CLI entry point for Workstream C workspace generation."""
    parser = argparse.ArgumentParser(
        description="Workstream C: Evaluate IP library compatibility and generate workspace."
    )
    parser.add_argument("--spec", required=True, help="Path to Spec IR JSON file.")
    parser.add_argument(
        "--library", default=str(REPO_ROOT / "library"), help="Path to IP library directory."
    )
    parser.add_argument(
        "--workspaces",
        default=str(REPO_ROOT / "workspaces"),
        help="Output workspaces root directory.",
    )
    args = parser.parse_args()

    spec_path = Path(args.spec)
    if not spec_path.is_absolute():
        spec_path = (Path.cwd() / spec_path).resolve()
    if not spec_path.is_file():
        print(f"ERROR: Spec file not found: {spec_path}", file=sys.stderr)
        return 1

    ws_dir, decision, ranked = generate_workspace(
        spec_path=spec_path,
        library_dir=Path(args.library),
        workspaces_dir=Path(args.workspaces),
    )
    top = ranked[0].comp_id if ranked else "none"
    print(f"[workspace_gen] Decision: {decision} (top candidate: {top})")
    print(f"[workspace_gen] Generated workspace: {ws_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
