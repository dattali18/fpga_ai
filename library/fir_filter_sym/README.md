# fir_filter_sym (Mock PoC Component)

Mock symmetric FIR filter component for Workstream C retrieval and workspace generation tests.

- **HDL:** VHDL-2008 (`fir_filter_sym.vhd`)
- **Interface:** `s_axis` / `m_axis` (`axi4_stream`, `tvalid`/`tready`/`tdata`/`tlast`)
- **Parameters:** `DATA_WIDTH` (8..32, default 16), `NUM_TAPS` (4..128, default 16)
- **Reset:** `rst_n` (active-low, synchronous)
- **Temporal:** `II = 1`
- **Qualification (mock):** GHDL 4.1.0 simulation PASS, Yosys 0.33 generic synthesis PASS
