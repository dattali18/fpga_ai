# FPGA AI PoC v1 — Fixed scope

Goal: engineer describes component in natural language; coding agent compiles requirements into typed Python contract, discovers components semantically, filters compatibility deterministically, then produces an agent-ready VHDL workspace.

A. Requirements compiler: coding agent talks to engineer; explicit defaults are allowed; produces JSON validated to `ComponentSpec`.
B. Reusable component contract: initial VHDL-2008 adder with generics and YAML capability manifest.
C. Small curated component catalogue and semantic discovery by coding agent; Python checks all declared compatibility dimensions.
D. Deterministic workspace structure and RTL instantiation; AI writes context Markdown supplied to generator.

Out of scope: physical optimization and timing closure, new RTL generation, composition, simulation requirement, external IP catalog, semantic vector DB, API client, LLM evaluation benchmarking.

Engineering caveats: clock period is a request constraint, not an RTL-level performance guarantee. Registering a result makes the output available after the sampling edge; no guarantee is made about target-device place-and-route. Reset only affects registered mode; in combinational mode the reset input is present but unused. Generic width and signedness determine arithmetic semantics.
