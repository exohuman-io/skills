#!/usr/bin/env python3
"""Profile a CSV, TSV or Excel file and write a report with charts.

usage: profile.py DATA.(csv|tsv|xlsx|xlsm) [--out DIR] [--sheet NAME]
                    [--max-rows N] [--no-charts]

Writes to the output directory (default: <input dir>/<input name>-profile):
  report.md     the profile as a document: summary, column tables, charts
  profile.json  the same numbers, machine-readable
  charts/       PNG charts (needs matplotlib; skipped otherwise)

The script reads the file locally and makes no network calls. pandas and
openpyxl read Excel files; without pandas, CSV files fall back to the standard
library and Excel files are refused with a message. Without matplotlib the
profile is written and the charts are skipped.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import statistics
import sys
import warnings
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import pandas as pd
except Exception:  # a broken install degrades to the standard-library path
    pd = None  # type: ignore[assignment]

CSV_FORMATS = ("csv", "tsv")
EXCEL_FORMATS = ("xlsx", "xlsm")
MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan", "<na>", "#n/a", "-nan"}
DATE_HINT = re.compile(r"[-/:]")
INT_RE = re.compile(r"^[+-]?\d+$")
NUM_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S%z",
)
HIST_LIMIT = 12          # histograms drawn
TOP_LIMIT = 8            # top-value charts drawn
TOP_MAX_UNIQUES = 50     # a column needs at most this many values for a chart
TABLE_LIMIT = 80         # columns listed in the report tables (json keeps all)
TOP_VALUE_TABLES = 25    # top-value tables written to the report
CORR_THRESHOLD = 0.8
STDLIB_CORR_MAX_CELLS = 10_000_000  # rows x numeric columns squared: pure Python is slow


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def fnum(value: Any) -> Optional[float]:
    """A finite float, or None for None/NaN/inf/unparseable."""
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if (math.isnan(number) or math.isinf(number)) else number


def fmt_int(value: Any) -> str:
    return f"{int(value):,}"


def fmt_num(value: Any) -> str:
    number = fnum(value)
    if number is None:
        return "—"
    magnitude = abs(number)
    if magnitude >= 1e6 or number == int(number):
        return f"{int(number):,}"
    if magnitude >= 1000:
        return f"{number:,.1f}"
    return f"{number:.3g}"


def fmt_pct(part: float, whole: float) -> str:
    return f"{(100.0 * part / whole):.1f}%" if whole else "—"


def fmt_date(value: Any) -> str:
    if value is None:
        return "—"
    if hasattr(value, "hour"):
        if (value.hour, value.minute, value.second) == (0, 0, 0):
            return value.strftime("%Y-%m-%d")
        return value.strftime("%Y-%m-%d %H:%M")
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value)


def fmt_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return fmt_num(value)
    if hasattr(value, "strftime"):
        return fmt_date(value)
    text = str(value).replace("\n", " ").strip()
    return text if len(text) <= 40 else text[:39] + "…"


def quantile(sorted_values: Sequence[float], q: float) -> float:
    position = (len(sorted_values) - 1) * q
    low, high = math.floor(position), math.ceil(position)
    if low == high:
        return sorted_values[low]
    fraction = position - low
    return sorted_values[low] * (1 - fraction) + sorted_values[high] * fraction


def is_missing_token(text: str) -> bool:
    return text.strip().lower() in MISSING_TOKENS


def parse_date(text: str) -> Optional[datetime]:
    cleaned = text.strip()
    if len(cleaned) < 8 or not DATE_HINT.search(cleaned):
        return None
    iso = cleaned[:-1] + "+00:00" if cleaned.endswith("Z") else cleaned
    try:
        return datetime.fromisoformat(iso)
    except ValueError:
        pass
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
    return None


def to_jsonable(value: Any) -> Any:
    """Recursively turn the profile into plain JSON types (NaN -> null)."""
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, float):
        return fnum(value)
    if hasattr(value, "item") and not hasattr(value, "__len__"):  # numpy scalar
        return to_jsonable(value.item())
    if hasattr(value, "strftime"):
        return fmt_date(value)
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    return str(value)


# --------------------------------------------------------------------------
# Profile pieces shared by both engines
# --------------------------------------------------------------------------

def new_column(name: str, rows: int, non_null: int) -> Dict[str, Any]:
    return {
        "name": name,
        "type": "empty",
        "inferred": False,
        "non_null": non_null,
        "missing": rows - non_null,
        "missing_pct": round(100.0 * (rows - non_null) / rows, 1) if rows else 0.0,
        "unique": 0,
        "examples": [],
    }


def numeric_stats(minimum: Any, maximum: Any, mean: Any, median: Any, std: Any,
                  p05: Any, p25: Any, p75: Any, p95: Any,
                  zeros: int, negatives: int, outliers: int) -> Dict[str, Any]:
    return {
        "min": fnum(minimum), "max": fnum(maximum), "mean": fnum(mean),
        "median": fnum(median), "std": fnum(std),
        "p05": fnum(p05), "p25": fnum(p25), "p75": fnum(p75), "p95": fnum(p95),
        "zeros": int(zeros), "negatives": int(negatives), "outliers": int(outliers),
    }


def datetime_range(first: Any, last: Any) -> Dict[str, Any]:
    return {"min": fmt_date(first), "max": fmt_date(last)}


def flagged_correlations(matrix: Dict[str, Any]) -> List[Dict[str, Any]]:
    labels, values = matrix["labels"], matrix["values"]
    out = []
    for i, a in enumerate(labels):
        for j, b in enumerate(labels):
            if j <= i:
                continue
            r = fnum(values[i][j])
            if r is not None and abs(r) >= CORR_THRESHOLD:
                out.append({"a": a, "b": b, "r": round(r, 3)})
    return sorted(out, key=lambda pair: -abs(pair["r"]))


# --------------------------------------------------------------------------
# pandas engine
# --------------------------------------------------------------------------

def read_csv_pandas(path: Path, sep: str, max_rows: int) -> Tuple["pd.DataFrame", bool]:
    label = "TSV" if sep == "\t" else "CSV"
    last_error: Optional[Exception] = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            frame = pd.read_csv(path, sep=sep, encoding=encoding, nrows=max_rows + 1,
                                low_memory=False)
        except UnicodeDecodeError as error:
            last_error = error
        except pd.errors.EmptyDataError:
            raise ValueError(f"the file has no data rows")
        except pd.errors.ParserError as error:
            raise ValueError(f"could not parse the file as {label}: {error}")
        else:
            return frame.iloc[:max_rows], len(frame) > max_rows
    raise ValueError(f"could not decode the file as text: {last_error}")


def try_dates_pandas(text: "pd.Series") -> Tuple["pd.Series", float]:
    if len(text) == 0 or float(text.str.contains(r"[-/:]").mean()) < 0.5:
        return text, 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(text, errors="coerce")
    return parsed, float(parsed.notna().mean())


def pandas_numeric_stats(values: "pd.Series") -> Dict[str, Any]:
    q = values.quantile([0.05, 0.25, 0.5, 0.75, 0.95])
    q25, q75 = float(q[0.25]), float(q[0.75])
    iqr = q75 - q25
    low, high = q25 - 1.5 * iqr, q75 + 1.5 * iqr
    outliers = int(((values < low) | (values > high)).sum()) if iqr > 0 else 0
    return numeric_stats(
        values.min(), values.max(), values.mean(), values.median(),
        values.std(ddof=1) if len(values) > 1 else 0.0,
        q[0.05], q25, q75, q[0.95],
        int((values == 0).sum()), int((values < 0).sum()), outliers,
    )


def profile_column_pandas(series: "pd.Series", rows: int) -> Dict[str, Any]:
    name = str(series.name)
    non_null = int(series.notna().sum())
    prof = new_column(name, rows, non_null)
    if non_null == 0:
        return prof
    filled = series.dropna()
    prof["unique"] = int(filled.nunique())
    prof["examples"] = [fmt_value(v) for v in filled.drop_duplicates().head(3).tolist()]

    types = pd.api.types
    if types.is_bool_dtype(series):
        prof["type"] = "boolean"
        prof["top"] = [[str(k).lower(), int(v)] for k, v in filled.value_counts().head(5).items()]
    elif types.is_numeric_dtype(series):
        prof["type"] = "integer" if types.is_integer_dtype(series) else "float"
        prof["numeric"] = pandas_numeric_stats(filled)
    elif types.is_datetime64_any_dtype(series):
        prof["type"] = "datetime"
        prof["datetime"] = datetime_range(filled.min(), filled.max())
    else:
        text = filled.astype(str)
        parsed, rate = try_dates_pandas(text)
        if rate >= 0.9:
            prof["type"], prof["inferred"] = "datetime", True
            prof["datetime"] = datetime_range(parsed.min(), parsed.max())
        else:
            prof["type"] = "text"
            prof["text"] = pandas_text_stats(text)
            if rate >= 0.5:
                prof["date_like_rate"] = round(rate, 3)
    return prof


def pandas_text_stats(text: "pd.Series") -> Dict[str, Any]:
    lengths = text.str.len()
    numeric_like = float(text.str.fullmatch(NUM_RE).fillna(False).astype(float).mean())
    return {
        "top": [[str(k), int(v)] for k, v in text.value_counts().head(5).items()],
        "max_len": int(lengths.max()),
        "avg_len": round(float(lengths.mean()), 1),
        "numeric_like_rate": round(numeric_like, 3),
    }


def correlation_matrix_pandas(numeric: List["pd.Series"]) -> Optional[Dict[str, Any]]:
    if len(numeric) < 2:
        return None
    corr = pd.concat(numeric, axis=1).corr(method="pearson", min_periods=3)
    labels = [str(s.name) for s in numeric]
    return {"labels": labels,
            "values": [[fnum(corr.iloc[i, j]) for j in range(len(labels))] for i in range(len(labels))]}


def profile_pandas(path: Path, fmt: str, frame: "pd.DataFrame", sampled: bool,
                   sheets: List[str], sheet: Optional[str]) -> Dict[str, Any]:
    rows = len(frame)
    columns = [(str(c), frame[c]) for c in frame.columns]
    prof_columns = [profile_column_pandas(s, rows) for _, s in columns]
    # by profiled type: an all-empty column reads as float (all NaN) and is not a number
    numeric = [s for (_, s), p in zip(columns, prof_columns) if p["type"] in ("integer", "float")]
    matrix = correlation_matrix_pandas(numeric)
    return {
        "file": path.name, "format": fmt, "engine": "pandas",
        "sheet": sheet, "sheets": sheets,
        "rows": rows, "columns": len(columns), "sampled": sampled,
        "duplicate_rows": int(frame.duplicated().sum()) if rows else 0,
        "column_profiles": prof_columns,
        "correlation_matrix": matrix,
        "correlations": flagged_correlations(matrix) if matrix else [],
        "_numeric_values": {str(s.name): [v for v in s.dropna().tolist() if fnum(v) is not None]
                            for s in numeric},
    }


# --------------------------------------------------------------------------
# Standard-library engine (CSV and TSV only)
# --------------------------------------------------------------------------

def read_table_stdlib(path: Path, sep: str, max_rows: int
                      ) -> Tuple[List[str], List[List[str]], bool, int]:
    last_error: Optional[Exception] = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            with open(path, newline="", encoding=encoding) as handle:
                reader = csv.reader(handle, delimiter=sep)
                try:
                    header = next(reader)
                except StopIteration:
                    raise ValueError("the file is empty")
                rows: List[List[str]] = []
                ragged = 0
                for row in reader:
                    if len(rows) > max_rows:
                        break
                    if len(row) != len(header):
                        ragged += 1
                    rows.append(row)
                return header, rows[:max_rows], len(rows) > max_rows, ragged
        except UnicodeDecodeError as error:
            last_error = error
    raise ValueError(f"could not decode the file as text: {last_error}")


def infer_type(values: List[str]) -> Tuple[str, float]:
    count = len(values)
    if count == 0:
        return "empty", 0.0
    ints = floats = bools = dates = 0
    for value in values:
        if INT_RE.match(value):
            ints += 1
            floats += 1
        elif NUM_RE.match(value):
            floats += 1
        if value.lower() in ("true", "false", "yes", "no"):
            bools += 1
        if parse_date(value) is not None:
            dates += 1
    if ints / count >= 0.9:
        return "integer", 0.0
    if floats / count >= 0.9:
        return "float", 0.0
    if bools / count >= 0.9:
        return "boolean", 0.0
    if dates / count >= 0.9:
        return "datetime", 0.0
    return "text", (dates / count if dates / count >= 0.5 else 0.0)


def stdlib_numeric_stats(values: List[float]) -> Dict[str, Any]:
    ordered = sorted(values)
    count = len(ordered)
    q25, q75 = quantile(ordered, 0.25), quantile(ordered, 0.75)
    iqr = q75 - q25
    low, high = q25 - 1.5 * iqr, q75 + 1.5 * iqr
    return numeric_stats(
        ordered[0], ordered[-1], statistics.fmean(ordered), quantile(ordered, 0.5),
        statistics.stdev(ordered) if count > 1 else 0.0,
        quantile(ordered, 0.05), q25, q75, quantile(ordered, 0.95),
        sum(1 for v in values if v == 0), sum(1 for v in values if v < 0),
        sum(1 for v in values if v < low or v > high) if iqr > 0 else 0,
    )


def pearson(xs: Sequence[Optional[float]], ys: Sequence[Optional[float]]) -> Optional[float]:
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None
    mx, my = statistics.fmean(p[0] for p in pairs), statistics.fmean(p[1] for p in pairs)
    sx = math.sqrt(sum((x - mx) ** 2 for x, _ in pairs))
    sy = math.sqrt(sum((y - my) ** 2 for _, y in pairs))
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in pairs) / (sx * sy)


def stdlib_correlation_matrix(typed: Dict[str, List[Optional[float]]], rows: int) -> Optional[Dict[str, Any]]:
    labels = list(typed)
    if len(labels) < 2 or rows * len(labels) ** 2 > STDLIB_CORR_MAX_CELLS:
        return None
    size = len(labels)
    values: List[List[Optional[float]]] = [[None] * size for _ in range(size)]
    for i, a in enumerate(labels):
        values[i][i] = 1.0
        for j in range(i + 1, size):
            r = fnum(pearson(typed[a], typed[labels[j]]))
            values[i][j] = values[j][i] = r
    return {"labels": labels, "values": values}


def profile_stdlib(path: Path, fmt: str, header: List[str], rows: List[List[str]],
                   sampled: bool, ragged: int) -> Dict[str, Any]:
    count = len(rows)
    columns: Dict[str, List[Optional[str]]] = {}
    for index, raw_name in enumerate(header):
        name = str(raw_name).strip() or f"column_{index + 1}"
        while name in columns:
            name += "_"
        # a field equal to a missing token is empty, as pandas would read it
        columns[name] = [None if (index < len(row) and is_missing_token(row[index])) else
                         (row[index].strip() if index < len(row) else None) for row in rows]

    prof_columns: List[Dict[str, Any]] = []
    typed: Dict[str, List[Optional[float]]] = {}
    numeric_names: List[str] = []
    for name, values in columns.items():
        present = [v for v in values if v is not None]
        prof = new_column(name, count, len(present))
        prof_columns.append(prof)
        if not present:
            continue
        kind, date_rate = infer_type(present)
        prof["type"], prof["inferred"] = kind, kind == "datetime"
        counts = Counter(present)
        prof["unique"] = len(counts)
        prof["examples"] = [fmt_value(v) for v in list(counts)[:3]]
        if kind in ("integer", "float"):
            typed[name] = [fnum(float(v)) if v is not None else None for v in values]
            numeric_names.append(name)
            prof["numeric"] = stdlib_numeric_stats([float(v) for v in present])
        elif kind == "boolean":
            prof["top"] = [[k, c] for k, c in counts.most_common(5)]
            typed[name] = [(1.0 if v.lower() in ("true", "yes") else 0.0) if v is not None else None
                           for v in values]
        elif kind == "datetime":
            parsed = sorted(d for d in (parse_date(v) for v in present) if d is not None)
            prof["datetime"] = datetime_range(parsed[0], parsed[-1])
        else:
            lengths = [len(v) for v in present]
            prof["text"] = {
                "top": [[k, c] for k, c in counts.most_common(5)],
                "max_len": max(lengths),
                "avg_len": round(statistics.fmean(lengths), 1),
                "numeric_like_rate": round(sum(1 for v in present if NUM_RE.match(v)) / len(present), 3),
            }
            if date_rate:
                prof["date_like_rate"] = round(date_rate, 3)

    matrix = stdlib_correlation_matrix(typed, count)
    duplicates = sum(c - 1 for c in Counter(tuple(row) for row in rows).values() if c > 1)
    return {
        "file": path.name, "format": fmt, "engine": "stdlib",
        "sheet": None, "sheets": [],
        "rows": count, "columns": len(columns), "sampled": sampled,
        "duplicate_rows": duplicates,
        "ragged_rows": ragged,
        "column_profiles": prof_columns,
        "correlation_matrix": matrix,
        "correlations": flagged_correlations(matrix) if matrix else [],
        "_numeric_values": {name: [v for v in typed[name] if v is not None] for name in numeric_names},
    }


# --------------------------------------------------------------------------
# Charts (matplotlib, when installed)
# --------------------------------------------------------------------------

def import_pyplot():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt, matplotlib
    except Exception:
        return None, None


def chart_missing(plt, columns: List[Dict[str, Any]], path: Path) -> bool:
    items = sorted(((c["name"], c["missing_pct"]) for c in columns if c["missing"] > 0),
                   key=lambda item: item[1])
    if not items:
        return False
    figure, axes = plt.subplots(figsize=(8, max(2.5, 0.35 * len(items))))
    axes.barh([i[0] for i in items], [i[1] for i in items], color="#b45309")
    axes.set_xlabel("Missing values (%)")
    axes.set_title("Missing values per column")
    axes.set_xlim(0, 100)
    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)
    return True


def chart_hist(plt, values: Sequence[float], name: str, path: Path) -> None:
    figure, axes = plt.subplots(figsize=(7, 3.5))
    axes.hist(values, bins=40, color="#1d4ed8")
    axes.set_xlabel(name)
    axes.set_ylabel("Rows")
    axes.set_title(f"Distribution of {name}")
    axes.grid(axis="y", alpha=0.3)
    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)


def chart_top(plt, counts: List[Tuple[str, int]], name: str, path: Path) -> None:
    labels = [str(k)[:30] for k, _ in counts][::-1]
    heights = [v for _, v in counts][::-1]
    figure, axes = plt.subplots(figsize=(7, max(2.5, 0.4 * len(labels))))
    axes.barh(labels, heights, color="#047857")
    axes.set_xlabel("Rows")
    axes.set_title(f"Most common values of {name}")
    axes.grid(axis="x", alpha=0.3)
    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)


def chart_corr(plt, matrix: Dict[str, Any], path: Path) -> None:
    labels, values = matrix["labels"], matrix["values"]
    grid = [[(v if v is not None else 0.0) for v in row] for row in values]
    size = len(labels)
    figure, axes = plt.subplots(figsize=(1.2 * size + 2, 1.2 * size + 1.5))
    image = axes.imshow(grid, cmap="RdBu_r", vmin=-1, vmax=1)
    axes.set_xticks(range(size))
    axes.set_xticklabels(labels, rotation=45, ha="right")
    axes.set_yticks(range(size))
    axes.set_yticklabels(labels)
    for i in range(size):
        for j in range(size):
            if i != j and values[i][j] is not None:
                axes.text(j, i, f"{values[i][j]:.2f}", ha="center", va="center", fontsize=8)
    figure.colorbar(image, ax=axes, shrink=0.8, label="Pearson r")
    axes.set_title("Correlations")
    figure.tight_layout()
    figure.savefig(path, dpi=110)
    plt.close(figure)


def safe_stem(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:60] or "column"


def write_charts(profile: Dict[str, Any], out_dir: Path) -> Tuple[List[str], str]:
    """The charts written and the matplotlib version ('' when it is not installed)."""
    charts: List[str] = []
    plt, matplotlib = import_pyplot()
    if plt is None:
        return charts, ""
    version = getattr(matplotlib, "__version__", "")
    charts_dir = out_dir / "charts"
    charts_dir.mkdir(exist_ok=True)
    columns = profile["column_profiles"]
    numeric_values = profile.get("_numeric_values", {})
    if chart_missing(plt, columns, charts_dir / "missing.png"):
        charts.append("missing.png")
    for col in [c for c in columns if c.get("numeric")][:HIST_LIMIT]:
        name = f"hist_{safe_stem(col['name'])}.png"
        try:
            chart_hist(plt, numeric_values.get(col["name"], []), col["name"], charts_dir / name)
            charts.append(name)
        except Exception:
            continue
    for col in [c for c in columns if c.get("top") and 2 <= c["unique"] <= TOP_MAX_UNIQUES][:TOP_LIMIT]:
        name = f"top_{safe_stem(col['name'])}.png"
        try:
            chart_top(plt, [(k, c) for k, c in col["top"]], col["name"], charts_dir / name)
            charts.append(name)
        except Exception:
            continue
    matrix = profile.get("correlation_matrix")
    if matrix and len(matrix["labels"]) >= 2:
        try:
            chart_corr(plt, matrix, charts_dir / "corr.png")
            charts.append("corr.png")
        except Exception:
            pass
    return charts, version


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------

def quality_notes(profile: Dict[str, Any]) -> List[str]:
    notes = []
    rows = profile["rows"]
    if profile["duplicate_rows"]:
        notes.append(f"{profile['duplicate_rows']:,} duplicate rows "
                     f"({fmt_pct(profile['duplicate_rows'], rows)} of the file).")
    if profile.get("ragged_rows"):
        notes.append(f"{profile['ragged_rows']:,} rows had a different number of fields "
                     "than the header; they were padded or truncated.")
    for col in profile["column_profiles"]:
        name = col["name"]
        if col["type"] == "empty":
            notes.append(f"Column `{name}` is empty.")
        elif col["missing"] and col["missing_pct"] >= 30:
            notes.append(f"Column `{name}` is empty in {col['missing_pct']:.0f}% of rows.")
        if rows and col["unique"] == 1 and col["type"] != "empty":
            example = col["examples"][0] if col["examples"] else ""
            notes.append(f"Column `{name}` has a single value ({example}).")
        if col["type"] == "datetime" and col.get("inferred"):
            notes.append(f"Column `{name}` was read as text and parsed as dates.")
        text = col.get("text")
        if text and text["numeric_like_rate"] >= 0.9:
            notes.append(f"Column `{name}` looks numeric but is read as text "
                         f"({text['numeric_like_rate']:.0%} numeric values).")
        if text and col["unique"] == col["non_null"] and col["non_null"] >= 100 and text["max_len"] >= 4:
            notes.append(f"Column `{name}` has a different value in every row; it may be an identifier.")
        numeric = col.get("numeric")
        if numeric and numeric["outliers"]:
            notes.append(f"Column `{name}` has {numeric['outliers']:,} outliers beyond 1.5×IQR "
                         f"of {col['non_null']:,} values.")
    for pair in profile["correlations"]:
        notes.append(f"Columns `{pair['a']}` and `{pair['b']}` correlate at r = {pair['r']:+.2f}.")
    return notes


def write_report(profile: Dict[str, Any], charts: List[str], out_dir: Path, versions: Dict[str, str]) -> None:
    cols = profile["column_profiles"]
    engine = (f"pandas {versions['pandas']}" if profile["engine"] == "pandas"
              else "standard library (pandas not installed)")
    charts_note = f"matplotlib {versions['matplotlib']}" if versions["matplotlib"] else "none (matplotlib not installed)"
    lines: List[str] = [f"# Profile: {profile['file']}", ""]
    lines += [
        f"- File: {profile['file']} ({profile['format'].upper()}"
        + (f", sheet {profile['sheet']}" if profile["sheet"] else "") + ")",
        f"- Rows: {profile['rows']:,}" + (" (sampled)" if profile["sampled"] else "")
        + f" × Columns: {profile['columns']}",
        f"- Duplicate rows: {profile['duplicate_rows']:,}",
        f"- Engine: {engine}; charts: {charts_note}",
    ]
    if profile.get("engine_note"):
        lines.append(f"- Note: {profile['engine_note']}")
    if profile["sheets"]:
        lines.append("- Sheets: " + ", ".join(f"`{s}`" for s in profile["sheets"]))
    notes = quality_notes(profile)
    lines += ["", "## Data quality notes", ""]
    lines += [f"- {note}" for note in notes] if notes else ["- Nothing suspicious found by the automatic checks."]
    lines += ["", "## Columns", "", "| Column | Type | Missing | Unique | Examples |", "|---|---|---|---|---|"]
    for col in cols[:TABLE_LIMIT]:
        kind = col["type"] + (" (parsed)" if col.get("inferred") and col["type"] == "datetime" else "")
        lines.append(f"| `{col['name']}` | {kind} | {col['missing']:,} ({col['missing_pct']:.0f}%) | "
                     f"{col['unique']:,} | {', '.join(col['examples'])} |")
    if len(cols) > TABLE_LIMIT:
        lines.append(f"| … {len(cols) - TABLE_LIMIT} more columns in profile.json | | | | |")

    numeric = [c for c in cols if c.get("numeric")]
    if numeric:
        lines += ["", "## Numbers", "",
                  "| Column | min | p05 | p25 | median | p75 | p95 | max | mean | std | zeros | <0 | outliers |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for col in numeric[:TABLE_LIMIT]:
            n = col["numeric"]
            cells = [fmt_num(n[k]) for k in ("min", "p05", "p25", "median", "p75", "p95", "max", "mean", "std")]
            lines.append(f"| `{col['name']}` | " + " | ".join(cells)
                         + f" | {n['zeros']:,} | {n['negatives']:,} | {n['outliers']:,} |")

    dates = [c for c in cols if c.get("datetime")]
    if dates:
        lines += ["", "## Dates", "", "| Column | First | Last |", "|---|---|---|"]
        for col in dates[:TABLE_LIMIT]:
            lines.append(f"| `{col['name']}` | {col['datetime']['min']} | {col['datetime']['max']} |")

    tops = [c for c in cols if c.get("top")]
    for col in tops[:TOP_VALUE_TABLES]:
        lines += ["", f"### `{col['name']}` — most common values", "", "| Value | Count | Share |", "|---|---|---|"]
        for value, c in col["top"]:
            lines.append(f"| {fmt_value(value)} | {c:,} | {fmt_pct(c, col['non_null'])} |")

    flagged = profile["correlations"]
    if flagged:
        lines += ["", f"## Correlations (|r| ≥ {CORR_THRESHOLD})", "", "| Column | Column | r |", "|---|---|---|"]
        for pair in flagged:
            lines.append(f"| `{pair['a']}` | `{pair['b']}` | {pair['r']:+.3f} |")

    lines += ["", "## Charts", ""]
    if charts:
        for chart in charts:
            lines += [f"- `charts/{chart}`", "", f"![{os.path.splitext(chart)[0]}](charts/{chart})", ""]
    else:
        lines.append("- No charts were written (matplotlib not installed, or nothing to plot).")
    (out_dir / "report.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Profile a CSV, TSV or Excel file and write a report with charts.")
    parser.add_argument("data", help="the .csv, .tsv, .xlsx or .xlsm file to profile")
    parser.add_argument("--out", help="output directory (default: <input dir>/<input name>-profile)")
    parser.add_argument("--sheet", help="Excel sheet name (default: the first sheet)")
    parser.add_argument("--max-rows", type=int, default=100_000,
                        help="profile at most this many rows (default: 100000)")
    parser.add_argument("--no-charts", action="store_true", help="skip the charts")
    return parser.parse_args(argv)


def load_excel(path: Path, fmt: str, args: argparse.Namespace) -> Dict[str, Any]:
    if pd is None:
        fail("Excel files need pandas and openpyxl: pip install pandas openpyxl")
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        fail("Excel files need openpyxl: pip install openpyxl")
    try:
        book = pd.ExcelFile(str(path), engine="openpyxl")
        sheets = [str(s) for s in book.sheet_names]
        if args.sheet and args.sheet not in sheets:
            fail(f"sheet {args.sheet!r} not found; sheets: {', '.join(sheets)}")
        sheet = args.sheet or sheets[0]
        frame = pd.read_excel(str(path), sheet_name=sheet, engine="openpyxl")
    except Exception as error:  # openpyxl and pandas raise many shapes
        fail(f"could not read {path.name}: {error}")
    sampled = len(frame) > args.max_rows
    if sampled:
        frame = frame.iloc[:args.max_rows]
    return profile_pandas(path, fmt, frame, sampled, sheets, sheet)


def load_csv(path: Path, fmt: str, args: argparse.Namespace) -> Dict[str, Any]:
    sep = "\t" if fmt == "tsv" else ","
    if pd is not None:
        try:
            frame, sampled = read_csv_pandas(path, sep, args.max_rows)
            return profile_pandas(path, fmt, frame, sampled, [], None)
        except ValueError as error:
            # the standard-library reader is more lenient than pandas
            header, rows, sampled, ragged = read_table_stdlib(path, sep, args.max_rows)
            profile = profile_stdlib(path, fmt, header, rows, sampled, ragged)
            profile["engine_note"] = f"pandas could not parse the file ({error}); profiled with the standard library."
            return profile
    header, rows, sampled, ragged = read_table_stdlib(path, sep, args.max_rows)
    return profile_stdlib(path, fmt, header, rows, sampled, ragged)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    path = Path(args.data)
    if not path.is_file():
        fail(f"file not found: {path}")
    fmt = path.suffix.lower().lstrip(".")
    if fmt not in CSV_FORMATS + EXCEL_FORMATS:
        hint = " (save .xls as .xlsx)" if fmt == "xls" else ""
        fail(f"unsupported file type '.{fmt}': expected {', '.join(CSV_FORMATS + EXCEL_FORMATS)}{hint}")
    out_dir = Path(args.out) if args.out else path.with_name(path.stem + "-profile")
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        profile = load_excel(path, fmt, args) if fmt in EXCEL_FORMATS else load_csv(path, fmt, args)
    except ValueError as error:
        fail(f"could not parse {path.name}: {error}")

    versions = {"pandas": getattr(pd, "__version__", "") if pd else "", "matplotlib": ""}
    charts: List[str] = []
    if not args.no_charts:
        charts, versions["matplotlib"] = write_charts(profile, out_dir)
    profile["charts"] = charts
    write_report(profile, charts, out_dir, versions)
    numeric_values = profile.pop("_numeric_values", {})
    with open(out_dir / "profile.json", "w", encoding="utf-8") as handle:
        json.dump(to_jsonable(profile), handle, indent=2, ensure_ascii=False)
    profile["_numeric_values"] = numeric_values

    missing_columns = sum(1 for c in profile["column_profiles"] if c["missing"])
    engine = "pandas" if profile["engine"] == "pandas" else "standard library"
    print(f"{path.name}: {profile['rows']:,} rows × {profile['columns']} columns ({fmt}, {engine})")
    print(f"duplicates: {profile['duplicate_rows']:,} · columns with missing values: {missing_columns} "
          f"· quality notes: {len(quality_notes(profile))}")
    print(f"report: {out_dir / 'report.md'}")
    if charts:
        print(f"charts: {len(charts)} written to {out_dir / 'charts'}")
    elif args.no_charts:
        print("charts: skipped (--no-charts)")
    elif versions["matplotlib"]:
        print("charts: none to plot for this file")
    else:
        print("charts: skipped (matplotlib not installed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
