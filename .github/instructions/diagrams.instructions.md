---
description: "Use when creating or editing Mermaid diagrams for Retriever documentation."
applyTo: "docs/**/*.md,**/*DIAGRAMS.md"
---
# Mermaid Diagram Style

When creating or editing Mermaid diagrams, prefer diagrams that are clean, polished, and easy to scan.

Guidelines:

- Use short, meaningful node and state labels.
- Prefer clear layout direction, usually `direction LR` for flows and state machines.
- Avoid overcrowding nodes with long descriptions.
- Move details into `note` blocks when using state diagrams.
- Use consistent naming and casing across nodes.
- Use concise transition labels such as `Job succeeds`, `TTL elapsed`, or `Download requested`.
- Group related concepts when possible.
- Add tasteful `classDef` styling to distinguish states or categories.
- Use soft, muted colors rather than saturated colors.
- Use consistent stroke colors and avoid visual noise.
- Keep diagrams readable in both light and dark themes when possible.
- Prefer semantic Mermaid diagram types, e.g. `stateDiagram-v2` for state machines and `flowchart` for process flows.
- Avoid Mermaid features that are poorly supported across renderers.
- Do not use overly decorative styling at the cost of clarity.

For state diagrams:

- Keep states visually compact.
- Use notes for relevant implementation details rather than overcrowding state labels.
- Use simple state names like `Pending`, `Ready`, `Failed`, and `Expired`.
- Use terminal states intentionally.
- Make error and expiry paths visually distinct but not alarming.

For a Retriever processing flow, keep the diagram focused on the CLI's actual inputs, processing, and outputs:

```mermaid
flowchart LR
    exports[".txt exports"] --> parse["Parse table of contents"]
    parse --> corpus["Build article corpus"]
    corpus --> outputs["Write article files and indexes"]
    outputs --> annotate["Dehyphenate, tokenize, tag"]
    annotate --> vrt["Write VRT files and vrt_index.csv"]
  