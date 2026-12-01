"""Entry point. Run with isolated Python from anywhere:

    python3 -I run.py <command> [args]

Rebuild everything from local raw data in dependency order (no network calls):
    python3 -I run.py all                 # build -> growth -> encounters -> export -> check
    python3 -I run.py all --list          # show the steps without running them
    python3 -I run.py all --from export   # resume from a step
Fetch steps (pull-*, match-psix) are separate: they are throttled, cached and
partly manual. `pull-wiki-ids` needs a built database, so on a fresh checkout run
`build`, then `pull-wiki-ids`, then `all`.

Commands:
    register-awards FILE   record an existing award-search JSON in the manifest
    pull-awards NAME       re-pull the national Navy 336611 >= $5M universe
    pull-txns FILE         pull transaction histories for every award in FILE (resumable)
    build                  build data/harborledger.sqlite from raw snapshots + curated tables
    eval-sample N SEED     write a fresh hand-labelling sample for hull extraction
    evaluate               run the week 1-2 success tests
    pull-ais START END     download national AIS days, keep California waters
    match-psix             gated AIS -> USCG PSIX matching for CA commercial vessels
    tug-activity [YEAR..]  AIS tug hours by region per AIS year (feeds the graph's ACTIVE_IN edges)
    encounters [YEAR..]    close-quarters encounters (CPA/TCPA) + validation, per AIS year (default: all)
    export                 write static JSON for the website to site/public/data/
    growth                 build the availability ledger and its descriptive summary
    benchmark              write the open encounter benchmark files to data/benchmark/
    field-check            compare every AIS -> Coast Guard match on fields the rules never use
    blind-samples          write the blind match-review and hull samples for an independent labeller
    score-blind            score the labelled blind samples (eval/*_ai.csv) against their keys
    results                headline results table with confidence intervals (eval/headline_results.*)
    check                  integrity checks on the graph and the site JSON (exit 1 on any error)
    all [--list] [--from STEP]   the whole offline pipeline, in order
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # -I drops the script dir from sys.path; add the project explicitly


# Offline pipeline, in dependency order. Each step is a run.py command.
PIPELINE = [
    ("tug-activity", "AIS activity hours per year (build reads these for ACTIVE_IN edges)"),
    ("build", "graph from raw snapshots, curated tables, PSIX matches and tug hours"),
    ("growth", "availability ledger and descriptive summary (needs build)"),
    ("evaluate", "hull-extraction success tests (needs build)"),
    ("field-check", "independent-field check of every AIS -> Coast Guard match (needs build)"),
    ("encounters", "close-quarters encounters and validation per year"),
    ("benchmark", "open encounter benchmark files (needs encounters)"),
    ("export", "site JSON (needs build, growth and encounters)"),
    ("results", "headline results table with CIs (needs the eval outputs)"),
    ("check", "integrity checks on the graph and site JSON"),
]
ALIASES = {}


def run_all(args):
    names = [n for n, _ in PIPELINE]
    if "--list" in args:
        for i, (n, d) in enumerate(PIPELINE, 1):
            print(f"{i:2}. {n:<14} {d}")
        return 0
    start = 0
    if "--from" in args:
        step = args[args.index("--from") + 1]
        if step not in names:
            print(f"unknown step {step!r}; steps: {', '.join(names)}")
            return 1
        start = names.index(step)
    t_all = time.time()
    for n in names[start:]:
        print(f"\n=== {n}", flush=True)
        t = time.time()
        rc = main([ALIASES.get(n, n)])
        print(f"=== {n} done in {time.time() - t:.0f} s", flush=True)
        if rc:
            print(f"stopped at {n} (exit {rc}); resume with: python3 -I run.py all --from {n}")
            return rc
    print(f"\npipeline finished in {(time.time() - t_all) / 60:.1f} min")
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    cmd, args = argv[0], argv[1:]
    if cmd == "register-awards":
        from harborledger import snapshot, usaspending
        import time
        path = os.path.abspath(args[0])
        ts = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(os.path.getmtime(path)))
        print(snapshot.record(path, "usaspending", "/search/spending_by_award/",
                              {"filters": usaspending.NAVY_336611_GE5M}, fetched_at=ts))
    elif cmd == "pull-awards":
        from harborledger import usaspending
        print(usaspending.pull_awards(args[0]))
    elif cmd == "pull-txns":
        from harborledger import usaspending
        usaspending.pull_all_transactions(os.path.abspath(args[0]), reverse="--reverse" in args)
    elif cmd == "build":
        from harborledger import build
        build.build()
    elif cmd == "eval-sample":
        from harborledger import evaluate
        evaluate.write_sample(int(args[0]), int(args[1]))
    elif cmd == "pull-ais":
        import datetime as dt
        from harborledger import ais
        ais.fetch_range(dt.date.fromisoformat(args[0]), dt.date.fromisoformat(args[1]))
    elif cmd == "tug-activity":
        from harborledger import activity, years
        for y in ([int(a) for a in args] or years.years_available()):
            print(f"== tug activity {y}", flush=True)
            activity.run(y)
    elif cmd == "match-psix":
        import glob
        from harborledger import psix, ais
        files = sorted(glob.glob(os.path.join(ais.CA_DIR, "ais-ca-*.parquet")))
        os.makedirs(os.path.join(HERE, "data", "derived"), exist_ok=True)
        psix.run_matching(files, os.path.join(HERE, "data", "derived", "psix_matches.csv"),
                          log=lambda s: print(s, flush=True))
    elif cmd == "encounters":
        from harborledger import encounters, years
        for y in ([int(a) for a in args] or years.years_available()):
            print(f"== encounters {y}", flush=True)
            encounters.run(y, log=lambda s: print(s, flush=True))
            print(encounters.validate(y), flush=True)
    elif cmd == "pull-wiki-ids":
        from harborledger import bridge, db
        con = db.connect()
        bridge.fetch(con, log=lambda s: print(s, flush=True))
    elif cmd == "export":
        from harborledger import export
        export.export()
    elif cmd == "growth":
        from harborledger import ledger_summary
        ledger_summary.run()
    elif cmd == "field-check":
        from harborledger import validate
        validate.field_check()
    elif cmd == "blind-samples":
        from harborledger import validate
        validate.write_match_review()
        validate.write_hull_sample()
    elif cmd == "score-blind":
        from harborledger import validate
        ev = os.path.join(HERE, "eval")
        validate.score_match_review(os.path.join(ev, "matchcheck_2030_ai.csv"), os.path.join(ev, "matchcheck_2030_key.csv"))
        import glob as _g
        # each round's blind sample: it scores the rules as they were when it was drawn (key = predictions then)
        for seed in sorted(int(os.path.basename(f).split("_")[1]) for f in _g.glob(os.path.join(ev, "hullcheck_*_ai.csv"))):
            if True:
                validate.score_hull_sample(os.path.join(ev, f"hullcheck_{seed}_ai.csv"),
                                           os.path.join(ev, f"hullcheck_{seed}_key.csv"), seed=seed)
    elif cmd == "benchmark":
        from harborledger import benchmark
        benchmark.build()
    elif cmd == "results":
        from harborledger import results
        results.run()
    elif cmd == "check":
        from harborledger import checks
        return 1 if checks.run() else 0
    elif cmd == "all":
        return run_all(args)
    elif cmd == "evaluate":
        from harborledger import evaluate
        evaluate.run()
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
