---
name: pathway-evidence
description: Use when asked to create or edit an editable biological mechanism, signaling, pathway, receptor, intracellular-cascade, or transcription diagram from provided scientific material. Reads /input/case.json and task.md, preserves source evidence, and writes /app/output/result.json with editable SVG and rendered exports. Do not use for statistical analysis, generic data charts, slides, or decorative images without biological sources.
---

# Evidence-bound pathway diagrams

Work from the actual case and original sources, never from the topic label or remembered pathway content. Keep gene symbols italic, proteins upright, and species prefixes verbatim. Do not infer an entity, direction, compartment, quantity, or relation that the material does not support.

## Workflow

1. Read `/input/case.json`, `/input/task.md`, and all supplied source/artifact files. Copy every `output_contract` key verbatim; inspect the actual requested edit and export constraints. Resolve `SKILL_DIR` to this loaded Skill's directory.
2. Run `python3 "$SKILL_DIR/run.py" --case /input/case.json --out /app/output --prepare`. This saves `probe.json`, `source_index.json`, `graph.draft.json`, and an honest incomplete `result.json` before detailed work.
3. Review the draft against `/app/output/source_index.json` and the original files. Write `/app/work/graph.json` using `schema/graph.schema.json`. Supply every supported entity and directed edge, all four applicable zones, `legend_encoding`, `contract_values`, uncertainty, and change records. Each scientific claim needs an evidence object with a source locator and verbatim quote; semantic analysis remains the Agent's responsibility.
4. For a source-preserving edit, set `mode="edit"`, retain the supplied `base_svg`, and use explicit `edits` targeting existing SVG element IDs. Never replace an editable source with a raster image. Describe the complete post-edit scientific graph for verification.
5. Run `python3 "$SKILL_DIR/run.py" --case /input/case.json --out /app/output --graph /app/work/graph.json`. If no `--graph` is supplied, `/app/work/graph.json` is detected automatically; a graph already embedded in the case is also accepted.
6. Inspect `figure.png`, `figure.svg`, `entities.json`, `edges.json`, `legend_encoding.json`, `verification.json`, and `result.json`. Correct source- or layout-related failures and rerun. Do not merely change the status.

## Validation

- Root-level `result.json` contains `case_id` and every output-contract key; use `contract_values` for fields whose automatic mapping is uncertain.
- Every node and edge has a unique ID; edge kinds are only `activate`, `inhibit`, `bind`, `modify`, or `transport`, and endpoints exist.
- Transmembrane entities intersect the membrane band; genes are italic and proteins upright; entity classes use shapes as well as color.
- Generate the legend from `legend_encoding.json`; shape, line terminal, dash, color, width, and size must match their declared data fields.
- Every evidence quote is recoverable from the cited source. Missing or contradictory evidence is recorded, not silently repaired.
- SVG text remains editable and layered. PDF/PNG must be real nonblank exports; inspect font substitution, dimensions, and overlap checks.

## Failure modes

| Symptom | Required action |
|---|---|
| Required case field or source is absent | Save `missing_information` and use `case_status=blocked`. |
| Direction, entity identity, or compartment is ambiguous | Preserve the source wording, add `uncertainty`, and omit unsupported claims. |
| A quote cannot be found | Correct the locator/quote against the original source; do not paraphrase it into a quotation. |
| Renderer or font is unavailable | Use the recorded fallback; if preview/export fails, retain valid SVG and mark the case incomplete. |
| Edit target is absent or layout is unreadable | Report the exact limit and do not claim a completed edit. |
| Budget is nearly exhausted | Keep the prepared partial result and valid intermediate files; improve only verified artifacts. |

## Scope and maintenance

The renderer uses deterministic coordinates and a single graph/encoding source so a label or relation can be changed without redrawing unrelated elements. It supports linear, branched, feedback, multi-compartment, quantitative-encoding, and explicit source-SVG edit workflows. Excessively dense or notation-specific diagrams may need manual layout coordinates; disclose that limit rather than hiding collisions. Dependencies, degradation behavior, schemas, examples, and maintenance rules are documented in `METHOD.md`.
