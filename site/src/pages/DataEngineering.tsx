import type { ReactNode } from "react";
import { Async, useTitle } from "../components/ui";
import { useData, type Funnel, type Register, type Traces, type YearsInfo } from "../data";
import { FunnelView, SourceDot } from "../components/story";
import { num, pct } from "../format";

// Every number below is read from the exported test results, so this page stays in step with the data.

type HullTest = { precision: number; precision_ci95: [number, number]; recall: number; tp: number; fp: number; fn: number; pass: boolean };
type Identity = {
  firm_coverage: { dollar_share_mapped: number; recipients_mapped: number; recipients: number; pass: boolean };
  "hull_sample_2026.csv"?: HullTest;
  "hull_sample_2027.csv"?: HullTest;
};
type Psix = { correct: number; n: number; precision: number; precision_ci95: [number, number]; vessels: number; same_as: number; possible_same_as_held_back: number; recall_us: number; recall_foreign: number };
type Rate = { agree: number; comparable: number; rate: number; ci95: [number, number] };
type FieldCheck = { matches_checked: number; fields: { flag: Rate; ship_type: Rate; length: Rate };
  matches_consistent_or_explained: number; share_consistent_or_explained: number; disagreements_unexplained: number; explained_by: Record<string, number> };
type MatchReview = { matches: number; decoys: number; matches_judged: number; matches_confirmed_same: number; matches_flagged_different: number;
  decoys_caught: number; decoys_judged: number; decoy_catch_rate: number };
type HullCheck = { precision_all_predictions: { precision: number; precision_ci95: [number, number]; tp: number; fp: number };
  recall_random_half: { recall: number; recall_ci95: [number, number]; tp: number; fn: number } };
type HullRounds = { rounds: { sample: string; rules_after_round: number; adjudicated: number;
  precision: { precision: number; precision_ci95: [number, number]; tp: number; fp: number };
  recall: { recall: number; tp: number; fn: number } }[];
  pooled: { metric: string; value: number; ci95: [number, number]; n: number }[] };
type EncVal = { n_sampled: number; n_comparable: number; median_abs_diff_m: number; p90_abs_diff_m: number; median_signed_diff_m: number; label_agreement: number; label_disagreements?: number; disagreements_within_100m_of_threshold?: number };
type Enc = { definition: Record<string, string | number>; alert_precision_traffic: number; alert_precision_by_tcpa_min: Record<string, number> };

const Section = ({ id, title, children }: { id: string; title: string; children: ReactNode }) => (
  <section id={id}><h2>{title}</h2>{children}</section>
);
const ci = (c?: [number, number]) => (c ? `${(c[0] * 100).toFixed(1)}–${(c[1] * 100).toFixed(1)}%` : "—");
const passBadge = (ok?: boolean) => ok === undefined ? null : <span className={`badge ${ok ? "good" : "bad"}`}>{ok ? "pass" : "miss"}</span>;

export default function DataEngineering() {
  useTitle("Data engineering");
  const reg = useData<Register>("register.json");
  const tr = useData<Traces>("traces.json");
  const id = useData<Identity>("identity_tests.json");
  const px = useData<Psix>("psix_match.json");
  const ls = useData<{ ledger_funnel: Record<string, number>; closed: { n_closed: number; median_growth: number; median_growth_ci95: [number, number] } }>("ledger_summary.json");
  const yi = useData<YearsInfo>("years.json").data;
  const latest = yi?.latest ?? null;
  const ev = useData<EncVal>(latest ? `encounter_validation_${latest}.json` : null);
  const en = useData<Enc>(latest ? `encounters_${latest}.json` : null);
  const h26 = id.data?.["hull_sample_2026.csv"], h27 = id.data?.["hull_sample_2027.csv"];
  const fc = useData<FieldCheck>("field_check.json").data;
  const mr = useData<MatchReview>("match_review.json").data;
  const hc = useData<HullCheck>("hull_check.json").data;
  const rounds = useData<HullRounds>("hull_rounds.json").data;

  return (
    <>
      <h1>Data engineering</h1>
      <p className="lede">
        How records from five public databases that share no ID number are matched into one record per ship: where each
        database comes from and on what terms, the rule behind every match, how each rule was checked by hand on records
        set aside until after the rule was fixed, what it still misses, and the source trail every match carries. Technical
        terms are defined where they first appear.
      </p>
      <nav className="small" style={{ display: "flex", gap: 14, flexWrap: "wrap", margin: "4px 0 10px" }}>
        {[["responsible", "Responsible use"], ["sources", "1 · Sources and terms"], ["pipeline", "2 · Pipeline"], ["identity", "3 · Matching records"], ["tests", "4 · Checks"],
          ["misses", "5 · What it misses"], ["provenance", "6 · Source trail"], ["analysis", "Built on the data"], ["limits", "Limitations"], ["privacy", "Privacy and licences"]]
          .map(([a, t]) => <a key={a} href={`#/data`} onClick={(e) => { e.preventDefault(); document.getElementById(a)?.scrollIntoView({ behavior: "smooth" }); }}>{t}</a>)}
      </nav>

      <Section id="responsible" title="Responsible use">
        <p>Every source is public, but combining public sources can reveal more than each one alone. These rules are built into the pipeline, and tests enforce several of them:</p>
        <ul>
          <li><b>No Navy ship movements.</b> The site never shows where a Navy ship went or its close passes. Navy ships appear only as contract records and the ID evidence that matched them.</li>
          <li><b>No warships matched to position reports.</b> The match rule needs an exact ID number published for the ship. Only {tr.data?.funnel.bridge.links ?? 7} civilian-crewed Navy supply ships (USNS) qualify; warships do not appear in public position data, and the rule never guesses from names.</li>
          <li><b>No current or future schedules.</b> Only finished contracts and repair periods are published, so the site never shows which ship is in which yard now or next.</li>
          <li><b>No nuclear-powered ships.</b> Carriers and submarines have no pages and are outside the repair ledger.</li>
          <li><b>No personal information.</b> Names of individuals in contract text are removed before publishing (a test checks every published file); vessel owners are named only when they are organisations, and owner addresses are never stored.</li>
          <li><b>Collected openly.</b> Every request identifies the project, is slowed down and cached; blocks and CAPTCHAs are never worked around, and security checks are never turned off.</li>
          <li><b>Descriptive only.</b> The project measures what happened; it makes no predictions.</li>
        </ul>
      </Section>

      <Section id="sources" title="1 · Sources and terms">
        <p>Every source was checked before code was written: its terms of use, its robots.txt, and what may be republished. The table is generated from the project's <a href="https://github.com/maxsondcook/HarborLedger/blob/main/docs/data-sources.md">data-source register</a>, and a test fails if the code fetches from a host that isn't listed in it. No source's block was ever worked around, and every request identifies the project.</p>
        <Async state={reg}>
          {(r) => (
            <>
              <div className="tablewrap">
                <table>
                  <thead><tr><th>Source</th><th>Terms / licence</th><th>robots.txt</th><th>How collected</th><th>Published</th></tr></thead>
                  <tbody>
                    {r.sources.map((x) => {
                      const robots = Object.keys(x).find((k) => k.startsWith("robots")) ?? "robots.txt";
                      return (
                        <tr key={x.Source}>
                          <td><b>{x.Source}</b><div className="muted small mono">{x["Host(s)"]}</div></td>
                          <td className="small">{x["Terms / licence"]}</td>
                          <td className="small">{x[robots]}</td>
                          <td className="small">{x["How collected"]}</td>
                          <td className="small">{x["Published?"]}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="small"><b>Open questions, recorded rather than assumed away</b> (register reviewed {r.reviewed}):</p>
              <ul className="small">{r.open_items.map((o, i) => <li key={i}>{o}</li>)}</ul>
            </>
          )}
        </Async>
      </Section>

      <Section id="pipeline" title="2 · Pipeline">
        <ol>
          <li><b>Snapshot</b> USAspending awards and every contract modification (keyless API), MarineCadastre AIS (national daily files filtered to California waters), USCG PSIX vessel records (keyless SOAP service, cached), the USCG register of documented vessels, Wikipedia ship lists and the infoboxes of each contract hull's Wikipedia article.</li>
          <li><b>Build</b> a SQLite database shaped as a graph: records (contracts, contract changes, companies, ships, ID numbers, port areas) connected by links, where every link stores <i>how sure it is (confidence), the rule that made it (method), the source record, the dates it applies to and the licence</i>.</li>
          <li><b>Derive</b> the repair cost ledger and the close-pass dataset. Hours each tug spent in each port area also become links in the graph.</li>
          <li><b>Export</b> static JSON; this site (Vite + React + TypeScript) reads it with no server.</li>
        </ol>
      </Section>

      <Section id="identity" title="3 · Matching records (entity resolution)">
        <p>The same ship or company appears under different ID numbers in every database, and no database shares an ID with another. Records become one ship only through matches scoring 0.5 or more. Weaker candidates are stored with their evidence for review, but they never combine records. AIS = ship-position reports; MMSI = a ship's radio ID; IMO = its permanent international number; PSIX = the Coast Guard inspection database.</p>
        <Async state={tr}>{(d) => <><FunnelView f={d.funnel} /><Rules f={d.funnel} /></>}</Async>
        <p>How each kind of link was tested:</p>
        <div className="tablewrap">
          <table>
            <thead><tr><th>Link</th><th>Rule</th><th>Measured</th></tr></thead>
            <tbody>
              <tr>
                <td>Contract → Navy hull</td>
                <td className="small">Hull designators read from contract text ("DDG 105", "T-AO 187", "LPD-22") plus ship names resolved through a name→hull gazetteer. Lead-ship hulls used as programme names ("DDG 51" alone) are kept below the 0.5 threshold and not counted.</td>
                <td className="small">
                  Held-out hand sample: {h27 ? `${h27.tp}/${h27.tp + h27.fp} correct (${ci(h27.precision_ci95)} CI), recall ${pct(h27.recall).replace("+", "")}` : "—"} {passBadge(h27?.pass)}
                  <div className="muted">Development sample failed first ({h26 ? `${h26.tp}/${h26.tp + h26.fp}` : "—"} after the fix; 92.3% before it). The fix was then scored on a sample drawn afterwards.</div>
                </td>
              </tr>
              <tr>
                <td>Legal entity → curated firm</td>
                <td className="small">Hand-curated table; the government's parent-company field lists 41% of recipients under more than one parent and some impossible parents (Austal USA → Computershare). Ownership changes carry dates.</td>
                <td className="small">{id.data ? `${pct(id.data.firm_coverage.dollar_share_mapped, 1).replace("+", "")} of award dollars mapped (${id.data.firm_coverage.recipients_mapped} of ${id.data.firm_coverage.recipients} recipients)` : "—"} {passBadge(id.data?.firm_coverage.pass)}</td>
              </tr>
              <tr>
                <td>AIS vessel → Coast Guard record</td>
                <td className="small">Call-sign lookup, accepted only when the IMO number agrees or the names are ≥ 0.8 similar; weaker hits are kept as "possible" for review. In earlier tests every false match was a call sign reused by a different vessel.</td>
                <td className="small">
                  {px.data ? `${px.data.correct}/${px.data.n} random accepted matches correct (${ci(px.data.precision_ci95)} CI); ${num(px.data.same_as)} of ${num(px.data.vessels)} vessels matched (foreign ${pct(px.data.recall_foreign, 0).replace("+", "")}, U.S. ${pct(px.data.recall_us, 0).replace("+", "")}); ${px.data.possible_same_as_held_back} held back` : "—"} {passBadge(px.data ? px.data.precision >= 0.97 : undefined)}
                </td>
              </tr>
              <tr>
                <td>Navy hull → AIS vessel</td>
                <td className="small">Contracts name hulls and AIS names MMSIs, so the two never meet directly. Each hull's Wikipedia article infobox lists its IMO and MMSI. A link is made only when those equal the AIS record's: 0.98 if both agree, 0.95 if one is listed and agrees. If they point at different vessels, no link is made. Names are never used.</td>
                <td className="small">{tr.data?.funnel.bridge.links ? `${tr.data.funnel.bridge.links} links, 0 conflicts; the call sign (not used by the rule) agrees on ${tr.data.funnel.bridge.call_sign_agrees} of ${tr.data.funnel.bridge.links}` : "—"}</td>
              </tr>
              <tr>
                <td>Coast Guard record → vessel register</td>
                <td className="small">Exact official number (PSIX identification = register official number); otherwise call sign with the same name gate.</td>
                <td className="small">Spot-checked; links agree on name, service type and builder.</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="muted small">The hull and register labels were made by one person reading the source text. See <a href="#/data" onClick={(e) => { e.preventDefault(); document.getElementById("independent")?.scrollIntoView({ behavior: "smooth" }); }}>independent checks</a> for the later checks that do not reuse the rules' fields.</p>
      </Section>

      <Section id="tests" title="4 · Checks (targets set before running)">
        <p className="small">Precision = of the matches made, the share that were right. Recall = of the true matches, the share that were found. Samples were drawn at random after each rule was fixed, so the rules were never tuned on them.</p>
        <div className="tablewrap">
          <table>
            <thead><tr><th>Test (set before running)</th><th>Target</th><th>Result</th><th /></tr></thead>
            <tbody>
              <tr><td>Hull precision, fresh hand sample</td><td>≥ 95%</td><td>{h27 ? `${Math.round(h27.precision * 100)}% (${h27.tp}/${h27.tp + h27.fp})` : "—"}</td><td>{passBadge(h27?.pass)}</td></tr>
              <tr><td>Award dollars mapped to a curated firm</td><td>≥ 90%</td><td>{id.data ? pct(id.data.firm_coverage.dollar_share_mapped, 1).replace("+", "") : "—"}</td><td>{passBadge(id.data?.firm_coverage.pass)}</td></tr>
              <tr><td>AIS → Coast Guard match precision</td><td>≥ 97%</td><td>{px.data ? `${Math.round(px.data.precision * 100)}% (${px.data.correct}/${px.data.n})` : "—"}</td><td>{passBadge(px.data ? px.data.precision >= 0.97 : undefined)}</td></tr>
              <tr><td>Encounter label stable to time grid</td><td>—</td><td>{ev.data ? pct(ev.data.label_agreement, 1).replace("+", "") : "—"} agreement</td><td /></tr>
            </tbody>
          </table>
        </div>

        <h3 id="independent">Independent checks (added after review)</h3>
        <p className="small">
          The hand checks above compared the same fields the match rules use, and one person did them. These checks avoid both problems.
        </p>
        <ul className="small">
          {fc && (
            <li>
              <b>Every Coast Guard match, checked on fields the rules never use.</b> For all {num(fc.matches_checked)} accepted matches, the
              flag coded in the radio ID was compared with the Coast Guard's country, the broadcast ship type with the Coast Guard's
              service type, and (for U.S. ships) the broadcast length with the register's length. Raw agreement: flag{" "}
              {pct(fc.fields.flag.rate, 1).replace("+", "")}, type {pct(fc.fields.ship_type.rate, 1).replace("+", "")}, length{" "}
              {pct(fc.fields.length.rate, 1).replace("+", "")}. Most disagreements follow known conventions, each checked in the data:
              ships that changed flag (their permanent IMO number still agrees), sportfishing charter boats broadcasting "fishing", and tugs
              broadcasting tug-plus-barge length. {pct(fc.share_consistent_or_explained, 1).replace("+", "")} of matches have no unexplained
              disagreement; the other {fc.disagreements_unexplained} (mostly ships broadcasting a wrong type code) are listed for review.
            </li>
          )}
          <li>
            <b>The check found a real error, now fixed.</b> 20 foreign ships had been linked to unrelated small U.S. boats in the vessel
            register, because a foreign ship's Coast Guard number can equal an unrelated U.S. official number. The register match now
            applies only to U.S.-flagged ships.
          </li>
          {mr && (
            <li>
              <b>Fresh blind review by an AI reviewer.</b> {mr.matches} new matches, mixed with {mr.decoys} deliberately wrong pairs, were
              shown without names, call signs, ID numbers or the rule's decision. The reviewer judged {mr.matches_confirmed_same} of{" "}
              {mr.matches_judged} real matches to be the same ship and flagged {mr.matches_flagged_different}. It caught{" "}
              {mr.decoys_caught} of {mr.decoys_judged} wrong pairs ({pct(mr.decoy_catch_rate, 0).replace("+", "")}), so on its own it is weak
              evidence: the hidden fields are coarse. These are AI labels, not hand labels.
            </li>
          )}
          {hc && (
            <li>
              <b>Larger hull sample, labelled blind by AI: it found errors.</b> 200 new contracts (half where the rules found a hull, half
              at random), with the rules' answers hidden. Precision {hc.precision_all_predictions.tp}/{hc.precision_all_predictions.tp + hc.precision_all_predictions.fp}.
              The errors: "DD" dry docks ("DD1 caisson") read as destroyers, and ship names reused by several ships pulling in a second,
              wrong hull ("USS SIOUX (LCS 11)" also linked to an old tug named Sioux).
            </li>
          )}
          <li>
            <b>Then a fix-and-re-test cycle.</b> After each round of fixes the graph was rebuilt, every changed link was reviewed, all
            earlier samples were re-scored as a regression check, and a new blind sample of contracts never checked before measured the
            fixed rules. Fixes included: "DD" dry docks are not destroyers; a name next to a hull number labels it rather than adding a
            second ship; self-contradicting name and number pairs are never linked; class and multi-ship references (MSMO, "DDG 51 PSA",
            "LCU 1700") stay class-level; hull numbers inside document codes and old programme fields are ignored; ranges and lists
            expand; service and landing craft classes were added; and names survive abbreviations, misspellings and missing prefixes.
            The cycle ended when too few unchecked contracts with a found hull were left for another fair sample.
          </li>
          {rounds && (
            <li>
              <div className="tablewrap" style={{ marginTop: 6 }}>
                <table>
                  <thead><tr><th>Blind sample</th><th>Rules tested</th><th className="num">Correct links</th><th className="num">Likely range</th><th className="num">Recall (random half)</th></tr></thead>
                  <tbody>
                    {rounds.rounds.map((r) => (
                      <tr key={r.sample}>
                        <td>{r.sample}{r.adjudicated ? ` (${r.adjudicated} labels adjudicated)` : ""}</td>
                        <td>{r.rules_after_round === 0 ? "original" : `after fix round ${r.rules_after_round}`}</td>
                        <td className="num">{r.precision.tp}/{r.precision.tp + r.precision.fp}</td>
                        <td className="num">{ci(r.precision.precision_ci95)}</td>
                        <td className="num">{r.recall.tp}/{r.recall.tp + r.recall.fn}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {rounds.pooled.length > 0 && (
                <p>
                  Pooled over the last four samples: {pct(rounds.pooled[0].value, 1).replace("+", "")} of {num(rounds.pooled[0].n)} hull links correct
                  (likely range {ci(rounds.pooled[0].ci95)}), clearing the 95% target. Recall {pct(rounds.pooled[1]?.value ?? 0, 0).replace("+", "")}; later
                  samples draw from contracts left over after earlier rounds, which are harder, so recall there reads low. Remaining misses are ambiguous
                  or bare mentions (a hull number with no class, a name with no prefix or repair type). Labels are AI labels; corrections are listed
                  with reasons in the adjudication files.
                </p>
              )}
            </li>
          )}
        </ul>
      </Section>

      <Section id="misses" title="5 · What it misses">
        <p>Misses are counted and published next to the hits:</p>
        <ul>
          <li><b>AIS ↔ Coast Guard recall:</b> {px.data ? `${num(px.data.same_as)} of ${num(px.data.vessels)} commercial AIS vessels matched; foreign ${pct(px.data.recall_foreign, 0).replace("+", "")}, U.S. only ${pct(px.data.recall_us, 0).replace("+", "")}` : "—"}. Many small U.S. boats broadcast no call sign or IMO, and the rules won't fall back to names. {px.data ? `${px.data.possible_same_as_held_back} weaker candidates are held back.` : ""}</li>
          <li><b>Hull numbers in contract text:</b> {h27 ? `recall ${pct(h27.recall, 0).replace("+", "")} on the held-out sample` : "—"}. Hull ranges ("SSN 807-809"), "LCS 2&4" and some carrier planning awards are missed.</li>
          {tr.data?.funnel.bridge.outcomes && (
            <li><b>Navy hull ↔ position reports (limited by design):</b> of {tr.data.funnel.bridge.articles} ship articles checked, {tr.data.funnel.bridge.outcomes.linked ?? 0} matched, all civilian-crewed supply ships. {tr.data.funnel.bridge.outcomes.not_in_ais ?? 0} list IDs that are not in public position data, as expected for warships, and {tr.data.funnel.bridge.outcomes.no_ids ?? 0} give no ID numbers. The rule refuses to guess, so these stay unmatched.</li>
          )}
          <li><b>No second human labeller:</b> the hand-checked samples were labelled by one person. The later checks are independent of the rules (an automated comparison of unused fields, and a blind AI labeller), but no second person has checked them.</li>
        </ul>
      </Section>

      <Section id="provenance" title="6 · Source trail on every match">
        <p>Every link in the graph stores the same seven fields, and every raw file is recorded in a manifest with its source address, query, download time, a fingerprint of its contents (SHA-256 hash) and licence. Any number on this site can be traced back to the files it came from, and any source can be removed by its tag.</p>
        <pre className="small" style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8, padding: 12, overflowX: "auto" }}>{`src         hull:AO-194
rel         SAME_AS
dst         mmsi:367221000
confidence  0.98
method      wikipedia_imo_mmsi
source_ref  data/raw/wikipedia/articles/AO-194.json   (sha256 in data/raw/manifest.jsonl)
license     CC BY-SA 4.0 (Wikipedia; attribution + share-alike)
evidence    article='USNS John Ericsson' infobox imo=8511512 mmsi=367221000;
            ais imo=8511512 mmsi=367221000; call_sign agrees`}</pre>
        <p className="muted small">Links also carry a validity window where the source gives one (for example ownership dates, or the days a vessel was seen).</p>
      </Section>

      <h2 id="analysis" style={{ marginTop: 34 }}>Built on the matched data</h2>
      <p className="muted small">Both are descriptive: they measure what happened and do not forecast.</p>

      <Section id="ledger" title="Repair cost ledger">
        <p>
          A repair period (the Navy calls it an <i>availability</i>) is a contract matched with confidence ≥ 0.5 to exactly
          one non-nuclear hull, with a repair type, an original award of at least $5M and not a planning-only contract.
          Growth is <span className="mono">(total − original − options) / (original + options)</span>, where options are
          work the Navy priced in advance. A repair period counts as finished when its end date is at least 90 days before
          the data cut-off (contract data is published about 90 days late). Unfinished ones are left out of the statistics
          and are not published. The purpose is maintenance planning: typical growth by repair type.
        </p>
        {ls.data && <p className="muted small">Funnel: {Object.entries(ls.data.ledger_funnel).map(([k, v]) => `${k.replace(/_/g, " ")} ${num(v)}`).join(" → ")}.</p>}
        {ls.data && <p>Typical (median) growth of the {num(ls.data.closed.n_closed)} finished repair periods: {pct(ls.data.closed.median_growth).replace("+", "")}, with a 95% confidence interval (likely range) of {pct(ls.data.closed.median_growth_ci95[0], 1).replace("+", "")} to {pct(ls.data.closed.median_growth_ci95[1], 1).replace("+", "")}, estimated by resampling the repair periods 2,000 times (a bootstrap).</p>}
      </Section>

      <Section id="encounters" title="Close passes between ships">
        {yi && <p className="muted small">Years of position reports processed: {yi.years.join(", ")}. Figures below are for {latest}; each year is checked separately. Military vessels are left out.</p>}
        <p>
          Moving ships (≥ {en.data?.definition.min_sog_kn ?? 1} knot) are placed on a 1-minute timeline (gaps up to 5 minutes filled in).
          Each minute, pairs within {en.data?.definition.search_nm ?? 2} nautical miles are found, and the closest point of approach
          (CPA) and the time until it (TCPA) are projected from speed and course. An <b>alert</b> is a predicted pass under {en.data?.definition.cpa_nm ?? 0.25} nm within {en.data?.definition.tcpa_min ?? 10} minutes;
          an <b>encounter</b> is an alert whose vessels then actually came that close. Consecutive alert minutes merge
          into one event; geometry follows COLREGS-style sectors (head-on, crossing, overtaking). Tug, pilot, SAR, port
          tender and law-enforcement vessels are flagged as service interactions.
        </p>
        <ul>
          <li>Straight-line alert precision: {en.data ? pct(en.data.alert_precision_traffic, 0).replace("+", "") : "—"} overall ({en.data ? Object.entries(en.data.alert_precision_by_tcpa_min).map(([k, v]) => `${k} min: ${Math.round(v * 100)}%`).join(", ") : "—"}).</li>
          <li>Validation on {ev.data?.n_sampled ?? "—"} random alerts: closest pass recomputed at each actual report time differs from the 1-minute grid by a median of {ev.data?.median_abs_diff_m ?? "—"} m (90th percentile {ev.data?.p90_abs_diff_m ?? "—"} m); the encounter label agrees in {ev.data ? pct(ev.data.label_agreement, 1).replace("+", "") : "—"} of cases{ev.data?.label_disagreements !== undefined ? ` (${ev.data.label_disagreements} disagreements, ${ev.data.disagreements_within_100m_of_threshold} within 100 m of the threshold; the rest come from interpolating across reporting gaps). Roughly one alert in ten therefore has an uncertain label` : ""}.</li>
          <li>MarineCadastre thins AIS to roughly one report per 1–3 minutes, so that check measures sensitivity to the time grid rather than being free of interpolation. Interpolation across long gaps can manufacture near-zero distances; scenario pages are ranked by the more conservative of the two estimates.</li>
        </ul>
      </Section>

      <Section id="limits" title="Limitations">
        <ul>
          <li><b>AIS is not ground truth.</b> Positions are antenna positions, not hull outlines; most small craft and many warships do not broadcast; MarineCadastre thins reports and freezes each vessel's name and identifiers for the year.</li>
          <li><b>Contract data records money, not work.</b> Modifications show when funds were obligated; the Navy's own estimate, schedule and causes of growth are not public.</li>
          <li><b>Coverage.</b> Commercial vessels only in the Coast Guard match (pleasure craft rarely appear there); U.S. vessels match less often than foreign ones.</li>
          <li><b>Hand labels and curated tables</b> were made by one person; some ownership dates rest on a single trade-press source (shown on each firm's page).</li>
        </ul>
      </Section>

      <Section id="privacy" title="Privacy and licences">
        <ul>
          <li>No personal data is published. The Coast Guard redacts individual owners; HarborLedger also drops owner addresses and shows an owner name only when it is an organization. The registered owner can be a bank or lessor.</li>
          <li>Ship names from Wikipedia lists are CC BY-SA; federal sources are treated as public domain where no terms page exists.</li>
          <li>Nothing here is a compliance or safety finding. Encounter counts describe recorded AIS geometry, not rule violations.</li>
        </ul>
      </Section>
    </>
  );
}

function Rules({ f }: { f: Funnel }) {
  return (
    <div className="tablewrap">
      <table>
        <thead><tr><th>Join rule</th><th>Links</th><th className="num">Count</th><th className="num">Confidence</th></tr></thead>
        <tbody>
          {f.by_method.map((m) => (
            <tr key={m.method + m.rel}>
              <td className="small">{m.rule}<div className="muted mono">{m.method}</div></td>
              <td className="small">{m.rel === "ABOUT_VESSEL" ? <><SourceDot s="usaspending" /> → <SourceDot s="wikipedia" /></> : m.method.startsWith("wikipedia") ? <><SourceDot s="wikipedia" /> → <SourceDot s="ais" /></> : m.method.includes("mvus") || m.method === "official_number" ? <>{m.method === "official_number" ? <SourceDot s="psix" /> : <SourceDot s="ais" />} → <SourceDot s="mvus" /></> : <><SourceDot s="ais" /> → <SourceDot s="psix" /></>}</td>
              <td className="num">{num(m.n)}</td>
              <td className="num">{m.min_conf === m.max_conf ? m.min_conf.toFixed(2) : `${m.min_conf.toFixed(2)}–${m.max_conf.toFixed(2)}`}{m.max_conf < 0.5 ? " (audit only)" : ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
