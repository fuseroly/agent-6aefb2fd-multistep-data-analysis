---
name: multistep-data-analysis
description: >-
  Deterministic multi-stage scientific data analysis with full auditability.
  Covers data import and field alignment, cleaning of missing/duplicate/outlier
  records with a row ledger, statistical tests with assumption checks, figure
  selection consistent with the underlying aggregation, and report generation
  whose numbers are back-filled from computed artifacts and round-trip verified.
  Trigger on requests such as "analyze this dataset", "clean and summarize the
  experiment records", "compare groups / is there a significant difference",
  "correlation between columns", "fit a regression", "make figures and a report
  for group meeting", "query the database and report the fields", or when a case
  JSON plus tabular/SQLite data is provided in /input. Do NOT trigger for pure
  text mining, image processing, or tasks with no tabular/SQLite data involved.
---

# Multistep Scientific Data Analysis Skill

Turn raw research data into a report whose every number can be re-derived from
the data. The skill orchestrates five stages — import, clean, analyze, visualize,
report — in one deterministic pipeline and keeps the full evidence chain:
raw snapshot, per-step rules, row ledger, assumption checks, figure-data mapping,
and round-trip verification of reported numbers.

## Hard rules (apply to every case, no exceptions)

1. Never fabricate data, files, results, or tool states. If something cannot be
   computed, say so in `anomalies` and set an honest `status`.
2. Never modify input files. Work only under `/app/work`; final artifacts go to
   `/app/output`.
3. Never drop or impute rows silently. Every cleaning action is a named rule
   with `before_rows/after_rows/rows_removed` in the ledger.
4. Every number in the report must come from the pipeline's computed `numbers`
   registry — never type a number by hand.
5. Always finish by writing `result.json` with `case_id`, `status`
   (`success|partial|failed`), and every field of the case's original
   output contract. A partial result must identify its limits.
6. Save artifacts early and incrementally; if the budget runs low (fewer than
   10 model requests left), finalize a partial `result.json` immediately.
7. Re-running the pipeline is safe and cheap: it is deterministic (no random
   state), so fix the `plan.json` and rerun rather than editing outputs.
8. Read the actual files. Do not assume content from case labels.

## Phase 0 — Recon (read everything first)

1. Read `/input/task.md` and `/input/case.json` fully.
2. From `case.json`, identify: the task question(s), data file paths (CSV or
   `.db`/`.sqlite`), field dictionary or schema if provided, and any
   `output_contract` object. Also check `/input/environment/resources.yaml` or
   the skill directory for a contract/resource listing when present.
3. Record your findings as a short plan note; do not run anything yet.

## Phase 1 — Write the execution plan

Write `/app/work/plan.json` following this schema (unknown fields are rejected
with a clear error; fix and rerun):

```json
{
  "case_id": "<case id from case.json>",
  "input": {"kind": "file", "file": "/input/data.csv"},
  "clean": [
    {"op": "drop_duplicates", "reason": "exact duplicate experiment rows"},
    {"op": "impute", "columns": ["age"], "strategy": "median",
     "reason": "task asks to fill missing age by group median"},
    {"op": "drop_outlier_iqr", "columns": ["strength"], "mult": 1.5,
     "reason": "remove implausible measurements beyond IQR bounds"}
  ],
  "stats": {
    "group_compare": {"group_col": "species", "value_cols": ["sepal_length"],
                      "alpha": 0.05, "describe": true},
    "correlate": {"columns": ["cement", "age", "strength"], "method": "pearson"},
    "regression": {"y": "strength", "X": ["cement", "age"]}
  },
  "figures": [
    {"kind": "box", "x": "species", "y": "sepal_length",
     "title": "Sepal length by species", "xlabel": "Species",
     "ylabel": "Sepal length (cm)"},
    {"kind": "heatmap", "columns": ["cement", "age", "strength"],
     "corr": "pearson"}
  ],
  "report": {"template": "/skills/weekly-skill/templates/report_template.md",
             "title": "Case analysis report"},
  "output_contract": { },
  "uncertainty": "any caveats you must state"
}
```

For a SQLite case use
`"input": {"kind": "sqlite", "file": "/input/data.db", "query": null, "table": null}`
(set `query` to the specific SQL statement when the task names one, else the
engine reads the first table and records the schema).

Cleaning-rule ops available: `drop_duplicates`, `dropna_subset`,
`drop_outlier_iqr`, `drop_columns`, `impute`, `winsorize`, `astype`,
`rename_columns`. Every rule needs a `reason`. Choose rules from the task and
the audit output, never from habit. When the task does not ask for a specific
handling of missing/duplicate/outlier values, keep them, flag them in the
report, and state the choice.

Statistical choices follow `references/statistics-guide.md`; figure choices
follow `references/figure-guide.md`; failure responses follow
`references/failure-taxonomy.md`.

## Phase 2 — Execute the pipeline

1. Locate the engine: `ls /skills/weekly-skill/scripts/analysis_core.py`
   (if the skill is installed elsewhere, `find /skills -name analysis_core.py`).
2. Copy it next to the plan: `cp /skills/weekly-skill/scripts/analysis_core.py
   /app/work/analysis_core.py`.
3. Run: `python3 /app/work/analysis_core.py /app/work/plan.json
   --outdir /app/work/case_out --baseline 1` (if only an interactive Python
   tool is available: `exec(open('/app/work/analysis_core.py').read())` then
   `run_plan('/app/work/plan.json', '/app/work/case_out', baseline=True)`).
4. The run writes into `case_out/`: `02_audit.json`, `03_cleaned.csv`,
   `03_cleaning_ledger.json`, `03_removed_rows.csv`, `04_statistics.json`,
   `05_figures/*.png`, `05_figure_meta.json`, `06_report.md`,
   `07_quality_checks.json`, `baseline_result.json`, `result.json`, `run.log`.
5. If the run fails, read the error, fix `plan.json`, rerun (max 3 fix cycles;
   log each attempt in the trace as an error step followed by the fix).

## Phase 3 — Verify before delivering

1. Read `07_quality_checks.json`. Investigate every failed check:
   - `row_accounting` failed: a rule dropped rows without ledgering — fix the
     rule list, rerun.
   - `recompute:*` failed: a reported number no longer matches the cleaned
     table — the cleaning rules changed the data; re-check the rule order.
   - `vs_naive_baseline` failed: the baseline crashed; note it as an anomaly.
2. Confirm the report (`06_report.md`) contains no hand-typed numbers (all
   placeholders were replaced by the pipeline).
3. Confirm every figure in `05_figure_meta.json` has `status: ok` and its
   recorded aggregation matches the figure (same columns, same n).
4. If the task requires specific answers (significance, correlation, regression
   quality), verify each answer against `04_statistics.json` and add them to
   `result.json` under `task_answers`.

## Phase 4 — Deliver to /app/output

Copy the final artifacts into `/app/output` (create it if needed):

```
result.json                  (REQUIRED: contract fields + case_id)
06_report.md
03_cleaned.csv
03_cleaning_ledger.json
03_removed_rows.csv
02_audit.json
04_statistics.json
05_figures/*.png
05_figure_meta.json
07_quality_checks.json
run.log
```

Then read `/app/output/result.json` once and check, in this order:

1. `case_id` equals the case id from `case.json`.
2. `status` is honest (`success` only if all checks passed and every task
   question is answered; otherwise `partial`, and the limits are stated).
3. Every field of the case's original output contract is present. If
   `case.json` carries an `output_contract` object, its keys were merged by the
   pipeline; anything still missing must be added now from computed values —
   never invented.

## result.json contract

The pipeline emits this superset; contract fields from the case are merged on
top and must never be dropped:

- `case_id`, `status`, `skill` {name, version}, `started_at`, `finished_at`
- `input`: snapshot metadata — file, sha256, encoding, delimiter, n_rows,
  n_columns, schema (for SQLite), snapshot copy location
- `data_dictionary`: per-column census (type, missing count/pct, unique,
  range, zeros, IQR outlier flags)
- `cleaning`: the rule list plus the executed ledger (before/after rows,
  missing counts, removed rows per rule)
- `statistics`: descriptive per group, test ladder with assumption evidence,
  correlation pairs, regression coefficients and diagnostics
- `figures`: each figure with its data mapping and aggregation
- `report`, `quality` (round-trip checks, naive-baseline comparison),
  `anomalies`, `uncertainty`, `change_records`, `sources`, `numbers`

## Budget and failure guardrails

- The full pipeline needs about 5-10 model requests per case. If fewer than
  10 requests remain: skip new analyses, copy what exists to `/app/output`,
  set `status: "partial"`, and state exactly what is missing.
- On any unrecoverable failure: still write `result.json` with
  `status: "failed"`, the error in `anomalies`, and everything that WAS
  computed. A failed-but-honest result beats a missing one.
- Apply `references/failure-taxonomy.md` for: empty tables, missing columns,
  mixed types, bad encodings, non-SQLite files, query failures, constant
  columns (zero variance), division by zero, and insufficient sample size.

## Supporting files in this skill

- `references/statistics-guide.md` — test selection ladder, assumptions,
  effect sizes, multiplicity, when to refuse inference.
- `references/figure-guide.md` — plot choice by data/answer shape and the
  figure-consistency checklist.
- `references/failure-taxonomy.md` — error table: detect, respond, record.
- `references/stage-guide.md` — per-stage acceptance criteria.
- `templates/report_template.md` — report skeleton; placeholders are filled
  only by the pipeline's computed numbers.
- `templates/result_template.json` — result.json skeleton (superset).
- `scripts/analysis_core.py` — the deterministic engine (Python >= 3.9;
  numpy, pandas, matplotlib required; scipy strongly recommended).
- `examples/minimal-example.md` — a small ILLUSTRATIVE example with expected
  outputs. It is a demonstration of the interface, not a test case answer.

## Minimal example (illustrative only)

Input `plan.json` as in Phase 1 with `case_id: "example-iris"` and input
`/tmp/iris_sample.csv` (24 rows, columns species/sepal_length; the file is a
synthetic sample). Run the engine; a successful run prints
`wrote result.json status=success case=example-iris` and produces the artifact
set listed in Phase 2. Inspect `result.json["statistics"]["group_compare"][0]`
to see the chosen test, its assumption evidence and effect size. This example
is a demonstration only — real cases run on the organizer-provided data.
