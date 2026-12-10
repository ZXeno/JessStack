---
name: show-me
description: Show a workflow, structure, or data flow as Mermaid diagrams in a temporary HTML page, in the light or dark theme that the JessStack glossary sets. Use only when the user types /show-me.
disable-model-invocation: true
---

# Show me

Show the topic the user names as one to three Mermaid diagrams in a temporary HTML page. Use the smallest set of diagrams that makes the key point clear.

## Steps

1. Read the material the user names.
2. Write the Mermaid source. Do not write HTML. The script makes the page.
3. Run the script once, with all diagrams on stdin:

```bash
node "<skill-dir>/scripts/render.mjs" --title "Page title" --theme dark <<'MMD'
# Optional heading for diagram 1
sequenceDiagram
    User->>UI: choose command
    UI->>Daemon: send expanded prompt
====
# Optional heading for diagram 2
graph LR
    A[Parse] --> B[Plan] --> C[Run]
MMD
```

4. Tell the user the path that the script prints. Add one sentence for each diagram that says what it shows. Do not repeat the Mermaid source in the reply. Ask the user if they would like to save the file.

## Input format

- A line that contains only `====` separates diagrams.
- A first line that starts with `# ` becomes the heading of that diagram.
- `--theme` takes the value of the `preferred theme` line of the JessStack glossary in CLAUDE.md: `light` or `dark`. If the line is missing or holds another value, pass `dark`.
- `--no-open` writes the file but does not open a browser. Use it in a session that has no display.

## Diagram rules

- `sequenceDiagram` for interaction between components. `graph TD` or `graph LR` for control flow, data flow, and structure. `stateDiagram-v2` for states.
- Short labels. Put a label that contains punctuation in double quotes.
- A maximum of 15 nodes or participants for each diagram. Split a larger diagram.
- Do not set a theme, `themeVariables`, `classDef`, or `style`. The page applies the `light` or `dark` theme from `themes/` at the plugin root.
- To color a node, give it a palette class with `class <id> <name>`. Use a class only when the color carries meaning, and add a `Legend` subgraph that says what each class means.
  - Phase or group: `blue`, `orange`, `purple`, `yellow`, `teal`, `tan`, `pink`.
  - Problem: `breaks` (always fails), `mayBreak` (fails in some cases), `bugPath` (path to a failure), `repeats` (loops forever).
  - Status, for flowcharts: `closed` (done), `open` (not done), `error`, `target` (the goal), `stub` (out of scope), `note`.

## Requirements and errors

The script needs Node 20 or later. It renders each diagram with the Pele copy in `vendor/pele/` at the plugin root and writes a page with inline SVG, no scripts, and no network access.

If Pele cannot render a diagram, the script writes no page, prints the diagram number and the parse error, and exits 1. Fix the Mermaid source and run the script again.
