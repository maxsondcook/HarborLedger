"""Independent checks of the AIS -> Coast Guard matches and the contract -> hull extraction
(added 2026-11-30 after SMART reviewer feedback that the earlier checks were not independent).

A. field_check(): every accepted AIS -> PSIX match is compared on fields the match rules never use.
   The rules use call sign, IMO and name only. This compares:
     * flag: the country coded in the MMSI's first three digits (ITU Maritime Identification
       Digits) against the PSIX record's country;
     * ship type: the AIS broadcast type against the PSIX service type;
     * length: the AIS broadcast length (metres, median over sampled days) against the federal
       register's length (feet; U.S. vessels only). Registered length is usually shorter than
       length overall, so agreement is a ratio AIS/register between 0.80 and 1.35.
   A field that is missing on either side, or a code not in the tables below, is "not comparable",
   never counted as agreement. Disagreements are written out for review, not hidden.

B. write_match_review(): a fresh random sample of accepted matches, not in earlier review samples,
   mixed with deliberately wrong pairs (decoys), written as a blind sheet that hides names, call
   signs, IMO numbers and the rule's decision. An AI reviewer labels each pair same / different /
   cannot tell from the independent fields; score_match_review() reports agreement and how often
   decoys were caught. The labels are AI labels and are reported as such.

C. write_hull_sample(): a fresh hull-extraction sample of contracts not in earlier samples, half
   drawn from contracts where the rules found a hull (for precision) and half drawn at random from
   all contracts (for recall), written as a blind sheet with the description only. An AI labeller
   reads each description; score_hull_sample() reuses evaluate.hull_test. Rules are not changed.
"""
import csv
import glob
import json
import os
import random

import numpy as np
import pandas as pd

from . import db, hulls
from .evaluate import wilson
from .snapshot import ROOT

EVAL = os.path.join(ROOT, "eval")
DERIVED = os.path.join(ROOT, "data", "derived")
RAW = os.path.join(ROOT, "data", "raw")
LEN_LO, LEN_HI = 0.80, 1.35
FT = 0.3048

# ITU Maritime Identification Digits for the flags common in California traffic. Codes not listed
# are reported as "not comparable" rather than guessed.
MID = {
    **{m: "UNITED STATES" for m in (303, 338, 366, 367, 368, 369)},   # 303 = Alaska
    636: "LIBERIA", 637: "LIBERIA", 538: "MARSHALL ISLANDS",
    **{m: "PANAMA" for m in (351, 352, 353, 354, 355, 356, 357, 370, 371, 372, 373, 374)},
    **{m: "MALTA" for m in (215, 229, 248, 249, 256)},
    **{m: "BAHAMAS" for m in (308, 309, 311)},
    **{m: "SINGAPORE" for m in (563, 564, 565, 566)},
    477: "HONG KONG",
    **{m: "GREECE" for m in (237, 239, 240, 241)},
    **{m: "CYPRUS" for m in (209, 210, 212)},
    **{m: "CHINA" for m in (412, 413, 414)},
    **{m: "NORWAY" for m in (257, 258, 259)},
    **{m: "UNITED KINGDOM" for m in (232, 233, 234, 235)},
    219: "DENMARK", 220: "DENMARK", 431: "JAPAN", 432: "JAPAN", 440: "KOREA", 441: "KOREA",
    **{m: "NETHERLANDS" for m in (244, 245, 246)},
    247: "ITALY", 211: "GERMANY", 218: "GERMANY", 304: "ANTIGUA", 305: "ANTIGUA",
    310: "BERMUDA", 316: "CANADA", 345: "MEXICO", 533: "MALAYSIA", 525: "INDONESIA",
    548: "PHILIPPINES", 416: "TAIWAN", 419: "INDIA",
}


def _country(name):
    n = (name or "").upper().strip()
    for key, aliases in (("HONG KONG", ("HONG KONG",)), ("TAIWAN", ("TAIWAN",)), ("KOREA", ("KOREA",)),
                         ("ANTIGUA", ("ANTIGUA",)), ("CHINA", ("CHINA",)),
                         ("UNITED KINGDOM", ("UNITED KINGDOM", "BRITAIN")), ("UNITED STATES", ("UNITED STATES", "USA"))):
        if any(x in n for x in aliases):
            return key
    return n


def ais_type(t):
    """AIS ship-type code -> broad category (None when the code says nothing useful)."""
    if t is None or pd.isna(t):
        return None
    t = int(t)
    if 70 <= t <= 79:
        return "cargo"
    if 80 <= t <= 89:
        return "tanker"
    if 60 <= t <= 69:
        return "passenger"
    if t == 30:
        return "fishing"
    if t in (31, 32, 52):
        return "tug"
    if t in (36, 37):
        return "pleasure"
    return None


PSIX_TYPE = {
    "Freight Ship": {"cargo"}, "Public Freight": {"cargo"}, "Tank Ship": {"tanker"},
    "Passenger (Inspected)": {"passenger"}, "Passenger (Uninspected)": {"passenger"},
    "Towing Vessel": {"tug"}, "Commercial Fishing Vessel": {"fishing"}, "Fishing Tender": {"fishing", "cargo"},
    "Recreational": {"pleasure"},
}


def _psix_raw():
    out = {}
    for f in glob.glob(os.path.join(RAW, "psix", "*.json")):
        try:
            for r in json.load(open(f)).get("results") or []:
                out.setdefault(str(r.get("VesselId")), r)
        except (ValueError, AttributeError):
            continue
    return out


def ais_lengths(every_nth_day=7):
    """Median broadcast length (m) per MMSI over every n-th AIS day file (cached)."""
    cache = os.path.join(DERIVED, f"ais_length_every{every_nth_day}.csv")
    if os.path.exists(cache):
        return pd.read_csv(cache).set_index("mmsi").length_m
    files = sorted(glob.glob(os.path.join(RAW, "ais_ca", "ais-ca-*.parquet")))[::every_nth_day]
    parts = [pd.read_parquet(f, columns=["mmsi", "length"]).dropna() for f in files]
    d = pd.concat(parts)
    d = d[(d.length > 3) & (d.length < 460)]
    s = d.groupby("mmsi").length.median().rename("length_m")
    s.reset_index().to_csv(cache, index=False)
    return s


def field_check():
    con = db.connect()
    m = pd.read_csv(os.path.join(DERIVED, "psix_matches.csv"))
    m = m[m.rel == "SAME_AS"].copy()
    px = _psix_raw()
    lens = ais_lengths()
    reg = {r["mmsi_node"]: dict(r) for r in con.execute(
        "SELECT mmsi_node, length, service FROM v_vessel_profile WHERE uscg_node IS NOT NULL")}
    rows = []
    for r in m.itertuples():
        p = px.get(str(int(r.psix_id)), {}) if not pd.isna(r.psix_id) else {}
        flag_ais = MID.get(int(str(int(r.mmsi))[:3]))
        flag_px = _country(p.get("CountryLookupName"))
        flag = None if not (flag_ais and flag_px) else flag_ais == flag_px
        a_t, p_t = ais_type(r.vessel_type), PSIX_TYPE.get(r.psix_service)
        typ = None if not (a_t and p_t) else a_t in p_t
        g = reg.get(f"mmsi:{int(r.mmsi)}")
        a_len = lens.get(int(r.mmsi))
        try:
            r_len = float(g["length"]) * FT if g and g["length"] else None
        except ValueError:
            r_len = None
        ratio = a_len / r_len if a_len and r_len else None
        length = None if ratio is None else LEN_LO <= ratio <= LEN_HI
        rows.append({"mmsi": int(r.mmsi), "method": r.method, "imo_agree": bool(r.imo_agree) if not pd.isna(r.imo_agree) else None,
                     "flag_ais": flag_ais, "flag_psix": flag_px or None,
                     "flag_ok": flag, "type_ais": a_t, "type_psix": r.psix_service, "type_ok": typ,
                     "len_ais_m": None if a_len is None else round(float(a_len), 1),
                     "len_register_m": None if r_len is None else round(r_len, 1),
                     "len_ratio": None if ratio is None else round(ratio, 2), "len_ok": length})
    df = pd.DataFrame(rows)

    def rate(col):
        s = df[col].dropna().astype(bool)
        k, n = int(s.sum()), int(len(s))
        return {"agree": k, "comparable": n, "rate": round(k / n, 4) if n else None, "ci95": wilson(k, n)}

    comp = df[["flag_ok", "type_ok", "len_ok"]]
    any_cmp = comp.notna().any(axis=1)
    any_bad = (comp == False).any(axis=1)  # noqa: E712
    res = {
        "matches_checked": int(len(df)),
        "fields": {"flag": rate("flag_ok"), "ship_type": rate("type_ok"), "length": rate("len_ok")},
        "matches_with_any_comparable_field": int(any_cmp.sum()),
        "matches_with_no_disagreement": int((any_cmp & ~any_bad).sum()),
        "matches_with_a_disagreement": int(any_bad.sum()),
        "length_rule": f"AIS length / register length between {LEN_LO} and {LEN_HI}",
        "note": "Fields not used by any match rule. A disagreement can be a data error on either side "
                "(e.g. a wrong AIS type code), not necessarily a wrong match; disagreements are listed for review.",
    }
    # Known data conventions that make a field disagree although the ship is the same. Each is
    # checked from the data, not assumed; anything else stays "unexplained" for review.
    def no(x):
        return x is not None and not pd.isna(x) and not bool(x)

    def why(r):
        out = []
        if no(r.flag_ok):
            if r.flag_ais == "UNITED KINGDOM" and r.flag_psix == "ISLE OF MAN":
                out.append("flag: Isle of Man ships use U.K. radio-ID codes")
            elif r.imo_agree:
                out.append("flag: changed flag (the permanent IMO number agrees)")
        if no(r.type_ok) and r.type_ais == "fishing" and r.type_psix in (
                "Passenger (Inspected)", "Passenger (Uninspected)", "Recreational"):
            out.append("type: sportfishing charter or recreational boat broadcasting 'fishing'")
        if no(r.len_ok) and r.type_psix == "Towing Vessel" and (r.len_ratio or 0) > 2:
            out.append("length: tug broadcasting tug-plus-barge length")
        n_bad = sum(no(x) for x in (r.flag_ok, r.type_ok, r.len_ok))
        return "; ".join(out) if len(out) >= n_bad else ("; ".join(out + ["unexplained"]))

    bad = df[any_bad].copy()
    bad["explanation"] = [why(r) for r in bad.itertuples()]
    unexplained = bad[bad.explanation.str.contains("unexplained")]
    res["disagreements_explained"] = int(len(bad) - len(unexplained))
    res["disagreements_unexplained"] = int(len(unexplained))
    res["explained_by"] = {k: int(v) for k, v in bad.explanation.str.split("; ").explode().value_counts().items()}
    res["matches_consistent_or_explained"] = int(len(df) - len(unexplained))
    res["share_consistent_or_explained"] = round((len(df) - len(unexplained)) / len(df), 4)
    bad.sort_values("explanation", ascending=False).to_csv(os.path.join(EVAL, "field_check_disagreements.csv"), index=False)
    with open(os.path.join(EVAL, "field_check_results.json"), "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
    return res


# ---------------------------------------------------------------- B: blind match review

def _reviewed_mmsi():
    out = set()
    for f in glob.glob(os.path.join(EVAL, "psix_review_sample_*.csv")):
        out |= set(pd.read_csv(f).mmsi.astype(int))
    return out


def _side(r_ais, p, g, lens):
    a_len = lens.get(int(r_ais.mmsi))
    flag = MID.get(int(str(int(r_ais.mmsi))[:3]), "unknown (code not in table)")
    try:
        reg_len = f"{float(g['length']):.0f} ft" if g and g.get("length") else "not available"
    except ValueError:
        reg_len = "not available"
    return {
        "ais_flag_from_radio_id": flag,
        "ais_ship_type": ais_type(r_ais.vessel_type) or f"code {r_ais.vessel_type}",
        "ais_length_m": "not broadcast" if a_len is None else f"{a_len:.0f}",
    }, {
        "cg_country": p.get("CountryLookupName") or "not given",
        "cg_service_type": p.get("ServiceType") or "not given",
        "cg_build_year": p.get("ConstructionCompletedYear") if p.get("ConstructionCompletedYear") not in (None, "0") else "not given",
        "register_length": reg_len,
        "register_service": (g or {}).get("service") or "not available",
    }


def write_match_review(n=100, n_decoys=25, seed=2030):
    con = db.connect()
    m = pd.read_csv(os.path.join(DERIVED, "psix_matches.csv"))
    m = m[(m.rel == "SAME_AS") & ~m.mmsi.astype(int).isin(_reviewed_mmsi())].reset_index(drop=True)
    rng = random.Random(seed)
    idx = rng.sample(range(len(m)), n + n_decoys)
    real, dec = idx[:n], idx[n:]
    px = _psix_raw()
    lens = ais_lengths()
    reg = {r["mmsi_node"]: dict(r) for r in con.execute(
        "SELECT mmsi_node, length, service FROM v_vessel_profile WHERE uscg_node IS NOT NULL")}
    items = []
    for i in real:
        r = m.iloc[i]
        a, c = _side(r, px.get(str(int(r.psix_id)), {}), reg.get(f"mmsi:{int(r.mmsi)}"), lens)
        items.append(({**a, **c}, {"mmsi": int(r.mmsi), "psix_id": int(r.psix_id), "truth": "match"}))
    # decoys: an AIS side paired with a different, randomly chosen Coast Guard record
    others = [i for i in range(len(m)) if i not in set(idx)]
    for i in dec:
        r, o = m.iloc[i], m.iloc[rng.choice(others)]
        a, _ = _side(r, {}, None, lens)
        _, c = _side(o, px.get(str(int(o.psix_id)), {}), reg.get(f"mmsi:{int(o.mmsi)}"), lens)
        items.append(({**a, **c}, {"mmsi": int(r.mmsi), "psix_id": int(o.psix_id), "truth": "decoy"}))
    rng.shuffle(items)
    blind = os.path.join(EVAL, f"matchcheck_{seed}_blind.csv")
    key = os.path.join(EVAL, f"matchcheck_{seed}_key.csv")
    with open(blind, "w", newline="") as fb, open(key, "w", newline="") as fk:
        wb = csv.DictWriter(fb, fieldnames=["item"] + list(items[0][0]) + ["ai_verdict", "ai_reason"])
        wk = csv.DictWriter(fk, fieldnames=["item", "mmsi", "psix_id", "truth"])
        wb.writeheader()
        wk.writeheader()
        for k, (fields, truth) in enumerate(items, 1):
            wb.writerow({"item": k, **fields, "ai_verdict": "", "ai_reason": ""})
            wk.writerow({"item": k, **truth})
    print("wrote", blind, key)
    return blind, key


def score_match_review(labelled, key):
    lab = pd.read_csv(labelled)[["item", "ai_verdict"]]
    k = pd.read_csv(key)
    d = k.merge(lab, on="item")
    d["ai_verdict"] = d.ai_verdict.str.strip().str.lower()
    real, dec = d[d.truth == "match"], d[d.truth == "decoy"]
    judged = real[real.ai_verdict != "cannot tell"]
    same = int((judged.ai_verdict == "same").sum())
    caught = int((dec.ai_verdict == "different").sum())
    dec_judged = dec[dec.ai_verdict != "cannot tell"]
    res = {
        "labeller": "AI reviewer (blind: no names, call signs, IMO numbers or rule decision shown)",
        "sample_file": os.path.relpath(labelled, ROOT),
        "matches": int(len(real)), "decoys": int(len(dec)),
        "matches_judged": int(len(judged)), "matches_cannot_tell": int((real.ai_verdict == "cannot tell").sum()),
        "matches_confirmed_same": same, "matches_flagged_different": int((judged.ai_verdict == "different").sum()),
        "confirmed_rate": round(same / len(judged), 4) if len(judged) else None,
        "confirmed_ci95": wilson(same, len(judged)),
        "decoys_caught": caught, "decoys_judged": int(len(dec_judged)),
        "decoy_catch_rate": round(caught / len(dec_judged), 4) if len(dec_judged) else None,
        "flagged_items": real[real.ai_verdict == "different"][["item", "mmsi", "psix_id"]].to_dict("records"),
    }
    with open(os.path.join(EVAL, "match_review_results.json"), "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
    return res


# ---------------------------------------------------------------- C: larger hull sample

def write_hull_sample(n_pred=100, n_random=100, seed=2029):
    con = db.connect()
    done = set()
    for f in glob.glob(os.path.join(EVAL, "hull_sample_*.csv")):
        if "contract_id" in pd.read_csv(f, nrows=0).columns:
            done |= set(pd.read_csv(f).contract_id)
    rows = [dict(r) for r in con.execute(
        "SELECT contract_id, piid, description FROM contract WHERE description IS NOT NULL AND description <> '' "
        "ORDER BY contract_id") if r["contract_id"] not in done]
    pred = {}
    for r in con.execute("SELECT src, dst, method FROM edge WHERE rel='ABOUT_VESSEL' AND confidence >= ?",
                         (hulls.ASSERT_THRESHOLD,)):
        pred.setdefault(r["src"][len("contract:"):], []).append(f"{r['dst'][5:]}|{r['method']}")
    rng = random.Random(seed)
    with_pred = [r for r in rows if r["contract_id"] in pred]
    p_pick = rng.sample(with_pred, n_pred)
    rest = [r for r in rows if r not in p_pick]
    r_pick = rng.sample(rest, n_random)
    items = [(r, "precision") for r in p_pick] + [(r, "random") for r in r_pick]
    rng.shuffle(items)
    blind = os.path.join(EVAL, f"hullcheck_{seed}_blind.csv")
    key = os.path.join(EVAL, f"hullcheck_{seed}_key.csv")
    with open(blind, "w", newline="") as fb, open(key, "w", newline="") as fk:
        wb = csv.writer(fb)
        wk = csv.writer(fk)
        wb.writerow(["item", "description", "label_hulls", "label_note"])
        wk.writerow(["item", "contract_id", "piid", "description", "stratum", "predicted"])
        for k, (r, stratum) in enumerate(items, 1):
            wb.writerow([k, r["description"], "", ""])
            wk.writerow([k, r["contract_id"], r["piid"], r["description"], stratum, ";".join(pred.get(r["contract_id"], []))])
    print("wrote", blind, key)
    return blind, key


def score_hull_sample(labelled, key, seed=2029):
    """Joins AI labels to the key and scores precision on all predicted hulls and recall on the random half."""
    from .evaluate import hull_test
    lab = pd.read_csv(labelled, dtype=str).fillna("")[["item", "label_hulls", "label_note"]]
    # Adjudication: AI labels found wrong on review are corrected in a separate file, each with its
    # reason, so the original AI labels stay untouched and every correction is visible.
    adj_path = os.path.join(EVAL, f"hullcheck_{seed}_adjudication.csv")
    adjusted = []
    if os.path.exists(adj_path):
        adj = pd.read_csv(adj_path, dtype=str).fillna("")
        for r in adj.itertuples():
            mask = lab.item == r.item
            lab.loc[mask, "label_hulls"] = r.label_hulls
            lab.loc[mask, "label_note"] = "adjudicated: " + r.reason
            adjusted.append({"item": r.item, "label_hulls": r.label_hulls, "reason": r.reason})
    k = pd.read_csv(key, dtype=str).fillna("")
    d = k.merge(lab, on="item")
    full = os.path.join(EVAL, f"hull_sample_{seed}.csv")
    d[["contract_id", "piid", "description", "predicted", "label_hulls", "label_note"]].to_csv(full, index=False)
    rnd = os.path.join(EVAL, f"hull_sample_{seed}_random_only.csv")
    d[d.stratum == "random"][["contract_id", "piid", "description", "predicted", "label_hulls", "label_note"]].to_csv(rnd, index=False)
    allr, rr = hull_test(full), hull_test(rnd)
    res = {"labeller": "AI labeller (blind: description only; rule output not shown)",
           "adjudicated_items": adjusted,
           "precision_all_predictions": {k2: allr[k2] for k2 in ("precision", "precision_ci95", "tp", "fp", "pass")},
           "recall_random_half": {k2: rr[k2] for k2 in ("recall", "recall_ci95", "tp", "fn")},
           "errors": allr["errors"]}
    os.remove(rnd)
    with open(os.path.join(EVAL, f"hull_sample_{seed}_results.json"), "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
    return res
