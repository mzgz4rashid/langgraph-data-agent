"""Tools available to the agent.

Four tools: load_csv, describe_data, run_python, create_plot.
Loaded DataFrames live in the module-level ``DATASETS`` registry so tools can
share data without passing large objects through the LLM context.
"""
import contextlib
import io
import re
from pathlib import Path
from typing import Literal

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from langchain_core.tools import tool  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PLOT_DIR = ROOT / "outputs" / "plots"
DATASETS: dict = {}
MAX_OUT = 3000


def _get(name: str) -> pd.DataFrame:
    if name not in DATASETS:
        raise ValueError(f"No dataset named '{name}' is loaded. Call load_csv first.")
    return DATASETS[name]


@tool
def load_csv(path: str, name: str = "data") -> str:
    """Load a CSV file into memory under a dataset name.

    Args:
        path: Path to the CSV file (relative to the project root or absolute).
        name: Dataset name used by the other tools (default 'data').
    """
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return f"ERROR: file not found: {path}"
    df = pd.read_csv(p)
    for col in df.columns:
        if "date" in col.lower():
            df[col] = pd.to_datetime(df[col], errors="coerce")
    DATASETS[name] = df
    cols = ", ".join(f"{c} ({t})" for c, t in df.dtypes.astype(str).items())
    return f"Loaded '{name}' from {path}: {df.shape[0]} rows x {df.shape[1]} columns.\nColumns: {cols}"


@tool
def describe_data(name: str = "data") -> str:
    """Profile a loaded dataset: shape, missing values, numeric statistics and categories.

    Args:
        name: Dataset name previously loaded with load_csv.
    """
    try:
        df = _get(name)
    except ValueError as e:
        return f"ERROR: {e}"
    lines = [f"Shape: {df.shape[0]} rows x {df.shape[1]} columns",
             f"Missing values: {int(df.isna().sum().sum())}"]
    num = df.select_dtypes("number")
    if not num.empty:
        lines += ["Numeric summary:", num.describe().round(2).T[["mean", "std", "min", "max"]].to_string()]
    for c in df.select_dtypes(exclude=["number", "datetime"]).columns:
        lines.append(f"{c}: {df[c].nunique()} unique -> {', '.join(map(str, df[c].unique()[:6]))}")
    for c in df.select_dtypes("datetime").columns:
        lines.append(f"{c}: {df[c].min().date()} to {df[c].max().date()}")
    return "\n".join(lines)[:MAX_OUT]


_BLOCKED = re.compile(
    r"\b(import|open|exec|eval|compile|input|globals|locals|getattr|setattr|delattr|"
    r"os|sys|subprocess|shutil|builtins)\b|__\w+__|\.(to_csv|to_pickle|to_excel|to_parquet|"
    r"to_hdf|to_sql|read_\w+)\b")
_SAFE_BUILTINS = {k: __builtins__[k] if isinstance(__builtins__, dict) else getattr(__builtins__, k)
                  for k in ["abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int",
                            "isinstance", "len", "list", "map", "max", "min", "print", "range",
                            "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip"]}


@tool
def run_python(code: str, name: str = "data") -> str:
    """Run a short pandas/numpy snippet against a loaded dataset and return what it prints.

    The dataset is available as `df` (a copy), plus `pd` and `np`. Use print() to
    show results. Imports, file access and dunder attributes are blocked.

    Args:
        code: Python code to execute.
        name: Dataset name previously loaded with load_csv.
    """
    try:
        df = _get(name).copy()
    except ValueError as e:
        return f"ERROR: {e}"
    bad = _BLOCKED.search(code)
    if bad:
        return f"ERROR: blocked construct '{bad.group(0)}' in code."
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            exec(code, {"__builtins__": _SAFE_BUILTINS, "df": df, "pd": pd, "np": np}, {})
    except Exception as e:  # return the error so the LLM can self-correct
        return f"ERROR: {type(e).__name__}: {e}"
    return (buf.getvalue().strip() or "(code ran but printed nothing; use print())")[:MAX_OUT]


@tool
def create_plot(kind: Literal["line", "bar", "scatter", "hist", "box"], x: str, y: str = "",
                name: str = "data", group_by: str = "", agg: str = "sum",
                title: str = "", filename: str = "") -> str:
    """Create a matplotlib chart from a loaded dataset and save it as a PNG.

    Args:
        kind: line, bar, scatter, hist or box.
        x: Column for the x-axis (or the histogram column).
        y: Column for the y-axis (not needed for hist).
        name: Dataset name previously loaded with load_csv.
        group_by: Optional column; draws one series/bar-group per value.
        agg: Aggregation for line/bar charts: sum, mean, median, min, max, count.
        title: Chart title.
        filename: Output file name (auto-generated if empty).
    """
    try:
        df = _get(name)
    except ValueError as e:
        return f"ERROR: {e}"
    if agg not in {"sum", "mean", "median", "min", "max", "count"}:
        return f"ERROR: unsupported agg '{agg}'."
    cols = [c for c in (x, y, group_by) if c]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        return f"ERROR: unknown column(s) {missing}. Available: {list(df.columns)}"
    fig, ax = plt.subplots(figsize=(8, 4.5))
    note = ""
    try:
        if kind in ("line", "bar"):
            if not y:
                return "ERROR: 'y' is required for line/bar charts."
            if group_by:
                data = df.pivot_table(index=x, columns=group_by, values=y, aggfunc=agg)
                data.plot(kind=kind, ax=ax, **({"marker": "o"} if kind == "line" else {}))
            else:
                data = df.groupby(x)[y].agg(agg)
                data.plot(kind=kind, ax=ax, color="#2b6cb0", **({"marker": "o"} if kind == "line" else {}))
            ax.set_ylabel(f"{agg} of {y}")
            note = f"min={float(np.nanmin(data.values)):.1f}, max={float(np.nanmax(data.values)):.1f}"
        elif kind == "scatter":
            if not y:
                return "ERROR: 'y' is required for scatter charts."
            ax.scatter(df[x], df[y], alpha=0.6, color="#2b6cb0")
            slope, icpt = np.polyfit(df[x], df[y], 1)
            xs = np.linspace(df[x].min(), df[x].max(), 50)
            ax.plot(xs, slope * xs + icpt, color="#c53030", label=f"trend (slope={slope:.2f})")
            ax.legend(); ax.set_xlabel(x); ax.set_ylabel(y)
            note = f"r={df[x].corr(df[y]):.3f}"
        elif kind == "hist":
            ax.hist(df[x].dropna(), bins=20, color="#2b6cb0"); ax.set_xlabel(x)
        else:  # box
            if not y:
                return "ERROR: 'y' is required for box charts."
            df.boxplot(column=y, by=x, ax=ax); plt.suptitle("")
    except Exception as e:
        plt.close(fig)
        return f"ERROR: {type(e).__name__}: {e}"
    ax.set_title(title or f"{kind.title()} chart: {y or x}" + (f" by {x}" if y else ""))
    ax.grid(alpha=0.3); fig.tight_layout()
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    slug = filename or re.sub(r"[^a-z0-9]+", "_", f"{kind}_{y or x}_{group_by or x}".lower()).strip("_") + ".png"
    out = PLOT_DIR / slug
    fig.savefig(out, dpi=150); plt.close(fig)
    return f"Plot saved to outputs/plots/{slug}" + (f" ({note})" if note else "")


TOOLS = [load_csv, describe_data, run_python, create_plot]
