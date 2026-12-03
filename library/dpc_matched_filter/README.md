# dpc_matched_filter

Track 1 EXP001 Digital Pulse Compression (DPC) component copied from
`archive/track1_dpc/experiments/exp001/rtl/` (`dpc_pkg.vhd`, `dpc.vhd`, M2c baseline).

- **Entity:** `dpc` (`dpc.vhd`, package `dpc_pkg.vhd`, VHDL-2008)
- **Generics:** `G_N_RG` (samples per block), `G_P` (pulse length), `G_LANES` (`1 <= G_LANES <= G_N_RG`)
- **Clock & Reset:** `clk`, `rst` (synchronous, active-high)
- **Ports:**
  - Reference pulse input: `ref_valid`, `ref_ready`, `ref_re(31:0)`, `ref_im(31:0)`
  - Range-gate sample input: `in_valid`, `in_ready`, `in_re(31:0)`, `in_im(31:0)`
  - Output: `out_valid`, `out_ready`, `out_re(31:0)`, `out_im(31:0)`, `out_last`
- **Numerics:** Complex IEEE 754 `binary32` via `ieee.float_pkg` (`round_nearest`, 3 guard bits)
- **Docker Qualification Status (`fpga_ai-toolchain:m1-arm64`):**
  - RTL simulation & generic structural synthesis (GHDL 4.1.0 + Yosys 0.33): **PASS** (13/13 sim fixtures, 9/9 generic synth rows; see `archive/track1_dpc/experiments/exp001/VALIDATION_M2C.md`).
  - Xilinx Series 7 mapping (Yosys 0.33 `synth_xilinx -family xc7`, without `share`): **PASS** (8/8 configs up to `(256,64,8)`; no Vivado/timing; see `archive/track1_dpc/experiments/exp001/RESULTS_M4.md`).
  - Generic post-synthesis VHDL netlist simulation (with N1/N2 rewrites): **PARTIAL** (5/6 PASS for `L <= 4`; `(256,64,8)` **BLOCKED** by GHDL-GCC 10 GB VM OOM).
