"""One table of headline numbers, each with a 95% confidence interval and the method behind it.

Writes eval/headline_results.json and docs/RESULTS.md. Run with `python3 -I run.py results`.

Interval methods:
  wilson         Wilson score interval for a proportion of independent items (labelled samples).
  day-block      Bootstrap that resamples whole days. Alerts on the same day share traffic, weather
                 and vessel pairs, so treating them as independent understates the uncertainty.
                 Needs data/derived/ (local only); without it the row falls back to the stored value.
  bootstrap      As stored by ledger_summary.py: percentile bootstrap over closed availabilities
                 (one per contract, so the resampled units are independent).

Rows are reported as they come out; a CI that crosses a target is shown, not hidden.
"""
import json
import os

import numpy as np

from .evaluate import wilson
from .snapshot import ROOT

EVAL = os.path.join(ROOT, "eval")
DERIVED = os.path.join(ROOT, "data", "derived")
N_BOOT = 200
SEED = 2026


def _load(name):
    return json.load(open(os.path.join(EVAL, name)))


def _row(area, metric, value, ci, n, method, note=""):
    return {"area": area, "metric": metric, "value": value,
            "ci95": None if ci is None else [round(float(ci[0]), 3), round(float(ci[1]), 3)],
            "n": n, "method": method, "note": note}


def day_block_proportion(day, y, n_boot=N_BOOT, seed=SEED):
    """Proportion of y == 1 with a bootstrap over days. Returns (estimate, (lo, hi), n_days)."""
    import pandas as pd
    g = pd.DataFrame({"day": day, "y": y}).groupby("day").y.agg(["sum", "count"])
    k, n = g["sum"].to_numpy(float), g["count"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (n_boot, len(g)))
    boots = k[idx].sum(1) / n[idx].sum(1)
    return k.sum() / n.sum(), tuple(np.percentile(boots, [2.5, 97.5])), len(g)


def entity_resolution_rows():
    rows = []
    r = _load("results.json")
    h = r["hull_sample_2027.csv"]
    rows.append(_row("Entity resolution", "Hull extraction precision (held-out 2027 sample)", h["precision"],
                     wilson(h["tp"], h["tp"] + h["fp"]), h["tp"] + h["fp"], "wilson",
                     "Target was >= 0.95; the CI lower bound (0.87) is below it, so the sample is too small to confirm the target."))
    rows.append(_row("Entity resolution", "Hull extraction recall (held-out 2027 sample)", h["recall"],
                     wilson(h["tp"], h["tp"] + h["fn"]), h["tp"] + h["fn"], "wilson"))
    p = _load("psix_match_results.json")
    rows.append(_row("Entity resolution", "AIS -> Coast Guard match precision (3 review samples)", p["precision"],
                     wilson(p["correct"], p["n"]), p["n"], "wilson",
                     "Reviewer checked the same fields the rule uses (name, IMO, call sign), so this tests the rule's "
                     "implementation more than true identity."))
    rows.append(_row("Entity resolution", "AIS -> Coast Guard match recall (auto-merged / all vessels)",
                     p["recall_same_as"], wilson(p["same_as"], p["vessels"]), p["vessels"], "wilson",
                     f"U.S.-flag recall {p['recall_us']}, foreign {p['recall_foreign']}."))
    b = _load("bridge_results.json")["outcomes"]
    n_art = sum(b.values())
    rows.append(_row("Entity resolution", "Navy hulls linked to AIS (infobox IMO/MMSI)", b["linked"], None, n_art,
                     "count", f"{b['linked']} of {n_art} hull articles; 0 conflicts. {b['not_in_ais']} have IDs not in "
                     "the commercial AIS set."))
    return rows


def encounter_rows():
    import pandas as pd
    rows = []
    for year in (2024, 2025):
        res = _load(f"encounter_results_{year}.json")
        path = os.path.join(DERIVED, f"encounters_{year}.csv")
        if os.path.exists(path):
            df = pd.read_csv(path, usecols=["day", "service", "realized"])
            df = df[df.service == 0]
            est, ci, n_days = day_block_proportion(df.day.values, df.realized.values)
            rows.append(_row("Encounters", f"Straight-line alert precision, all traffic alerts ({year})",
                             round(float(est), 3), ci, int(len(df)), "day-block",
                             f"Includes pairs already within 0.25 nm at the first alert; {n_days} days resampled."))
        else:
            rows.append(_row("Encounters", f"Straight-line alert precision, all traffic alerts ({year})",
                             res["alert_precision_traffic"], None, res["n_traffic_alerts"], "point only",
                             "data/derived/ not present; run locally for the day-block CI."))
        v = _load(f"encounter_validation_{year}.json")
        agree = round(v["label_agreement"] * v["n_comparable"])
        rows.append(_row("Encounters", f"Label agreement with report-time recomputation ({year})", v["label_agreement"],
                         wilson(agree, v["n_comparable"]), v["n_comparable"], "wilson",
                         "Measures sensitivity to the 1-minute grid, not independent ground truth."))
    return rows


def independent_rows():
    """Checks that do not reuse the fields the match rules use (added 2026-11-30)."""
    rows = []
    p = os.path.join(EVAL, "field_check_results.json")
    if os.path.exists(p):
        f = _load("field_check_results.json")
        n = f["matches_checked"]
        k = f["matches_consistent_or_explained"]
        rows.append(_row("Independent checks", "AIS -> Coast Guard matches with no unexplained disagreement on flag, type or length",
                         round(k / n, 3), wilson(k, n), n, "wilson",
                         f"Fields no match rule uses. {f['disagreements_unexplained']} unexplained disagreements are listed in "
                         "eval/field_check_disagreements.csv for review; known conventions (re-flagging, charter boats, "
                         "tug-plus-barge length) are counted as explained."))
        for key, label in (("flag", "flag (radio-ID country vs Coast Guard country)"),
                           ("ship_type", "ship type (broadcast vs Coast Guard)"),
                           ("length", "length (broadcast vs U.S. register)")):
            x = f["fields"][key]
            rows.append(_row("Independent checks", f"Raw agreement on {label}", x["rate"], x["ci95"], x["comparable"],
                             "wilson", "Before explaining known conventions."))
    p = os.path.join(EVAL, "match_review_results.json")
    if os.path.exists(p):
        m = _load("match_review_results.json")
        rows.append(_row("Independent checks", "Fresh blind sample: matches judged the same ship (AI reviewer)",
                         m["confirmed_rate"], m["confirmed_ci95"], m["matches_judged"], "wilson",
                         f"AI labels, not hand labels. Names, call signs, IMO and the rule's decision hidden. "
                         f"{m['matches_cannot_tell']} of {m['matches']} had too little to judge."))
        rows.append(_row("Independent checks", "Deliberately wrong pairs caught by the AI reviewer", m["decoy_catch_rate"],
                         wilson(m["decoys_caught"], m["decoys_judged"]), m["decoys_judged"], "wilson",
                         "Shows whether the reviewer can tell a wrong pair from a right one."))
    import glob as _g
    rounds = sorted(_g.glob(os.path.join(EVAL, "hull_sample_*_results.json")))
    for i, path in enumerate(rounds):
        seed = os.path.basename(path).split("_")[2]
        h = json.load(open(path))
        pr, rc = h["precision_all_predictions"], h["recall_random_half"]
        stage = "found the first errors" if i == 0 else f"re-test after round {i} fixes"
        rows.append(_row("Independent checks", f"Hull extraction precision, blind sample {seed} ({stage}; AI-labelled)",
                         pr["precision"], pr["precision_ci95"], pr["tp"] + pr["fp"], "wilson",
                         "200 contracts never checked before; rule output hidden from the labeller. Target >= 0.95: "
                         + ("CI lower bound clears it." if pr["precision_ci95"][0] >= 0.95 else "not confirmed by the CI.")))
        rows.append(_row("Independent checks", f"Hull extraction recall, random half of blind sample {seed} (AI-labelled)",
                         rc["recall"], rc["recall_ci95"], rc["tp"] + rc["fn"], "wilson", ""))
    # Pooled over the last four fresh samples: each scored with the rules as they stood when it was drawn,
    # on contracts never checked before. Recall is skewed low in later rounds (see note).
    last = rounds[-4:]
    if len(last) == 4:
        tp = fp = rtp = rfn = 0
        for path in last:
            h = json.load(open(path))
            tp += h["precision_all_predictions"]["tp"]; fp += h["precision_all_predictions"]["fp"]
            rtp += h["recall_random_half"]["tp"]; rfn += h["recall_random_half"]["fn"]
        seeds = ", ".join(os.path.basename(x).split("_")[2] for x in last)
        rows.append(_row("Independent checks", f"Hull extraction precision, pooled over the last four blind samples ({seeds})",
                         round(tp / (tp + fp), 3), wilson(tp, tp + fp), tp + fp, "wilson",
                         "Each sample scored with the rules as they stood when it was drawn, on contracts never checked "
                         "before; AI labels with visible adjudications. Target >= 0.95: "
                         + ("CI lower bound clears it." if wilson(tp, tp + fp)[0] >= 0.95 else "not confirmed by the CI.")))
        rows.append(_row("Independent checks", "Hull extraction recall, pooled random halves of the same samples",
                         round(rtp / (rtp + rfn), 3), wilson(rtp, rtp + rfn), rtp + rfn, "wilson",
                         "Later samples draw from a pool depleted of contracts with predicted hulls, so this is likely low."))
    return rows


def ledger_rows():
    rows = []
    led = _load("ledger_results.json")
    c, f = led["closed"], led["ledger_funnel"]
    rows.append(_row("Repair cost ledger", "Repair availabilities tied to one hull (closed)", c["n_closed"], None,
                     None, "count", f"{led['censoring']['open_availabilities']['n']} more are still open and excluded "
                     "(their growth so far is a lower bound)."))
    rows.append(_row("Repair cost ledger", "Median growth beyond base + options (closed availabilities)",
                     c["median_growth"], c["median_growth_ci95"], c["n_closed"], "bootstrap",
                     "Descriptive only. Growth is in obligations, not costs."))
    rows.append(_row("Repair cost ledger", "Share of closed availabilities that grew at all", c["share_grew"],
                     wilson(round(c["share_grew"] * c["n_closed"]), c["n_closed"]), c["n_closed"], "wilson", ""))
    return rows


def build_table():
    return entity_resolution_rows() + independent_rows() + encounter_rows() + ledger_rows()


def _fmt(x):
    if x is None:
        return "–"
    if isinstance(x, float):
        return f"{x:.3f}".rstrip("0").rstrip(".") if abs(x) < 10 else f"{x:,.1f}"
    return f"{x:,}" if isinstance(x, int) else str(x)


def to_markdown(rows):
    lines = ["# Headline results", "",
             "Generated by `python3 -I run.py results` from the files in `eval/` (and `data/derived/` for the "
             "day-block intervals). Do not edit by hand.", "",
             "| Area | Metric | Value | 95% CI | n | CI method | Note |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        ci = "–" if r["ci95"] is None else f"{_fmt(r['ci95'][0])} – {_fmt(r['ci95'][1])}"
        lines.append(f"| {r['area']} | {r['metric']} | {_fmt(r['value'])} | {ci} | {_fmt(r['n'])} | {r['method']} | {r['note']} |")
    lines += ["", "**CI methods.** *wilson*: Wilson score interval on a labelled sample. *day-block*: bootstrap "
              f"({N_BOOT} resamples) over whole days, because alerts on the same day are not independent. "
              "*bootstrap*: percentile bootstrap over closed availabilities (one per contract). "
              "*count* / *point only*: no interval computed.", ""]
    return "\n".join(lines)


def run():
    rows = build_table()
    with open(os.path.join(EVAL, "headline_results.json"), "w") as f:
        json.dump(rows, f, indent=2)
    with open(os.path.join(ROOT, "docs", "RESULTS.md"), "w") as f:
        f.write(to_markdown(rows))
    for r in rows:
        ci = "" if r["ci95"] is None else f"  [{r['ci95'][0]}, {r['ci95'][1]}]"
        print(f"{r['area']:<20} {r['metric'][:70]:<70} {r['value']}{ci}  ({r['method']})")
    return rows
