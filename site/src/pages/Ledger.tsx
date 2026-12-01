import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { HBar, Histogram, SERIES } from "../components/charts";
import { Async, Stat, useTitle } from "../components/ui";
import { useData, type YardIndex } from "../data";
import { money, num, pct } from "../format";

type Row = {
  contract_id: string; piid: string; hull: string; hull_slug: string; hull_class: string; avail_type: string;
  firm: string | null; recipient_name: string; pop_state: string; first_action: string; start_fy: number; pop_end: string;
  closed: number; base: number; options: number; total: number; g_exopt: number | null; g_exopt_noC: number | null;
  n_mods: number; delay_flag: number;
};
type Summary = { closed: { n_closed: number; median_growth: number; median_growth_ci95: [number, number] }; censoring: { open_availabilities: { n: number } } };

const median = (v: number[]) => { const s = [...v].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : NaN; };
const q = (v: number[], p: number) => { const s = [...v].sort((a, b) => a - b); return s.length ? s[Math.min(s.length - 1, Math.round(p * (s.length - 1)))] : NaN; };
export default function Ledger() {
  useTitle("Navy repair cost ledger");
  const led = useData<Row[]>("ledger.json");
  const summary = useData<Summary>("ledger_summary.json");
  const yards = useData<YardIndex[]>("yards.json");
  return (
    <>
      <h1>Navy repair cost ledger</h1>
      <p className="lede">
        Navy repair work often grows after it is awarded, as inspections find more to fix. This ledger measures how much,
        to support maintenance planning: knowing the typical growth for each type of repair helps set realistic budgets
        and schedules. It covers every finished, non-nuclear Navy repair period (FY2015–2026) with an original award of at
        least $5M that could be matched to one ship. Growth is the money added beyond the original award <i>and</i> the
        options the Navy priced in advance: <span className="mono">(total − original − options) / (original + options)</span>.
        Repair periods still under way are not shown.
      </p>
      <Async state={led}>{(rows) => <Body rows={rows} summary={summary.data} names={Object.fromEntries((yards.data ?? []).map((y) => [y.slug, y.name]))} />}</Async>
    </>
  );
}

function Body({ rows, summary, names }: { rows: Row[]; summary?: Summary; names: Record<string, string> }) {
  const closed = rows.filter((r) => r.closed && r.g_exopt !== null);
  const g = closed.map((r) => r.g_exopt as number);
  const byType = groupMedian(closed, (r) => r.avail_type, 8);
  const byFirm = groupMedian(closed, (r) => (r.firm ? names[r.firm] ?? r.firm : "Unmapped contractors"), 8);
  const ca = closed.filter((r) => r.pop_state === "CA").map((r) => r.g_exopt as number);
  return (
    <>
      <div className="grid">
        <Stat k="Finished repair periods" v={num(closed.length)} sub={summary ? `${num(summary.censoring.open_availabilities.n)} more still under way, not shown` : undefined} />
        <Stat k="Typical growth (median)" v={pct(median(g))}
          sub={summary ? `likely range ${pct(summary.closed.median_growth_ci95[0], 1)} to ${pct(summary.closed.median_growth_ci95[1], 1)} · middle half ${pct(q(g, 0.25))} to ${pct(q(g, 0.75))}` : `middle half ${pct(q(g, 0.25))} to ${pct(q(g, 0.75))}`} />
        <Stat k="Top 10%" v={pct(q(g, 0.9))} sub="one in ten grows at least this much" />
        <Stat k="California yards" v={pct(median(ca))} sub={`typical growth · ${ca.length} repair periods`} />
      </div>

      <div className="figure">
        <h3>Typical growth by type of repair</h3>
        <p className="cap">
          Navy repair-period codes, with at least 8 finished repair periods each. For example, SRA is a Selected Restricted
          Availability (a scheduled repair period) and DSRA is the same work with the ship in dry dock.
        </p>
        <HBar rows={byType} fmt={(v) => pct(v, 0)} label="Typical growth by type of repair" />
      </div>

      <div className="figure">
        <h3>How much repair periods grow</h3>
        <p className="cap">Finished repair periods, growth beyond the original award and pre-priced options. Values outside −50% to +150% are counted in the end bars.</p>
        <Histogram
          values={g.map((v) => Math.max(-0.5, Math.min(1.5, v)))}
          bins={Array.from({ length: 21 }, (_, i) => -0.5 + i * 0.1)}
          fmt={(v) => pct(v, 0)}
          refs={[{ v: median(g), text: `median ${pct(median(g))}` }]}
          label="Histogram of repair growth"
        />
      </div>

      <div>
        <div className="figure">
          <h3>Typical growth by contractor</h3>
          <p className="cap">
            Contractors with at least 8 finished repair periods. This is not a performance ranking: differences mostly reflect
            which ships, repair types and amounts of discovered work each yard receives.
          </p>
          <HBar rows={byFirm} fmt={(v) => pct(v, 0)} color={SERIES[1]} label="Typical growth by contractor" />
        </div>
      </div>

      <AvailTable rows={rows} />
    </>
  );
}

function groupMedian(rows: Row[], key: (r: Row) => string, minN: number) {
  const m = new Map<string, number[]>();
  rows.forEach((r) => { const k = key(r); m.set(k, [...(m.get(k) ?? []), r.g_exopt as number]); });
  return [...m.entries()].filter(([, v]) => v.length >= minN)
    .map(([k, v]) => ({ key: k, value: median(v), note: `${v.length} repair periods` }))
    .sort((a, b) => b.value - a.value);
}

function AvailTable({ rows }: { rows: Row[] }) {
  const [type, setType] = useState("");
  const [s, setS] = useState("");
  const types = useMemo(() => [...new Set(rows.map((r) => r.avail_type))].sort(), [rows]);
  const view = rows.filter((r) => (!type || r.avail_type === type)
    && (!s || `${r.hull} ${r.recipient_name} ${r.piid}`.toUpperCase().includes(s.toUpperCase())))
    .sort((a, b) => (b.g_exopt ?? -9) - (a.g_exopt ?? -9));
  return (
    <>
      <h2>All finished repair periods</h2>
      <div className="controls">
        <input type="search" placeholder="Search hull, yard or contract" value={s} onChange={(e) => setS(e.target.value)} />
        <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Type"><option value="">All types</option>{types.map((t) => <option key={t}>{t}</option>)}</select>
        <span className="muted small">{view.length} shown</span>
      </div>
      <div className="tablewrap">
        <table>
          <thead><tr><th>Hull</th><th>Type</th><th>Yard</th><th>Start</th><th className="num">Original + options</th><th className="num">Final total</th><th className="num">Growth</th><th className="num">Changes</th></tr></thead>
          <tbody>
            {view.slice(0, 300).map((r) => (
              <tr key={r.contract_id}>
                <td className="mono"><Link to={`/vessels/${r.hull_slug}`}>{r.hull}</Link></td>
                <td>{r.avail_type}</td>
                <td>{r.firm ? <Link to={`/yards/${r.firm}`}>{r.recipient_name}</Link> : r.recipient_name}</td>
                <td>{r.first_action}</td>
                <td className="num">{money(r.base + r.options)}</td>
                <td className="num">{money(r.total)}</td>
                <td className="num">{pct(r.g_exopt)}</td>
                <td className="num">{r.n_mods}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
