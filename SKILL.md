---
name: pathway-evidence
description: Use to create or edit an editable biological mechanism, signaling, pathway, receptor, intracellular-cascade, or transcription diagram from provided scientific material. Reads /input/case.json and task.md and writes /app/output/result.json, editable SVG, and rendered exports. Not for statistics, generic data charts, slides, or decorative images without biological sources.
---

# Evidence-bound pathway diagram

Read the actual case, task, contract, and original files. Never infer pathway facts from its topic or from memorized biology. Resolve `SKILL_DIR` to this Skill's directory; all commands below process one case.

## Required workflow

1. Run `python3 "$SKILL_DIR/run.py" --case /input/case.json --out /app/output --prepare`. Read `probe.json`, `source_index.json`, `graph.draft.json`, and the originals. The draft recovers explicit relationships only; it is not a finished scientific answer.
2. Create `/app/work/graph.json` using `schema/graph.schema.json`, starting from the draft. Correct every entity kind/name, relation kind/direction, and zone against the originals. Use the four zones, mark true transmembrane proteins, keep genes italic/proteins upright and species prefixes verbatim, and add verbatim evidence locators. Fill `contract_values` for every contract field not mapped automatically. After comparison with the originals, set `_extraction.reviewed=true` if that review flag exists; unresolved facts stay in `uncertainty` or `missing_information`.
3. Run `python3 "$SKILL_DIR/run.py" --case /input/case.json --out /app/output --graph /app/work/graph.json`. If time is short, the same command without `--graph` uses conventional/embedded graphs or the conservative extraction fallback; an unreviewed fallback must remain incomplete.
4. Inspect `figure.png`, editable `figure.svg`, evidence/entity/edge tables, `legend_encoding.json`, `verification.json`, and `result.json`. Fix scientific and layout failures and rerun; never merely change the status.

For a source-preserving edit, set `mode=edit`, retain the existing `base_svg`, describe the post-edit graph, and use `edits` only on actual SVG element IDs. Describe every graph after editing even when the visual change is small.

## Acceptance

- Mirror `case_id` and every `output_contract` key at the root of `result.json`; parse status and case status are separate.
- Use only activate/inhibit/bind/modify/transport edges with existing endpoints. Generate legend and marks from one encoding table, with shape as well as color.
- Membrane-spanning geometry crosses the membrane band. No unsupported relation, quantity, clone of a gene as a protein, or silently normalized label is allowed.
- Evidence quotes must be recoverable at their cited source/page/field; quantitative values must occur in their evidence. Preserve text, layers, and IDs in SVG and export a real nonblank PDF/PNG.
- Dense create-mode graphs wrap automatically at four nodes per row in ordinary zones. Inspect edge routes and label placement; explicit coordinates are escape hatches, not a license to alter source nomenclature or silently move confirmed biology.
- Missing required input means `blocked`; failed validation or export means `incomplete`. Keep valid partial artifacts and the exact reason. Fonts/renderers use only the recorded fallbacks in `METHOD.md`.

See `METHOD.md` for the intermediate representation, source-edit contract, degradation chain, examples, maintenance, and density limits. `examples/` contains only a marked synthetic fixture, never a formal case answer.
