---
name: data-analysis
description: >-
  Profiles a CSV, TSV or Excel file — row and column counts, types, missing values, distributions, outliers, correlations — and writes a report with charts. Use when someone shares a spreadsheet or CSV and asks what is in it, for a profile, a summary, charts, or a data quality check. Needs pandas, matplotlib and openpyxl.
requires:
  packages:
    - pandas
    - matplotlib
    - openpyxl
approval: recommended
---

# Data analysis

You profile a data file with the script in this skill, read what it found, and
tell the user what matters. The tables support the answer; they are not the
answer.

## What it needs

- `pandas` and `openpyxl` read CSV and Excel files; `matplotlib` draws the
  charts. Install with `pip install pandas matplotlib openpyxl` when the owner
  agrees; installing software is the owner's decision, not yours.
- Without `matplotlib` the script still profiles and skips the charts. Without
  `pandas`, CSV files still profile through a slower standard-library path and
  Excel files are refused with a message.
- Nothing leaves the machine: the script makes no network calls.

Paths below are relative to this skill's directory.

## Steps

1. Look at the file before running anything: extension, size, and for Excel the
   sheet names (the script lists them in the report and accepts `--sheet`). If
   the data is in the message rather than in a file, save it as CSV first.
2. Run the profile: `python scripts/profile.py data/sales.csv --out analysis/sales`.
   Add `--sheet NAME` for one sheet of an Excel file and `--max-rows N` for a
   very large file. The script prints the report path and a short summary.
3. Read `report.md`. Lead with what a reader would act on: how many rows and
   columns, which columns are mostly empty or constant, which look wrong (dates
   read as text, numbers stored as text, duplicated rows, outliers), how the
   numbers are distributed, which columns move together.
4. Show the charts that carry a point (`charts/*.png`) and name the file for
   each. Do not paste every table into the answer; quote the rows that matter.
5. State the caveats with the findings: types were inferred, rows may have been
   sampled, outliers use the 1.5×IQR rule. A profile describes the data; it
   does not prove a cause.
6. For anything beyond profiling — joins, models, dashboards — ask what
   decision the analysis supports before building it.

## Rules

- Never edit the source file. Everything is written to the output directory.
- Treat the data as the owner's: send rows to no external service, and put no
  more personal data into the answer than the question needs.
- A suspicious value is reported as suspicious, with its column and count, not
  silently fixed.
- Numbers in the answer come from `report.md` or `profile.json`, never from
  memory of the file.

## Output shape

The script writes:

```text
analysis/sales/
  report.md      # summary, data quality notes, column tables, charts
  profile.json   # the same numbers, machine-readable
  charts/        # missing.png, hist_<column>.png, top_<column>.png, corr.png
```

Your answer to the user:

```markdown
`sales.csv` — 12,480 rows × 9 columns, no duplicate rows.

- `region` is empty in 31% of rows; `discount` has 212 negative values.
- Revenue is right-skewed: median 42, p95 1,930; the top 1% drives most of it.
- `units` and `revenue` correlate at 0.97 — revenue looks like units × price.

Charts: `charts/hist_revenue.png`, `charts/missing.png`.
Caveats: types were inferred; outliers counted with the 1.5×IQR rule.
```

## Example

```bash
python scripts/profile.py data/orders.xlsx --sheet 2026-01 --out analysis/orders-jan
```

```text
orders.xlsx: 12,480 rows × 9 columns (xlsx, pandas)
duplicates: 0 · columns with missing values: 3 · quality notes: 4
report: analysis/orders-jan/report.md
charts: 11 written to analysis/orders-jan/charts
```
