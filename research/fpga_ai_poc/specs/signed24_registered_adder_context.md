# Signed 24-bit registered adder workspace

## Approved requirements

- Kind: two-operand adder
- Operand width: 24 bits
- Signed arithmetic
- Registered output
- Wraparound overflow, producing a 24-bit result
- `valid_in` / `valid_out` interface
- Synchronous active-high reset (project default)
- Requested clock period: 10 ns

The width, signedness, output mode, name, and kind came from the engineer. Wraparound overflow and the 10 ns clock period were clarified and approved by the engineer. Reset and interface use the explicit project defaults.

## Selected reusable IP

Component `adder_v1` was selected from the local catalog. Deterministic matching reported `compatible: true` with no incompatibility reasons. Its manifest supports 24-bit signed operands, registered operation, wraparound results, synchronous active-high reset, and the valid input/output interface.

## Limitations

- This workspace adapts the existing library IP through generics; do not modify its RTL.
- The 10 ns period is a requested constraint, not a timing guarantee.
- Generation does not establish functional correctness, synthesis success, timing closure, or hardware qualification.

## Verification tasks

- Inspect the generated wrapper and confirm the instantiated generics and port mappings.
- Run RTL simulation with independently generated signed 24-bit vectors, including wraparound boundary cases and valid/reset behavior.
- Synthesize and check timing against the intended FPGA target and 10 ns constraint.
- Record tool availability and results; if a required tool is absent, report the check as blocked rather than passed.
