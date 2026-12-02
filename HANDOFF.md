# Handoff (2026-12-01)

## State
- **Live:** https://maxsondcook.github.io/HarborLedger/ (GitHub Pages, deployed by `.github/workflows/deploy.yml`
  on pushes that touch `site/**`). **Repo:** https://github.com/maxsondcook/HarborLedger (public, one `main`
  branch; `archive/pre-public` is local only and must never be pushed).
- **Ready for applications (SMART, LLNL, BA/MS).** README rewritten for non-specialist readers; résumé bullets
  and experience blurb were drafted in the session (numbers below).
- **Scope:** data engineering only, descriptive only. The vessel graph plus two products: the Navy repair cost
  ledger (framed as maintenance planning) and the close-quarters encounter dataset (Zenodo DOI
  10.5281/zenodo.24047861). Forecasting, weather, fishing and tug-hours analyses were removed (code at tag
  `encounters-v1`).
- **Responsible use:** no Navy ship movements or close passes, only finished contracts and repair periods,
  no nuclear-hull pages, personal names removed from contract text (tested), plain-English site text.
- **Verified 2026-12-01:** `run.py all` from raw data passes all 10 steps (40.6 min) and reproduces the
  committed outputs; 76 tests and `run.py check` pass; CI and the Pages deploy are green on the latest push.

## Headline numbers (all in docs/RESULTS.md with CIs)
- 514.8M raw records -> 5,278 ships (4,124 in two or more sources); 5,934 matches tested.
- AIS -> Coast Guard: 84% of 4,922 commercial ships matched; 180/180 hand-checked correct.
- Independent field check on all 4,117 matches (flag, type, length; fields no rule uses): 98.7% with no
  unexplained disagreement; it found and fixed 20 wrong register links (number collision).
- Hull extraction: seven fix-and-re-test rounds on blind AI-labelled samples; last four pooled 506/510
  (99.2%, CI 98.0-99.7%); recall about 77% (later samples skewed hard).
- Ledger: 413 finished repair periods, typical growth 8.5% (CI 6.9-9.9%), 71% grow, top 10% grow 47%+.

## Decided
- Success targets are set before testing; failures are reported, not tuned away.
- AI labels are always called AI labels; corrections go in `eval/hullcheck_<seed>_adjudication.csv`.
- No outside reviewers or advisors are named in the project (user's choice).

## Open (needs people, not code)
- No second human labeller has checked any sample.
- Remaining hull misses are ambiguous (e.g. "791 DELAWARE" with no class, "ROOSEVELT" with no prefix).
- 54 field-check disagreements (mostly wrong AIS type codes) are listed for review in
  `eval/field_check_disagreements.csv`.
- Only 33 unchecked contracts with a predicted hull remain, so further blind hull samples would be unfair.
