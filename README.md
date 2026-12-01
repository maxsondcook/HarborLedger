# HarborLedger

**Five public databases describe the same ships, but none of them shares an ID number. HarborLedger
matches their records into one record per ship, and uses the result to measure how Navy repair work
grows after it is awarded.**

**Live site:** https://maxsondcook.github.io/HarborLedger/

[![Tests](https://github.com/maxsondcook/HarborLedger/actions/workflows/test.yml/badge.svg)](https://github.com/maxsondcook/HarborLedger/actions/workflows/test.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24047861.svg)](https://doi.org/10.5281/zenodo.24047861)
[![Code: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey.svg)](LICENSE-DATA.md)

## Why it matters

- **Maintenance planning.** Navy ship repair work often grows after award as inspections find more to
  fix, and that growth affects budgets and when ships return to service. Public contract records can
  show how much repair work typically grows, by type of repair, but only once each contract is matched
  to the right ship.
- **Joining scattered records.** Linking records about the same ship, company or person across systems
  that share no common ID is a core problem in logistics, maintenance and intelligence work. This
  project does it on public data, with every match explained and checked.
- **Safe navigation.** The close-pass dataset gives a real-traffic baseline for testing collision
  warnings and autonomous vessels.

## What it does

| Database | How it identifies a ship |
|---|---|
| Navy contracts (USAspending) | only in the written description, e.g. "USS GREEN BAY (LPD 20) FY25 DSRA" |
| Wikipedia ship articles | hull number and name; the ship's international number and radio ID |
| Ship-position reports (AIS, 514 million records) | a radio ID (MMSI) |
| Coast Guard inspection database (PSIX) | its own vessel number |
| Federal vessel register | an official number |

Records are matched one pair of databases at a time, using an ID number both of them store: hull number,
international ship number (IMO), radio ID (MMSI), call sign or official number. A ship's name is never
enough on its own, and records whose IDs conflict are never combined. Every match stores how sure it is
(a score from 0 to 1), the rule that made it, its evidence, its source file and its licence.

Two things are built on the matched records. Both describe what happened; neither makes predictions.
1. **Navy repair cost ledger:** 413 finished repair periods, each traced to its ship, its yard and every
   later contract change.
2. **Close passes between ships:** two years of California ship traffic, published as an open dataset
   with a permanent citation link (DOI).

## Results

| | |
|---|---|
| Raw records processed | 514.8 million, from five databases |
| Ships after matching | 5,278 (4,124 found in two or more databases) |
| Ship-position records matched to a Coast Guard record | 84% of 4,922 commercial ships; 180 of 180 hand-checked matches correct |
| Those matches checked on fields the rules never use (flag, ship type, length) | 98.7% have no unexplained disagreement, across all 4,117 matches |
| Hull numbers read from contract text | 506 of 510 correct (99.2%, likely range 98.0–99.7%), pooled over four blind samples of contracts never checked before |
| Award dollars matched to the right parent company | 98.7% |
| Typical growth of a Navy repair period after award | **8.5%** (likely range 6.9–9.9%); 71% grow at all; one in ten grows 47% or more |
| Simple collision warnings that came true (2025) | 57% of 865,576 |

Every number, its 95% confidence interval and how it was calculated are in
[docs/RESULTS.md](docs/RESULTS.md).

## What doesn't hold up yet

Success targets were set before testing, and misses are reported instead of tuned away.

- **The independent check found a real error, now fixed.** Comparing fields the rules never use showed
  20 foreign ships linked to unrelated small U.S. boats in the vessel register (a foreign ship's Coast
  Guard number can equal an unrelated U.S. official number). The register match now applies only to
  U.S.-flagged ships. 54 smaller disagreements, mostly ships broadcasting a wrong type code, are listed
  for review.
- **No second person has checked the labels.** The first hand checks were done by one person and reused
  the rules' own fields. The later checks avoid that (an automated comparison of unused fields, and blind
  AI labellers), but AI labels are not hand labels. Two AI labels found wrong on review are corrected in
  visible adjudication files, each with its reason. In a blind review the AI reviewer confirmed 99
  of 99 real matches, but it caught only 14 of 25 deliberately wrong pairs, so that review is weak
  evidence on its own.
- **Hull extraction was improved in seven fix-and-re-test rounds.** Each round's errors were fixed, every
  changed link was reviewed, all earlier samples were re-scored, and a new blind sample of 200 contracts
  never checked before tested the fixed rules. The last four samples pooled: 506 of 510 links correct
  (likely range 98.0–99.7%). Recall is about 77% and reads low in later rounds, whose contracts are the
  harder leftovers; the remaining misses are ambiguous or bare mentions (a hull number with no class, a
  name with no prefix). Where a description contradicts itself, the ship is not linked (4 such cases, 3 of
  them nuclear ships that are not published). The cycle ended when too few unchecked contracts were left.
- **U.S. small boats match less often** (50%, against 95% for foreign ships). Many broadcast no call sign
  or international number, and the rules will not fall back to names.
- **Only 7 of 254 Navy hulls match ship-position reports, by design.** All 7 are civilian-crewed supply
  ships. Warships do not appear in public position data, and the rule never guesses.

More limits are in the [build log](docs/BUILD_LOG.md#known-gaps).

## Responsible use

Every source is public, but combining public sources can reveal more than each one alone.

- **No Navy ship movements.** Navy ships appear only as contract records and the ID evidence that
  matched them; their tracks and close passes are never published.
- **No current or future schedules.** Only finished contracts and repair periods are published.
- **No nuclear-powered ships.** Carriers and submarines have no pages and are outside the ledger.
- **No personal information.** Individuals' names in contract text are removed before publishing, and a
  test checks every published file. Vessel owners are named only when they are organisations, and owner
  addresses are never stored.
- **Collected openly.** Every source's terms and robots.txt were checked before any code fetched it
  ([data-source register](docs/data-sources.md)). Every request identifies the project and is slowed down
  and cached; blocks and CAPTCHAs are never worked around, and security checks are never turned off. A
  test fails if code contacts a host that is not in the register.
- Global Fishing Watch, OpenSanctions and Equasis data are excluded from anything published.

---

## For developers

**Stack:** Python (pandas, NumPy, SQLite), React + TypeScript + Vite, GitHub Actions and GitHub Pages.
Every input is public. The full write-up is in the [case study](docs/CASE_STUDY.md).

```mermaid
flowchart LR
  subgraph Sources
    U[USAspending<br/>Navy contracts]
    W[Wikipedia<br/>ship lists + infoboxes]
    A[MarineCadastre AIS<br/>514M position reports]
    P[USCG PSIX<br/>inspection records]
    M[Federal vessel register<br/>MVUS]
  end
  U & W & A & P & M --> S[(Raw snapshots<br/>+ manifest.jsonl<br/>sha256, licence)]
  S --> B[build<br/>ID-only match rules]
  C[curated/ tables<br/>firms, ownership] --> B
  B --> G[(SQLite graph<br/>links with confidence,<br/>method, source, licence)]
  G --> X[repair cost ledger,<br/>close-pass dataset]
  G --> K[check<br/>integrity rules]
  X --> E[export<br/>static JSON]
  G --> E
  E --> Site[React site<br/>GitHub Pages]
  X --> Bm[Close-pass dataset<br/>Zenodo DOI]
```

### Quickstart

Requires Python 3.13 and Node 22.

```bash
python3 -m pip install -r requirements-dev.txt
python3 -I -m pytest tests -q          # 76 tests; needs no raw data
npm --prefix site ci && npm --prefix site run dev   # site at http://localhost:5173/HarborLedger/
```

The site builds from the committed JSON in `site/public/data/`, so you don't need the database to work on it.

### Rebuilding the data

Raw data is not committed (about 10 GB even after filtering AIS to California). The fetch steps are
throttled, cached and partly manual.

```bash
python3 -I run.py pull-txns data/raw/usaspending/awards/navy_336611_US_ge5m_FY15-26.json
python3 -I run.py pull-ais 2024-01-01 2025-12-31
python3 -I run.py match-psix
python3 -I run.py build && python3 -I run.py pull-wiki-ids   # wiki IDs need a built graph
```

Then rebuild everything else in dependency order with one command:

```bash
python3 -I run.py all            # tug-activity -> build -> growth -> encounters -> export -> results -> check
python3 -I run.py all --list     # show the 9 steps
python3 -I run.py all --from export
```

`run.py field-check` compares every Coast Guard match on fields the rules never use, and
`run.py blind-samples` / `run.py score-blind` write and score the blind samples for an independent labeller.

`run.py check` checks the graph's rules after each build: confidence in [0, 1], a licence and method on
every link, no orphan links, ID-only match methods, and site counts that match the database. It exits
non-zero on any error. The rules and tables are documented in [docs/schema.md](docs/schema.md).

### Repository layout

| Path | Contents |
|---|---|
| `harborledger/` | Pipeline modules: sources (`usaspending`, `ais`, `psix`, `mvus`, `bridge`), `build`, `activity` (AIS hours for `ACTIVE_IN` links), products (`ledger`, `ledger_summary`, `encounters`, `benchmark`), `export`, `checks`, `results` |
| `run.py` | Command-line entry point (`python3 -I run.py` lists commands) |
| `curated/` | Hand-maintained tables: firms, UEI → firm, dated ownership, extra hulls |
| `eval/` | Hand-labelled samples and every result file |
| `tests/` | Unit tests: match rules, CPA/TCPA maths, PSIX gating, ledger labels, integrity checks, export shape and redaction, fetch policy |
| `site/` | Vite + React + TypeScript site (HashRouter, static JSON) |
| `docs/` | [Case study](docs/CASE_STUDY.md), [results](docs/RESULTS.md), [schema](docs/schema.md), [findings](docs/findings/), [dataset card](docs/benchmark/README.md), [data-source register](docs/data-sources.md), [build log](docs/BUILD_LOG.md) |

### Write-ups

- [Service boats inflate near-miss counts](docs/findings/service-boats-inflate-near-miss-counts.md)

## Licence and citation

Code is MIT ([LICENSE](LICENSE)). Derived data is CC BY 4.0; Wikipedia-derived rows stay CC BY-SA 4.0
([LICENSE-DATA.md](LICENSE-DATA.md)). To cite the project, use [CITATION.cff](CITATION.cff); to cite the
close-pass dataset, use [10.5281/zenodo.24047861](https://doi.org/10.5281/zenodo.24047861).
