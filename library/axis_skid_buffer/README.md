# axis_skid_buffer (Mock PoC Component)

Mock AXI4-Stream skid buffer component for Workstream C retrieval and workspace generation tests.

- **HDL:** VHDL-2008 (`axis_skid_buffer.vhd`)
- **Interface:** `s_axis` / `m_axis` (`axi4_stream`, `tvalid`/`tready`/`tdata`/`tlast`)
- **Parameters:** `DATA_WIDTH` (8..64, default 32)
- **Reset:** `rst_n` (active-low, synchronous)
- **Temporal:** `II = 1`, latency = 1 cycle
- **Qualification (mock):** GHDL 4.1.0 simulation PASS, Yosys 0.33 generic synthesis PASS
