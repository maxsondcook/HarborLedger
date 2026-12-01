# HarborLedger: case study

**Live site:** https://maxsondcook.github.io/HarborLedger/ · **Code:** https://github.com/maxsondcook/HarborLedger ·
**Open benchmark:** [Zenodo, DOI 10.5281/zenodo.24047861](https://doi.org/10.5281/zenodo.24047861)

**What it is:** a data pipeline and public website that resolves five public maritime sources into
one graph of vessels:
- Navy repair contracts;
- Wikipedia ship lists and articles;
- AIS ship tracking;
- Coast Guard inspection records;
- the federal vessel register.

No two of these sources share a key. Every link records its confidence, the rule that made it, its
source and its licence. The site leads with that engineering: pick a vessel and follow each source's
own record through every join. Two descriptive products are built on the graph: a Navy repair cost
ledger and an open close-quarters encounter dataset.

**Stack:** Python (pandas, NumPy, SciPy, SQLite), React + TypeScript + Vite, custom SVG
charts, GitHub Actions and GitHub Pages. Every input is public.

## The problem

Maritime data is plentiful but fragmented, and each source names the same ship differently:

| Source | How it identifies a ship |
|---|---|
| Navy repair contract | in free text, e.g. "USS GREEN BAY (LPD 20) FY25 DSRA" or "USNS HENRY J. KAISER MID-TERM AVAILABILITY" |
| AIS | MMSI; IMO numbers and call signs are unreliable |
| Coast Guard inspections (PSIX) | their own vessel ID |
| Federal vessel register | an official number |

Companies are just as messy. The government's data lists the same shipyard under several legal
entities, and some of the stated parents are wrong (Austal USA's "parent" is listed as
Computershare). Before you can answer even a simple question, you have to resolve identity across
every source, in a way someone else can audit. Questions like:

- How much does repair work typically grow after award, by type of repair (for maintenance planning)?
- How often do ships come close, and with whom?

## What I built

1. **Vetted, reproducible ingestion.** Every source is in a
   [data-source register](data-sources.md) before any code fetches it: its terms, robots.txt, how
   it's collected and what may be published. A test fails if the code calls a host that isn't
   listed, or tries to get past a block. Raw files are logged in a manifest with source, query,
   fetch time, SHA-256 and licence. In total, **514.8 million raw records**:
   - 513.9M California AIS reports (731 days, 2024–2025);
   - 132,601 Navy contract records and modifications;
   - 780,493 Coast Guard register rows (two editions);
   - 5,194 PSIX lookups;
   - 256 Wikipedia pages.
2. **A confidence-scored graph (SQLite).**
   - 27,679 identifiers extracted from those records, across 10,086 source records.
   - 5,934 links tested. Each records its confidence, method, source file, validity window and licence.
   - Links below 0.5 are kept for audit but never merge records.
   - The result is **5,278 real-world vessels**, of which 4,124 were joined across two or more sources.
3. **Entity resolution on stable IDs, never on names alone, with precision measured on held-out samples:**
   - **Contract text → Navy hull:** regex plus a name gazetteer. 26/26 correct on a hand sample
     drawn after the rules were fixed.
   - **AIS → Coast Guard:** call-sign matching, gated on IMO or name agreement. 180/180 correct
     across three random review samples. 4,117 of 4,922 vessels matched.
   - **Coast Guard inspection record → register:** exact official number.
   - **Navy hull → AIS:** contracts and AIS share no ID, so each hull's Wikipedia infobox IMO and
     MMSI must equal the AIS record's.
     - 7 links, 0 conflicts. The call sign, which the rule doesn't use, agrees on all 7.
     - Limited by design: the other 147 hulls' IDs are not in public AIS (as expected for warships),
       and the rule never guesses from names. Navy ships' movements are never published.
   - **Legal entities → curated firms:** dated ownership, covering 98.7% of award dollars.
4. **Two descriptive products on top of the graph:**
   - **Navy repair cost-growth ledger** (452 availabilities, 413 closed). Every job is tied to its
     hull, its yard's dated ownership and every modification. Open jobs are treated as censored.
   - **Close-quarters encounter dataset (CPA/TCPA)** from 513.9M AIS reports, about 2 seconds per AIS
     day. Separates predicted alerts from real close passes and is published with checksums and a DOI.
5. **A public site built around the data engineering:**
   - **Home ("One ship, many records"):** a scrolling picker of 19 commercial vessels. Each shows its
     source records with the join rule, confidence and evidence, then the resolved vessel: its 2025
     track and close passes. Navy ships are deliberately not showcased.
   - **A funnel** from raw records to vessels.
   - **Findings** labelled with the joins they needed.
   - **A Data engineering page** covering responsible use, sources and terms, join rules, held-out
     tests, misses and provenance.

## Results

- **Identity at scale.** 514.8M raw records resolve into 5,278 vessels. Every merge goes through a
  tested rule on a stable ID, and the precision is published (180/180, 26/26, 7/7 call-sign agreement).
- **Checked independently.** All 4,117 AIS-to-Coast-Guard matches were compared on fields no rule uses
  (flag coded in the radio ID, ship type, length): 98.7% have no unexplained disagreement. A fresh
  hull extraction went through seven fix-and-re-test rounds on blind samples of contracts never checked
  before; the last four pooled give 506/510 correct (99.2%, likely range 98.0–99.7%).
- **Repair cost growth, for maintenance planning.** Finished non-nuclear Navy repair periods grow a
  median **8.5%** (95% CI 6.9–9.9%) beyond their original award and pre-priced options; 71% grow at all,
  and one in ten grows **47%** or more. Growth differs by type of repair, which is what a planner needs.
- **Encounters.** Straight-line alerts come true **57%** of the time (80% when raised under 2 minutes
  ahead, 44% at 5–10 minutes). The alerts, features and outcomes are released as an open dataset.
- **Service boats.** **59% of apparent large-ship close calls in San Pedro Bay in 2024 (54% in 2025) involve service
  boats:** 156 small launches and bunker boats whose AIS type doesn't say what they are.

## What failed, and what I did about it

- **The independent check found 20 wrong register links.** A foreign ship's Coast Guard number can
  equal an unrelated U.S. official number, so 20 foreign ships had been linked to small U.S. boats. The
  register match now applies only to U.S.-flagged ships, with a test.
- **The blind AI reviewer is weak evidence on its own.** It confirmed 99 of 99 real matches but caught
  only 14 of 25 deliberately wrong pairs, because the hidden fields are coarse. It is reported, not
  relied on. No second person has checked any labels.
- **Hull errors found, fixed and re-tested.** The first blind sample (157/161) showed "DD" dry docks read
  as destroyers and reused ship names pulling in a wrong hull. "DD" is no longer a hull class, and a name
  written next to a hull number now labels it instead of being looked up again; if the two disagree within
  a class, neither is linked. 13 wrong links went; 4 correct links in self-contradicting descriptions were
  dropped. Six more rounds followed, each fixing what the last blind sample found and re-tested on a new
  one: class and multi-ship references, codes and legacy programme fields, ranges and lists, service craft,
  and names with abbreviations, typos or no prefix. Every round was regression-checked on all earlier
  samples. The cycle stopped when too few unchecked contracts were left for a fair sample.
- **Hull extraction, development sample: 92.3%, below the 95% target.** Both errors were "DDG 51"
  used as a programme name rather than a ship. I fixed that, then scored the fix on a *new* sample
  drawn afterwards.
- **Forecasting models didn't beat simple baselines**, so I removed them and kept the project descriptive.
- **Encounter validation.** Interpolating across gaps in thinned AIS can manufacture near-zero
  distances. Scenarios are ranked by the more conservative of two estimates, and about one alert in
  ten has an uncertain label. This is stated on the site.
- **The first encounter rules counted dredges with their tenders, and crew launches, as close
  calls.** Reviewing the closest cases led to three new rules.
- **Recall is reported next to precision.** Only 50% of U.S. AIS vessels match a Coast Guard record,
  because many small boats broadcast no call sign or IMO and the rules won't fall back to names.

## Skills demonstrated

- **Entity resolution and record linkage** across five sources with no shared key. Merges are gated
  on stable IDs, every link carries confidence and provenance, and precision and recall are measured
  on held-out samples.
- **Data engineering:** a data-source register enforced by tests, snapshot manifests with hashes and
  licences, resumable throttled downloads, caching, a one-command rebuild, integrity checks that fail
  the build, and 76 unit tests.
- **Text extraction from messy government records**, evaluated on held-out samples.
- **Geospatial and time-series processing at scale:** 514M AIS reports, resampling, a spatial grid for
  pair search and closest-point-of-approach maths.
- **Measurement discipline:** held-out samples drawn after rules were fixed, censoring, bootstrap
  confidence intervals and pre-registered success tests.
- **Responsible publishing:** no Navy ship movements, no current or future yard schedules, no
  nuclear-powered ships, personal names removed from contract text (tested), owners named only when
  they are organisations.
- **Front end:** React and TypeScript. An interactive record-by-record trace with a track map,
  accessible SVG charts on a colour-blind-checked palette in light and dark mode, a responsive layout
  and static deployment.

## What I would do next

- Get feedback from autonomy and port practitioners on the encounter dataset, and add higher-rate
  AIS to remove its interpolation label noise.
- A second human labeller for the hull and match samples.
- Resolve the remaining ambiguous mentions (a hull number with no class, such as "791 DELAWARE"; a name
  with no prefix or repair type) only with a second source, such as contract line items.

---

## Résumé bullets

- Built **HarborLedger**, a public data pipeline and website that resolves five maritime sources with
  no shared key into one graph. Sources: Navy contracts, Wikipedia, AIS, and Coast Guard inspections
  and register. It takes 514.8M raw records down to 5,278 vessels, with confidence, method and
  provenance on every link. Stack: Python, SQLite, React/TypeScript, GitHub Pages.
- Designed **entity-resolution rules on stable IDs** (MMSI, IMO, call sign, official number, hull
  number) and measured them on held-out samples. 180/180 AIS-to-Coast-Guard matches correct; 26/26
  hull numbers extracted from contract free text correct. Linked Navy hulls to their AIS tracks
  through Wikipedia infobox IDs (7 links, 0 conflicts).
- Built a **data-source register enforced by tests** (terms, robots.txt, honest user-agent, no
  getting past blocks), plus snapshot manifests with SHA-256 hashes and licences, so every number
  traces back to its source files.
- Processed **513.9M AIS reports** (two years of California traffic) into a close-quarters encounter
  dataset, published with SHA-256 checksums and a DOI.
- Built a **Navy repair cost-growth ledger** on top of the graph (452 jobs; median growth 8.5%, 95% CI
  6.9–9.9%), with every figure traceable to its contract modifications.
