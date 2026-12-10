import json
from pathlib import Path

import pytest

from fpga_ai.contracts import ComponentSpec, ContractError
from fpga_ai.library import search
from fpga_ai.generator import generate, GenerationError

ROOT = Path(__file__).resolve().parents[1]


def example() -> dict:
    return json.loads((ROOT / "examples/signed24_registered_full.json").read_text())


def test_contract() -> None:
    spec = ComponentSpec.from_dict(example())
    assert spec.result_width == 25
    assert spec.operand_width == 24


def test_missing_provenance_rejected() -> None:
    data = example()
    del data["sources"]["overflow"]
    with pytest.raises(ContractError, match="sources"):
        ComponentSpec.from_dict(data)


def test_boolean_width_rejected() -> None:
    data = example()
    data["operand_width"] = True
    with pytest.raises(ContractError, match="operand_width"):
        ComponentSpec.from_dict(data)


def test_required_clock_for_registered() -> None:
    data = example()
    data["clock_period_ns"] = None
    with pytest.raises(ContractError, match="clock_period_ns"):
        ComponentSpec.from_dict(data)


def test_match_and_generate(tmp_path: Path) -> None:
    spec = ComponentSpec.from_dict(example())
    candidates = search(spec, ROOT / "library")
    assert len(candidates) == 1 and candidates[0].compatible
    notes = tmp_path / "notes.md"
    notes.write_text("# Project notes\n24-bit adder; needs future timing validation.\n")
    target = generate(spec, candidates[0], tmp_path / "out", notes)
    assert (target / "rtl/arithmetic_adder.vhd").read_bytes() == (ROOT / "library/adder/rtl/arithmetic_adder.vhd").read_bytes()
    top = (target / "rtl/signed24_registered_adder.vhd").read_text()
    assert "G_WIDTH => 24" in top
    assert "G_SIGNED => true" in top
    assert "G_REGISTERED => true" in top
    assert "G_FULL_PRECISION => true" in top
    assert "G_RESULT_WIDTH => 25" in top
    assert (target / "context/agent_notes.md").read_text() == notes.read_text()
    with pytest.raises(GenerationError, match="overwrite"):
        generate(spec, candidates[0], tmp_path / "out")


@pytest.mark.parametrize("signed,mode,overflow", [
    (True, "registered", "full"), (False, "combinational", "wrap"),
    (True, "combinational", "full"), (False, "registered", "wrap")])
def test_parameter_adaptation(tmp_path: Path, signed: bool, mode: str, overflow: str) -> None:
    data = example()
    data.update(name=f"case_{mode}_{overflow}_{int(signed)}", signed=signed, output_mode=mode, overflow=overflow)
    if mode == "combinational":
        data["clock_period_ns"] = None
    spec = ComponentSpec.from_dict(data)
    candidate = search(spec, ROOT / "library")[0]
    assert candidate.compatible
    target = generate(spec, candidate, tmp_path / "out")
    selection = json.loads((target / "selection.json").read_text())
    assert selection["generics"]["G_RESULT_WIDTH"] == (25 if overflow == "full" else 24)
    assert selection["generics"]["G_REGISTERED"] == (mode == "registered")


def test_no_compatible_component() -> None:
    data = example()
    data["kind"] = "multiplier"
    spec = ComponentSpec.from_dict(data)
    candidates = search(spec, ROOT / "library")
    assert len(candidates) == 1
    assert not candidates[0].compatible
    assert any("kind" in reason for reason in candidates[0].reasons)


def test_unsupported_interface_reaches_matching() -> None:
    data = example()
    data["interface"] = "ready_valid"
    spec = ComponentSpec.from_dict(data)
    candidate = search(spec, ROOT / "library")[0]
    assert not candidate.compatible
    assert "interface=ready_valid unsupported" in candidate.reasons


def test_saturating_request_valid_but_incompatible(tmp_path: Path) -> None:
    data = example()
    data["overflow"] = "saturate"
    spec = ComponentSpec.from_dict(data)
    assert spec.to_dict()["overflow"] == "saturate"
    assert spec.result_width == 24
    candidate = search(spec, ROOT / "library")[0]
    assert not candidate.compatible
    assert "overflow=saturate unsupported" in candidate.reasons
    with pytest.raises(GenerationError, match="compatibility"):
        generate(spec, candidate, tmp_path / "out")
    assert not (tmp_path / "out" / spec.name).exists()


def test_unrecognized_semantics_preserved_for_matching() -> None:
    data = example()
    data["overflow"] = "custom_rounding"
    data["reset"] = "async_active_low"
    spec = ComponentSpec.from_dict(data)
    candidate = search(spec, ROOT / "library")[0]
    assert set(candidate.reasons) >= {
        "overflow=custom_rounding unsupported", "reset=async_active_low unsupported"
    }
    with pytest.raises(ContractError, match="result width"):
        _ = spec.result_width


def test_invalid_requirement_token_rejected() -> None:
    data = example()
    data["overflow"] = "arbitrary ; code"
    with pytest.raises(ContractError, match="overflow"):
        ComponentSpec.from_dict(data)
