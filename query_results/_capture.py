"""Capture every demo question's DataFrame as CSV under query_results/.

Run from project root:
    .venv/bin/python query_results/_capture.py

Writes one CSV per query plus a SUMMARY.md with row counts and the run
timestamp. Q3 returns a (po_mix, apac_dos) tuple — both halves are saved.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd

from rai_code.manual import demo_queries

OUT = Path(__file__).parent

QUERIES = [
    ("q1_safety_stock_breaches",  demo_queries.q1_safety_stock_breaches),
    ("q2_single_source_exposure", demo_queries.q2_single_source_exposure),
    ("q3_suzhou_replay",          demo_queries.q3_suzhou_replay),
    ("q4_forecast_bias",          demo_queries.q4_forecast_bias),
    ("q5_lane_co2_top",           demo_queries.q5_lane_co2_top),
    ("q6_dc_closure_candidates",  demo_queries.q6_dc_closure_candidates),
    ("q7_sourcing_lp",            demo_queries.q7_sourcing_lp),
    ("q8_expedite_knapsack",      demo_queries.q8_expedite_knapsack),
    ("q9_bom_exposure",           demo_queries.q9_bom_exposure),
    ("q10_inventory_value_by_region", demo_queries.q10_inventory_value_by_region),
]


def write_df(name: str, obj) -> int | str:
    if isinstance(obj, pd.DataFrame):
        path = OUT / f"{name}.csv"
        obj.to_csv(path, index=False)
        return len(obj)
    # Q7/Q8 also return SolveInfoData — capture as JSON-ish text.
    path = OUT / f"{name}.txt"
    fields = {k: getattr(obj, k) for k in dir(obj) if not k.startswith("_") and not callable(getattr(obj, k))}
    path.write_text("\n".join(f"{k}: {v}" for k, v in fields.items()) + "\n")
    return f"solve_info({len(fields)} fields)"


def main() -> None:
    summary: list[tuple[str, str, int | str]] = []
    for name, fn in QUERIES:
        print(f"running {name} ...", flush=True)
        try:
            result = fn()
            if isinstance(result, tuple):
                rows = ", ".join(str(write_df(f"{name}__{i}", part)) for i, part in enumerate(result))
            else:
                rows = write_df(name, result)
            summary.append((name, "OK", rows))
        except Exception as exc:  # noqa: BLE001
            summary.append((name, f"FAIL: {type(exc).__name__}", str(exc)))

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "# Query results — captured PyRel output",
        "",
        f"Captured: {ts}",
        f"Source: `rai_code/manual/demo_queries.py`",
        "",
        "| Question | Status | Rows |",
        "|---|---|---|",
    ]
    for name, status, rows in summary:
        lines.append(f"| {name} | {status} | {rows} |")
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    print("\n".join(f"  {n}: {s} ({r})" for n, s, r in summary))


if __name__ == "__main__":
    main()
