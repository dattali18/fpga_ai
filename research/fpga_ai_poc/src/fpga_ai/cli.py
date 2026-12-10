"""CLI tools called by the coding agent; no AI API dependency."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .contracts import ComponentSpec, ContractError
from .generator import generate, GenerationError
from .library import load_manifests, search


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fpga-ai")
    parser.add_argument("--library", type=Path, default=Path("library"))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("catalog", help="Show component capabilities and semantic descriptions")
    for cmd in ("validate", "match", "generate"):
        p = sub.add_parser(cmd)
        p.add_argument("spec", type=Path, help="Canonical JSON specification")
        if cmd == "generate":
            p.add_argument("--output", type=Path, default=Path("output"))
            p.add_argument("--component-id", default=None)
            p.add_argument("--context-file", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        if args.command == "catalog":
            entries = [{"id": m.get("id"), "kind": m.get("kind"), "description": m.get("description"),
                        "tags": m.get("tags", []), "capabilities": m.get("capabilities")}
                       for _, m in load_manifests(args.library)]
            print(json.dumps(entries, indent=2))
            return 0
        data = json.loads(args.spec.read_text(encoding="utf-8"))
        spec = ComponentSpec.from_dict(data)
        if args.command == "validate":
            print(json.dumps({"valid": True, "spec": spec.to_dict()}, indent=2))
            return 0
        candidates = search(spec, args.library)
        if args.command == "match":
            print(json.dumps([{"id": c.manifest.get("id"), "compatible": c.compatible,
                               "reasons": c.reasons} for c in candidates], indent=2))
            return 0 if any(c.compatible for c in candidates) else 2
        compatible = [c for c in candidates if c.compatible and
                      (args.component_id is None or c.manifest.get("id") == args.component_id)]
        if not compatible:
            print(json.dumps({"error": "no compatible component", "candidates": [
                {"id": c.manifest.get("id"), "reasons": c.reasons} for c in candidates]}, indent=2), file=sys.stderr)
            return 2
        if len(compatible) > 1:
            print("Multiple matches; select with --component-id", file=sys.stderr)
            return 2
        path = generate(spec, compatible[0], args.output, args.context_file)
        print(json.dumps({"workspace": str(path), "component": compatible[0].manifest.get("id")}, indent=2))
        return 0
    except (OSError, ValueError, ContractError, GenerationError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
