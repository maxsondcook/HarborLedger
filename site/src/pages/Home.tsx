import { Link, useSearchParams } from "react-router-dom";
import type { ReactNode } from "react";
import { Async, Stat, useTitle } from "../components/ui";
import { EntityOutcome, FunnelView, JoinMap, ShipPicker, SourceDot, SourceLegend, TraceChain } from "../components/story";
import { useData, type SourceKey, type Trace, type Traces, type YearsInfo } from "../data";
import { num, pct } from "../format";

const REPO = "https://github.com/maxsondcook/HarborLedger/blob/main/";
const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

export default function Home() {
  useTitle(null);
  const tr = useData<Traces>("traces.json");
  const [params, setParams] = useSearchParams();
  const rows = tr.data?.vessels ?? [];
  const selected = params.get("ship") && rows.some((r) => r.slug === params.get("ship")) ? params.get("ship")! : rows[0]?.slug ?? "";
  const trace = useData<Trace>(selected ? `trace/${selected}.json` : null);
  const f = tr.data?.funnel;
  const px = f?.accuracy[0];
  return (
    <>
      <section className="hero">
        <h1>Five public databases describe the same ships, but none of them shares an ID number. HarborLedger matches their records into one record per ship.</h1>
        <p className="lede">
          Navy contracts mention a ship only in their written description. Ship-position reports (AIS) carry a radio ID.
          Coast Guard inspections use their own vessel number, and the federal vessel register uses an official number.
          This page shows how those records are matched, and the two things built on the result: a ledger of how Navy
          repair work grows after it is awarded, to support maintenance planning, and an open dataset of close passes
          between ships.
        </p>
        {f && (
          <div className="kpis">
            <div><b>{num(f.raw.reduce((a, r) => a + r.n, 0))}</b><span>raw records</span></div>
            <div><b>{num(f.links)}</b><span>possible matches tested, each with its source</span></div>
            <div><b>{num(f.entities)}</b><span>ships after matching</span></div>
            {px && <div><b>{px.correct}/{px.n}</b><span>hand-checked matches correct</span></div>}
          </div>
        )}
        <p className="small">
          <button className="linkbtn" onClick={() => jump("unite")}>1 · Matching the records</button> ·{" "}
          <button className="linkbtn" onClick={() => jump("options")}>2 · What it is used for</button> ·{" "}
          <button className="linkbtn" onClick={() => jump("built")}>3 · What I built</button>
        </p>
      </section>

      {/* ---------------- 1. Uniting the data ---------------- */}
      <div className="step-k" id="unite">Step 1 · Matching the records</div>
      <h2>Which ID number links each pair of databases</h2>
      <p className="muted small" style={{ maxWidth: 820 }}>
        Each database has its own ID. Records are matched one pair of databases at a time, using an ID number both of them
        store: hull number, international ship number (IMO), radio ID (MMSI), call sign or official number. A ship's name is
        never enough on its own. Every match records how sure it is (a score from 0 to 1) and the evidence behind it. Matches
        scoring below 0.5 are kept for review but never combine two records.
      </p>
      <Async state={tr}>{(d) => <JoinMap f={d.funnel} />}</Async>

      <h2>Follow one ship through the matches</h2>
      <p className="muted small" style={{ maxWidth: 820 }}>
        These are commercial ships, which appear in three databases (ship-position reports and both Coast Guard systems). Each
        card is one database's own record, with its own name and ID numbers. Between the cards is the rule that matched them
        and the evidence it used. Navy ships are not shown here: their movements are left out on purpose (see Responsible use
        on the <Link to="/data">Data engineering</Link> page).
      </p>
      <SourceLegend />
      <Async state={tr}>
        {(d) => <ShipPicker rows={d.vessels} selected={selected} onSelect={(s) => setParams({ ship: s }, { replace: true })} />}
      </Async>
      <Async state={trace}>
        {(t) => (
          <>
            <h3 style={{ margin: "14px 0 8px" }}>
              {t.name ?? t.hull}{t.hull && t.name ? ` (${t.hull})` : ""}: {t.records.length} records from {t.sources.length} sources
            </h3>
            <TraceChain t={t} />
            <h3 style={{ margin: "18px 0 0" }}>…matched into one ship</h3>
            <EntityOutcome t={t} />
          </>
        )}
      </Async>

      <h2>From raw records to ships</h2>
      <Async state={tr}>
        {(d) => (
          <>
            <FunnelView f={d.funnel} />
            <p className="small">
              <Link to="/data">Where each database comes from, how the matching was checked, and what it misses →</Link>
            </p>
          </>
        )}
      </Async>

      {/* ---------------- 2. Options ---------------- */}
      <Options />

      {/* ---------------- 3. What I built ---------------- */}
      <Built />

      <h2>Explore the data</h2>
      <div className="cards-2">
        <div className="card"><b><Link to="/vessels">Ships</Link></b><p className="muted small">Every matched ship, with its ID numbers, its matches, how sure each one is, and the evidence.</p></div>
        <div className="card"><b><Link to="/yards">Shipyards and contractors</Link></b><p className="muted small">Who does Navy repair work, under which company names, and who owned each yard when.</p></div>
      </div>
      <h2>Write-ups</h2>
      <ul className="findings small">
        <li><a href={REPO + "docs/findings/service-boats-inflate-near-miss-counts.md"}>Most "close calls" with large ships are service boats doing their job</a></li>
        <li><a href="https://doi.org/10.5281/zenodo.24047861">Open close-quarters encounter dataset (Zenodo, DOI 10.5281/zenodo.24047861)</a></li>
      </ul>
    </>
  );
}

/* ---------------- 2. What the unified data makes possible ---------------- */

type LedgerRow = { closed: number; g_exopt: number | null };
type Enc = { alert_precision_traffic: number; n_traffic_alerts?: number; by_region: Record<string, { launch_share_of_large_encounters?: number | null }> };

type Chip = SourceKey | string;
const SRC = new Set(["usaspending", "wikipedia", "ais", "psix", "mvus"]);
const Joins = ({ via }: { via: Chip[] }) => (
  <div className="joins">
    {via.map((c, i) => (
      <span key={i} style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
        {i > 0 && <span aria-hidden="true">+</span>}
        <span className="joinchip">{SRC.has(c) ? <SourceDot s={c as SourceKey} label /> : c}</span>
      </span>
    ))}
  </div>
);

function Use({ via, title, children, to, chosen = false }: { via: Chip[]; title: string; children: ReactNode; to: string; chosen?: boolean }) {
  return (
    <div className={`card ${chosen ? "chosen" : "explored"}`}>
      <span className={`badge ${chosen ? "accent" : ""}`} style={{ marginBottom: 8 }}>{chosen ? "Featured · step 3" : "Dataset"}</span>
      <Joins via={via} />
      <b>{title}</b>
      <p className="small">
        {children}{" "}
        {chosen ? <button className="linkbtn" onClick={() => jump("built")}>See the build ↓</button> : <Link to={to}>See it →</Link>}
      </p>
    </div>
  );
}

const medianOf = (v: number[]) => { const s = [...v].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };

function Options() {
  const led = useData<LedgerRow[]>("ledger.json").data;
  const latest = useData<YearsInfo>("years.json").data?.latest ?? null;
  const enc = useData<Enc>(latest ? `encounters_${latest}.json` : null).data;
  const med = medianOf((led ?? []).filter((r) => r.closed && r.g_exopt !== null).map((r) => r.g_exopt as number));
  const spb = enc?.by_region?.san_pedro_bay?.launch_share_of_large_encounters;
  const pc = (x: number) => `${Math.round(x * 100)}%`;
  return (
    <>
      <div className="step-k" id="options">Step 2 · What the matched data is used for</div>
      <h2>Two things built on the matched records</h2>
      <p className="muted small" style={{ maxWidth: 820 }}>
        Both describe what happened; neither makes predictions. The labels show which databases each one uses.
      </p>
      <div className="answers">
        <Use chosen via={["usaspending", "wikipedia"]} to="/ledger"
          title={med !== null ? `How much does Navy repair work typically grow after award? (median ${pct(med).replace("+", "")})` : "How much does Navy repair work typically grow after award?"}>
          Needs the ship named in each contract's description matched to its hull number, and every later contract change tied back to its repair period.
        </Use>
        <Use via={["ais", "vessel types"]} to="/encounters"
          title={enc ? `Close passes between ships, from 513.9 million position reports (${pc(enc.alert_precision_traffic)} of simple warnings came true)` : "Close passes between ships, from 513.9 million position reports"}>
          Two years of California ship-position reports turned into every case where two commercial ships were heading for a close
          pass, with what was known at that moment and whether they actually came close. Military vessels are left out.
          {spb !== undefined && spb !== null && <> In San Pedro Bay, {pc(spb)} of large-ship close passes involve service boats doing their job.</>}{" "}
          Published as an open dataset with a permanent citation link (DOI).
        </Use>
      </div>
    </>
  );
}

/* ---------------- 3. What I built ---------------- */

type LedgerSummary = {
  ledger_funnel: Record<string, number>;
  censoring: { open_availabilities: { n: number } };
  closed: { n_closed: number; median_growth: number; median_growth_ci95: [number, number]; share_grew: number; quantiles: Record<string, number> };
};

const LEDGER_STEPS: [string, string][] = [
  ["contracts", "Navy repair and construction contracts, FY2015–2026"],
  ["single_vessel", "Matched to exactly one ship"],
  ["repair_type", "Repair periods (not new construction)"],
  ["non_nuclear", "Non-nuclear"],
  ["not_planning", "Not planning-only contracts"],
  ["base_ge_5m", "Original award of at least $5M"],
  ["closed", "Finished, so final growth is known"],
];

function Built() {
  const ls = useData<LedgerSummary>("ledger_summary.json");
  const led = useData<LedgerRow[]>("ledger.json").data;
  const closed = (led ?? []).filter((r) => r.closed && r.g_exopt !== null).map((r) => r.g_exopt as number);
  const over25 = closed.length ? closed.filter((g) => g > 0.25).length / closed.length : null;
  return (
    <>
      <div className="step-k" id="built">Step 3 · What I built</div>
      <h2>The Navy repair cost ledger</h2>
      <div className="why">
        <div className="card"><b>It needs the hardest match</b><span className="small muted">Contracts have no hull-number field. Every number here depends on reading the ship out of the written description, which was checked by hand on records not used to write the rules.</span></div>
        <div className="card"><b>It supports maintenance planning</b><span className="small muted">Repair work often grows after award as inspections find more to fix. Knowing how much it typically grows, by type of repair, helps set realistic budgets and schedules.</span></div>
        <div className="card"><b>Every number is traceable</b><span className="small muted">Each repair period links to its hull, its yard and every later contract change, so any figure can be followed back to the original records.</span></div>
      </div>

      <Async state={ls}>
        {(m) => {
          const top = m.ledger_funnel.contracts || 1;
          const c = m.closed;
          return (
            <>
              <h3 style={{ margin: "16px 0 4px" }}>From contracts to finished repair periods</h3>
              <div className="lf" role="list">
                {LEDGER_STEPS.filter(([k]) => m.ledger_funnel[k] !== undefined).map(([k, label]) => (
                  <div key={k} className="lf-row" role="listitem">
                    <span>{label}</span>
                    <span className="lf-bar" aria-hidden="true"><i style={{ width: `${(100 * m.ledger_funnel[k]) / top}%` }} /></span>
                    <span className="n">{num(m.ledger_funnel[k])}</span>
                  </div>
                ))}
              </div>

              <h3 style={{ margin: "18px 0 8px" }}>What it shows</h3>
              <div className="grid">
                <Stat k="Typical growth after award" v={pct(c.median_growth).replace("+", "")}
                  sub={`likely range ${pct(c.median_growth_ci95[0], 1).replace("+", "")} to ${pct(c.median_growth_ci95[1], 1).replace("+", "")} · ${num(c.n_closed)} finished repair periods`} />
                <Stat k="Repair periods that grew at all" v={`${Math.round(c.share_grew * 100)}%`} sub="beyond the original award and pre-priced options" />
                {over25 !== null && <Stat k="Grew more than 25%" v={`${Math.round(over25 * 100)}%`} sub="of finished repair periods" />}
                <Stat k="Not yet finished" v={num(m.censoring.open_availabilities.n)} sub="left out until they finish" />
              </div>
              <p className="note small">
                <b>Limits:</b> growth is measured in money committed on the contract, not final cost. Recent finished repair
                periods lean short, because long ones that started in 2024–26 are still under way.
              </p>
              <Link className="cta" to="/ledger">Open the repair cost ledger →</Link>
            </>
          );
        }}
      </Async>
    </>
  );
}
