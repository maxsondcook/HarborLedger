# HarborLedger: project notes

Public-data graph of California's working waterfront (vessels, Navy repair contracts, shipyards,
Coast Guard records, port activity), with a public static website planned on top.

## Architecture decisions
- **Repo root is the project.** The `harborledger/` package, `run.py` entry point, `curated/` hand
  tables, `eval/` test outputs, `tests/`, and `docs/` (case study). Phase 1-4 research notes live outside
  the repo in ~/Desktop/HarborLedger research (kept private).
- **Run everything with isolated Python:** `python3 -I run.py <cmd>`. `run.py` adds the repo to `sys.path`.
- **Raw data is not committed.** `data/raw/` subfolders are rebuilt by `pull-txns`, `pull-ais` and
  `match-psix`. `data/raw/manifest.jsonl` (committed) records the source, query, fetch time, sha256 and
  licence of every raw file. Wikipedia ship lists (small, CC BY-SA) are committed.
- **SQLite graph** at `data/harborledger.sqlite` (rebuilt by `build`, then `growth` adds the
  `availability` table). Every edge carries confidence, method, source_ref, validity window and licence.
- **Vessel links below confidence 0.5 are kept for audit but not counted** (`hulls.ASSERT_THRESHOLD`).
- **Success tests are set before running and failures are reported, not tuned away.** Held-out samples
  are drawn after fixes (hull sample 2027, PSIX review sample 2026).
- **Licences:** exclude Global Fishing Watch, OpenSanctions and Equasis from anything published.
- **Data collection rules** (from the CROSSR lessons learned; enforced by `tests/test_fetch_policy.py`):
  - Add a source to `docs/data-sources.md` (terms, robots.txt, use, method) **before** writing its fetcher.
  - Never get past a block (no impersonation, stealth flags, cookie reuse, proxies, CAPTCHA
    services or archive copies). A block or CAPTCHA means stop and ask.
  - Never turn off SSL checks.
  - Every request uses `snapshot.USER_AGENT` (project name and repo URL); throttle and cache.
  - Record per-file provenance in `data/raw/manifest.jsonl`. Every graph edge and identifier carries
    its source and licence.
  - Match vessels on stable IDs (MMSI, IMO, call sign, official number), never on name alone.
  - Before making anything public, check every file being published. Owner names are published
    only for organisations, and owner addresses are never kept.
  - One working copy (`~/Desktop/HarborLedger`) and one `main` branch. `archive/pre-public` is a
    local-only record of the pre-publication history and must never be pushed.
- **Site story (decided 2026-11-19):** the data engineering is the headline for hiring managers.
  Home = "One ship, many records": a scrolling picker of showcase vessels (`trace.py` picks richly
  linked commercial vessels only; Navy ships are excluded since 2026-11-30, see Responsible use), each
  source record with the join rule, confidence and evidence, then the resolved vessel's 2025 track and close calls, the
  raw-to-entity funnel, and findings labelled by the joins they needed. `/data` (Data engineering)
  replaced Methods (`/methods` redirects). Vessel, yard and encounter pages are the explore layer.
- **Focus narrowed (decided 2026-11-28):** the project is about the data engineering and is
  descriptive only. Kept: the pipeline and vessel graph (the headline), plus two products built on it:
  the Navy repair cost ledger (`ledger.py`, `ledger_summary.py`: medians with bootstrap CIs, no
  forecasting) and the close-quarters encounter dataset (`encounters.py`, `benchmark.py`). Removed:
  collision-risk, weather, forecast, fishing and ocean modules, the ledger early-warning model, and the
  Activity and Weather & fishing pages (`/activity` and `/ocean` redirect home). `activity.py` stays
  only because `build` reads its AIS hours for `ACTIVE_IN` edges. Removed code is at tag
  `encounters-v1` and in history. Home: (1) uniting the data, (2) the two products, (3) the ledger.
- **Responsible use (decided 2026-11-30, after SMART reviewer feedback):** never publish Navy ship
  movements or close passes (`trace.py` showcases commercial vessels only); publish only finished work
  (`export._closed`: no open repair periods, no contracts ending after `ledger.CLOSED_BEFORE`); no pages
  or contract lists for nuclear hulls (`ledger.NUCLEAR_CLASSES`); personal names in contract text are
  removed at export (`export.redact`, tested over every published file). The ledger is framed as
  maintenance planning, and site text is plain English (technical terms defined on `/data` only). The
  disadvantaged-community code and its source were removed.
- **Independent checks (decided 2026-11-30):** `validate.py` (`run.py field-check`, `blind-samples`,
  `score-blind`) compares every AIS -> PSIX match on fields no rule uses (MMSI flag code, ship type,
  length) and scores blind samples labelled by an AI labeller. AI labels are always reported as AI
  labels, with the decoy catch rate. The check found foreign PSIX records joined to U.S. register
  records by number collision; `build.official_number_join_allowed` limits that join to U.S. flag.
  Hull fixes (2026-12-01, found by blind sample 2029, re-tested on new sample 2031): "DD" is not a hull
  class (dry docks), and a name next to a hull designator labels it rather than being looked up; a
  same-class disagreement is a conflict kept below the threshold. Then fix rounds 2-7, each re-tested on a
  new blind sample (2033-2041): MSMO/PSA/LCU class references, document codes and legacy "!" records
  ignored, ranges/lists, craft classes, name stops, fuzzy/bare/alias names (curated
  hull_gazetteer_extra.csv). AI-label corrections go in eval/hullcheck_<seed>_adjudication.csv with reasons.
  The pool of unchecked contracts with a predicted hull is now nearly exhausted (33 left).
- **Navy hull <-> AIS bridge** (`bridge.py`): linked only when the hull's Wikipedia infobox IMO and/or
  MMSI equal the AIS record's (0.98 both, 0.95 one, conflicts never linked); names never used.
- **Hosting target:** static site (GitHub Pages) built from exported JSON; no server.
- **Website stack:** Vite + React + TypeScript in `site/`, HashRouter (works on Pages without
  rewrites), `base: "/HarborLedger/"`. Python `run.py export` writes `site/public/data/*.json`
  (committed so Pages can build without the database). Packages are pinned to releases at least
  two weeks old and checked on npm for real maintainers before adding.
- **Multi-hull contracts:** value is split equally across the hulls they name on vessel pages, and
  labelled as such.
- **Reproducibility and checks (decided 2026-11-26):** `run.py all` runs the offline pipeline in
  dependency order (`--list`, `--from STEP`); `run.py check` (`checks.py`) enforces the graph rules
  in `docs/schema.md`; `run.py results` (`results.py`) writes `docs/RESULTS.md` with a 95% CI and
  method for every headline number (day-block bootstrap for alert data). `.github/workflows/test.yml`
  runs pytest and the site type-check. Code MIT, derived data CC BY 4.0 (`LICENSE-DATA.md`).
  The old week-by-week README is `docs/BUILD_LOG.md`.
- **Encounter dataset is in scope** (decided 2026-11-07): close-quarters encounters (CPA/TCPA) from
  California AIS, aimed at autonomy-oriented employers such as Saronic.
