"""Load curated YAML component manifests and evaluate compatibility."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import yaml

from .contracts import ComponentSpec


@dataclass(frozen=True, slots=True)
class Candidate:
    manifest_path: Path
    manifest: dict[str, Any]
    reasons: tuple[str, ...]

    @property
    def compatible(self) -> bool:
        return not self.reasons


def load_manifests(library_root: Path) -> list[tuple[Path, dict[str, Any]]]:
    result = []
    for path in sorted(library_root.glob("*/manifest.yaml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError(f"Invalid YAML manifest: {path}")
        result.append((path, document))
    return result


def evaluate(spec: ComponentSpec, path: Path, manifest: dict[str, Any]) -> Candidate:
    reasons: list[str] = []
    if manifest.get("kind") != spec.kind.value:
        reasons.append(f"kind: requested {spec.kind.value}, library {manifest.get('kind')}")
    supported = manifest.get("capabilities", {})
    bounds = supported.get("operand_width", {})
    if not (bounds.get("min", 0) <= spec.operand_width <= bounds.get("max", -1)):
        reasons.append(f"operand_width {spec.operand_width} outside supported range")
    if spec.signed not in supported.get("signed", []):
        reasons.append(f"signed={spec.signed} unsupported")
    if spec.output_mode.value not in supported.get("output_mode", []):
        reasons.append(f"output_mode={spec.output_mode.value} unsupported")
    if spec.overflow not in supported.get("overflow", []):
        reasons.append(f"overflow={spec.overflow} unsupported")
    if spec.reset != supported.get("reset"):
        reasons.append(f"reset={spec.reset} unsupported")
    if spec.interface != supported.get("interface"):
        reasons.append(f"interface={spec.interface} unsupported")
    return Candidate(path, manifest, tuple(reasons))


def search(spec: ComponentSpec, root: Path) -> list[Candidate]:
    return [evaluate(spec, path, manifest) for path, manifest in load_manifests(root)]
