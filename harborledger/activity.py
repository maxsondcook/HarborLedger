"""AIS activity hours for harbor tugs, per vessel, port area and operating mode.

Used only as an input to the graph: `build` turns each tug's hours per port area into an
ACTIVE_IN edge. (The tug-hours analysis that compared these with the Port of LA inventory, and the
disadvantaged-community split, were removed on 2026-11-28/30.)

For each California AIS day file, tug positions (AIS types 31, 32, 52) are weighted by the
time to the vessel's next report (capped at 10 minutes, so gaps are not credited), then
classified into operating modes:
  idle      SOG < 0.5 kn
  assist    within 350 m of a moving large ship (types 70-89 or >= 150 m, SOG >= 1 kn)
            in the same minute, SOG < 12 kn
  maneuver  0.5-5 kn, not assist
  transit   >= 5 kn
The 350 m radius allows for AIS antenna offset: a 300 m ship's antenna sits near its bridge,
so a tug working the bow can be 250+ m from the reported position. (Set before the month run.)

What AIS cannot see: engine state. Hours here are *AIS-observed activity*, not engine
hours. Idle-at-berth with engines off and idle-with-engines-on look the same.
"""
import collections
import glob
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from .ais import CA_DIR
from .snapshot import ROOT

TUG_TYPES = (31, 32, 52)
CAP_S = 600
ASSIST_RADIUS_M = 350
REGIONS = {
    "san_pedro_bay": (33.60, 33.80, -118.35, -118.10),
    "sf_bay": (37.40, 38.20, -122.60, -121.80),
    "san_diego": (32.60, 32.75, -117.27, -117.08),
}
MODES = ("idle", "assist", "maneuver", "transit")


def region_of(lat, lon):
    out = np.full(len(lat), "other", dtype=object)
    for name, (a, b, c, d) in REGIONS.items():
        out[(lat >= a) & (lat <= b) & (lon >= c) & (lon <= d)] = name
    return out


def day_tug_frame(path):
    cols = ["mmsi", "base_date_time", "sog", "vessel_type", "length", "vessel_name", "call_sign",
            "imo", "lon", "lat"]
    df = pq.read_table(path, columns=cols).to_pandas()
    tug = df[df.vessel_type.isin(TUG_TYPES) & df.sog.notna() & (df.sog < 102.2)].copy()
    tug = tug.sort_values(["mmsi", "base_date_time"])
    dt_s = tug.groupby("mmsi").base_date_time.diff(-1).dt.total_seconds().abs()
    tug["h"] = dt_s.clip(upper=CAP_S).fillna(0) / 3600.0
    big = df[(df.vessel_type.between(70, 89) | (df.length >= 150)) & (df.sog >= 1.0)]
    big = big[["base_date_time", "lat", "lon"]].copy()
    big["m"] = big.base_date_time.dt.floor("min")
    tug["m"] = tug.base_date_time.dt.floor("min")
    tug["rid"] = np.arange(len(tug))
    mm = tug[["rid", "m", "lat", "lon"]].merge(big[["m", "lat", "lon"]], on="m", suffixes=("", "_b"))
    d = np.hypot((mm.lat - mm.lat_b) * 111_320,
                 (mm.lon - mm.lon_b) * 111_320 * np.cos(np.radians(mm.lat)))
    near = np.zeros(len(tug), dtype=bool)
    near[mm.rid[d < ASSIST_RADIUS_M].unique()] = True
    sog = tug.sog.values
    tug["mode"] = np.select([sog < 0.5, near & (sog < 12), sog < 5],
                            ["idle", "assist", "maneuver"], "transit")
    tug["region"] = region_of(tug.lat.values, tug.lon.values)
    return tug


def accumulate(files=None):
    """Hours per (mmsi, region, mode) over the given day files. Columns are 'region|mode'."""
    files = files or sorted(glob.glob(os.path.join(CA_DIR, "ais-ca-*.parquet")))
    per = collections.defaultdict(lambda: collections.defaultdict(float))
    meta = {}
    days = collections.defaultdict(set)
    for f in files:
        day = os.path.basename(f)[7:17]
        t = day_tug_frame(f)
        for (m, r, mo), h in t.groupby(["mmsi", "region", "mode"]).h.sum().items():
            per[m][(r, mo)] += h
        for m, sub in t.groupby("mmsi"):
            days[m].add(day)
            if m not in meta:
                r0 = sub.iloc[0]
                meta[m] = {"name": r0.vessel_name, "call_sign": r0.call_sign, "imo": r0.imo,
                           "vessel_type": int(r0.vessel_type)}
    rows = []
    for m, d in per.items():
        row = {"mmsi": int(m), **meta[m], "days_seen": len(days[m])}
        for (r, mo), h in d.items():
            row[f"{r}|{mo}"] = h
        rows.append(row)
    return pd.DataFrame(rows).fillna(0.0), len(files)


def run(year):
    """Writes data/derived/tug_activity_full_YYYY.csv, which build reads for ACTIVE_IN edges."""
    from .years import by_year, files_for
    df, n = accumulate(files_for(year))
    os.makedirs(os.path.join(ROOT, "data", "derived"), exist_ok=True)
    path = by_year(os.path.join(ROOT, "data", "derived", "tug_activity_full.csv"), year)
    df.to_csv(path, index=False)
    print(f"{year}: {len(df)} tugs over {n} days -> {path}")
    return {"year": year, "tugs": len(df), "days": n}
