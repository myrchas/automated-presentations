"""
Analyzes a pandas DataFrame and produces a compact text context
that the LLM planner can use to build a meaningful report_plan.
"""

from __future__ import annotations

import io
import json
from typing import Any

import pandas as pd


# Maximum sample rows included verbatim in the context
_SAMPLE_ROWS = 5
# Maximum unique values to list for categorical columns
_MAX_CATEGORIES = 20


def _infer_column_role(series: pd.Series) -> str:
    """Return a high-level role label for a column."""
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    n_unique = series.nunique()
    if n_unique <= 30 or (n_unique / max(len(series), 1)) < 0.05:
        return "categorical"
    return "text"


def _describe_numeric(series: pd.Series) -> dict[str, Any]:
    desc = series.describe()
    return {
        "min": round(float(desc["min"]), 4),
        "max": round(float(desc["max"]), 4),
        "mean": round(float(desc["mean"]), 4),
        "median": round(float(series.median()), 4),
        "std": round(float(desc["std"]), 4),
        "null_count": int(series.isna().sum()),
    }


def _describe_categorical(series: pd.Series) -> dict[str, Any]:
    vc = series.value_counts()
    top = vc.head(_MAX_CATEGORIES).to_dict()
    return {
        "n_unique": int(series.nunique()),
        "top_values": {str(k): int(v) for k, v in top.items()},
        "null_count": int(series.isna().sum()),
    }


def _describe_datetime(series: pd.Series) -> dict[str, Any]:
    non_null = series.dropna()
    return {
        "min": str(non_null.min()) if len(non_null) else None,
        "max": str(non_null.max()) if len(non_null) else None,
        "null_count": int(series.isna().sum()),
    }


def analyze(df: pd.DataFrame, filename: str = "data.csv") -> str:
    """
    Return a structured text summary of *df* suitable for inclusion in an LLM prompt.
    """
    n_rows, n_cols = df.shape

    columns_info: list[dict[str, Any]] = []
    for col in df.columns:
        series = df[col]
        role = _infer_column_role(series)
        col_entry: dict[str, Any] = {"name": col, "role": role, "dtype": str(series.dtype)}

        if role == "numeric":
            col_entry["stats"] = _describe_numeric(series)
        elif role == "categorical":
            col_entry["stats"] = _describe_categorical(series)
        elif role == "datetime":
            col_entry["stats"] = _describe_datetime(series)
        else:
            col_entry["stats"] = {"null_count": int(series.isna().sum())}

        columns_info.append(col_entry)

    # Sample rows as a small markdown table
    sample = df.head(_SAMPLE_ROWS).to_markdown(index=False)

    # Pair-wise numeric correlations (if ≥ 2 numeric columns)
    numeric_cols = [c["name"] for c in columns_info if c["role"] == "numeric"]
    correlation_hint = ""
    if len(numeric_cols) >= 2:
        corr = df[numeric_cols].corr().round(2)
        # Keep only high correlations (|r| >= 0.5, excluding diagonal)
        pairs = []
        cols = corr.columns.tolist()
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                r = corr.iloc[i, j]
                if abs(r) >= 0.5:
                    pairs.append(f"{cols[i]} ↔ {cols[j]}: r={r}")
        if pairs:
            correlation_hint = "Notable correlations:\n" + "\n".join(pairs)

    context = f"""## Dataset: {filename}
- Rows: {n_rows:,}
- Columns: {n_cols}

### Column Profiles
{json.dumps(columns_info, indent=2)}

### Sample Rows (first {_SAMPLE_ROWS})
{sample}
{("### " + correlation_hint) if correlation_hint else ""}
""".strip()

    return context


def load_csv(content: bytes, filename: str = "data.csv") -> pd.DataFrame:
    """Parse CSV bytes, auto-detect datetime columns."""
    df = pd.read_csv(io.BytesIO(content))
    # Try to parse object columns that look like dates
    for col in df.select_dtypes(include="object").columns:
        try:
            parsed = pd.to_datetime(df[col], infer_datetime_format=True)
            if parsed.notna().mean() > 0.8:
                df[col] = parsed
        except Exception:
            pass
    return df
