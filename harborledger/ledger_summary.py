"""Descriptive summary of the availability cost-growth ledger.

Builds the `availability` table (ledger.build_ledger) and describes it. No forecasting: the
earlier early-warning model was removed on 2026-11-28 so the project stays descriptive.

What it reports (closed availabilities only; open ones are censored, their growth is a lower bound):
  * how many availabilities were tied to one hull, and how many are closed
  * median growth beyond base + options, with a 95% bootstrap CI that resamples availabilities
    (each availability is one contract, so rows are independent units)
  * the same by availability type, by firm and by start fiscal year (groups with >= MIN_GROUP)
  * the share of availabilities that grew at all, and dollars of growth by firm

Writes eval/ledger_results.json.
"""
import json
import os

import numpy as np

from . import db, ledger
from .snapshot import ROOT

SEED = 7
N_BOOT = 2000
MIN_GROUP = 8


def censoring_report(con):
    q = lambda s: [dict(r) for r in con.execute(s).fetchall()]
    return {
        "by_start_fy": q("SELECT start_fy, COUNT(*) n, SUM(closed) closed FROM availability GROUP BY start_fy"),
        "open_availabilities": q("SELECT COUNT(*) n, ROUND(AVG(g_exopt),3) mean_growth_so_far "
                                 "FROM availability WHERE closed=0")[0],
        "closed_definition": f"PoP end <= {ledger.CLOSED_BEFORE} (data cut-off {ledger.DATA_CUTOFF} minus 90-day DoD lag)",
        "latest_action_in_data": con.execute("SELECT MAX(action_date) FROM contract_action").fetchone()[0],
        "note": "Recent closed availabilities are biased toward short, quick ones; long FY24-26 "
                "availabilities are still open, so recent-year medians under-represent long jobs.",
    }


def median_ci(values, rng):
    """Median with a 95% percentile-bootstrap interval over the given independent units."""
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return None, None
    boots = np.median(rng.choice(v, size=(N_BOOT, len(v)), replace=True), axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return float(np.median(v)), [round(float(lo), 4), round(float(hi), 4)]


def describe(rows, rng):
    """rows: dicts with g_exopt, avail_type, firm, start_fy, base, options, total (closed only)."""
    g = [r["g_exopt"] for r in rows]
    med, ci = median_ci(g, rng)
    out = {
        "n_closed": len(rows),
        "median_growth": None if med is None else round(med, 4),
        "median_growth_ci95": ci,
        "share_grew": round(float(np.mean([x > 0 for x in g])), 4) if g else None,
        "quantiles": {str(p): round(float(np.quantile(g, p)), 4) for p in (0.1, 0.25, 0.75, 0.9)} if g else {},
    }
    for key in ("avail_type", "firm", "start_fy"):
        groups = {}
        for r in rows:
            groups.setdefault(r[key] if r[key] is not None else "unmapped", []).append(r)
        table = []
        for k, rs in groups.items():
            if len(rs) < MIN_GROUP:
                continue
            m, c = median_ci([r["g_exopt"] for r in rs], rng)
            growth_dollars = sum(r["total"] - r["base"] - r["options"] for r in rs)
            table.append({key: k, "n": len(rs), "median_growth": round(m, 4), "median_growth_ci95": c,
                          "growth_dollars": round(growth_dollars)})
        out["by_" + key] = sorted(table, key=lambda t: str(t[key]))
    return out


def run():
    con = db.connect()
    funnel = ledger.build_ledger(con)
    rows = [dict(r) for r in con.execute(
        "SELECT avail_type, firm, start_fy, base, options, total, g_exopt FROM availability "
        "WHERE closed=1 AND g_exopt IS NOT NULL")]
    rng = np.random.default_rng(SEED)
    results = {"ledger_funnel": funnel, "censoring": censoring_report(con),
               "ci_method": f"percentile bootstrap, {N_BOOT} resamples of closed availabilities, seed {SEED}",
               "min_group": MIN_GROUP, "closed": describe(rows, rng)}
    out = os.path.join(ROOT, "eval", "ledger_results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2, default=str)
    c = results["closed"]
    print(json.dumps(funnel))
    print(f"closed={c['n_closed']} median growth={c['median_growth']} CI95={c['median_growth_ci95']} "
          f"share grew={c['share_grew']}")
    print("wrote", out)
    return results
