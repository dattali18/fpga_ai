"""Canonical component requests and exact validation (stdlib only)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from typing import Any, Mapping


class ContractError(ValueError):
    """An invalid or incomplete structured requirement."""


class ArithmeticKind(str, Enum):
    ADDER = "adder"
    MULTIPLIER = "multiplier"
    MAC = "mac"
    ACCUMULATOR = "accumulator"


class OutputMode(str, Enum):
    COMBINATIONAL = "combinational"
    REGISTERED = "registered"


# Requirement vocabulary is intentionally open: a request must not be rejected
# merely because the currently indexed library cannot implement it.
# The supported feature set belongs to each component's YAML manifest.
_SEMANTIC_TOKEN = re.compile(r"^[a-z][a-z0-9_]*$")


def requirement_token(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _SEMANTIC_TOKEN.fullmatch(value):
        raise ContractError(f"{field} must be a lowercase snake_case requirement token")
    return value


@dataclass(frozen=True, slots=True)
class ComponentSpec:
    name: str
    kind: ArithmeticKind
    operand_width: int
    signed: bool
    output_mode: OutputMode
    overflow: str
    clock_period_ns: float | None
    reset: str
    interface: str
    sources: Mapping[str, str]

    @property
    def result_width(self) -> int:
        if self.kind == ArithmeticKind.ADDER:
            if self.overflow == "full":
                return self.operand_width + 1
            if self.overflow in {"wrap", "saturate"}:
                return self.operand_width
            raise ContractError(f"result width is undefined for overflow={self.overflow!r}")
        raise ContractError("result_width is not specified for this component kind")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> ComponentSpec:
        required = {"name", "kind", "operand_width", "signed", "output_mode", "overflow", "clock_period_ns", "reset", "interface", "sources"}
        missing = sorted(required - data.keys())
        extra = sorted(data.keys() - required)
        if missing:
            raise ContractError(f"Missing required fields: {', '.join(missing)}. Ask engineer or use authorized defaults.")
        if extra:
            raise ContractError(f"Unknown fields: {', '.join(extra)}")
        try:
            kind = ArithmeticKind(data["kind"])
            output_mode = OutputMode(data["output_mode"])
        except (ValueError, TypeError) as exc:
            raise ContractError(f"Invalid enum value: {exc}") from exc
        name = data["name"]
        if not isinstance(name, str) or not name.isidentifier() or not name.isascii():
            raise ContractError("name must be an ASCII identifier")
        width = data["operand_width"]
        if type(width) is not int or not 2 <= width <= 256:
            raise ContractError("operand_width must be an integer between 2 and 256")
        if type(data["signed"]) is not bool:
            raise ContractError("signed must be boolean")
        period = data["clock_period_ns"]
        if period is not None and (type(period) not in (int, float) or not 0 < period < 1_000_000):
            raise ContractError("clock_period_ns must be positive or null")
        if output_mode == OutputMode.REGISTERED and period is None:
            raise ContractError("registered mode requires clock_period_ns (explicitly specified or defaulted)")
        overflow = requirement_token(data["overflow"], "overflow")
        reset = requirement_token(data["reset"], "reset")
        interface = requirement_token(data["interface"], "interface")
        sources = data["sources"]
        if not isinstance(sources, dict) or set(sources) != required - {"sources"}:
            raise ContractError("sources must provide provenance for every other field")
        for field, source in sources.items():
            if source not in {"user", "project_default", "clarified"}:
                raise ContractError(f"Invalid provenance for {field}: {source}")
        return cls(name, kind, width, data["signed"], output_mode, overflow, float(period) if period is not None else None, reset, interface, sources)

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "kind": self.kind.value, "operand_width": self.operand_width,
                "signed": self.signed, "output_mode": self.output_mode.value, "overflow": self.overflow,
                "clock_period_ns": self.clock_period_ns, "reset": self.reset, "interface": self.interface,
                "sources": dict(self.sources)}
