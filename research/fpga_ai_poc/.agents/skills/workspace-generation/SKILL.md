---
name: workspace-generation
description: Generate a reproducible VHDL workspace from one verified-compatible component.
---

# Workspace generation

1. Write useful project-specific context Markdown containing requirements, selected IP, why it matched, limitations, and validation TODOs.
2. Invoke `uv run fpga-ai generate <spec.json> --component-id adder_v1 --context-file <your-context.md>`.
3. Inspect `output/<component_name>/` structure and generics.
4. Never overwrite workspace automatically; the generator intentionally fails on existing directories.
5. Generated does not mean verified. No timing closure is guaranteed by a requested clock period.
