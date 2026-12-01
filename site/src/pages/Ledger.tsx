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
        Every non-nuclear Navy repair availability with a base award of at least $5M (FY2015–2026) that could be tied
        to one ship. Growth is measured beyond the base award <i>and</i> the options the Navy priced in advance:
        <span className="mono"> (total − base − options) / (base + options)</span>. Open availabilities are still
        accruing changes, so their growth is a lower bound and they are excluded from the statistics.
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
        <Stat k="Availabilities" v={num(rows.length)} sub={`${num(closed.length)} closed · ${num(rows.length - closed.length)} open`} />
        <Stat k="Median growth (closed)" v={pct(median(g))}
          sub={summary ? `95% CI ${pct(summary.closed.median_growth_ci95[0], 1)} to ${pct(summary.closed.median_growth_ci95[1], 1)} · middle half ${pct(q(g, 0.25))} to ${pct(q(g, 0.75))}` : `middle half ${pct(q(g, 0.25))} to ${pct(q(g, 0.75))}`} />
        <Stat k="90th percentile" v={pct(q(g, 0.9))} sub="one in ten grows at least this much" />
        <Stat k="California only" v={pct(median(ca))} sub={`${ca.length} closed availabilities`} />
      </div>

      <div className="figure">
        <h3>How much repair availabilities grow</h3>
        <p className="cap">Closed availabilities, growth beyond base + options. Values outside −50% to +150% are counted in the edge bins.</p>
        <Histogram
          values={g.map((v) => Math.max(-0.5, Math.min(1.5, v)))}
          bins={Array.from({ length: 21 }, (_, i) => -0.5 + i * 0.1)}
          fmt={(v) => pct(v, 0)}
          refs={[{ v: median(g), text: `median ${pct(median(g))}` }]}
          label="Histogram of availability cost growth"
        />
      </div>

      <div>
        <div className="figure">
          <h3>Median growth by availability type</h3>
          <p className="cap">Types with at least 8 closed availabilities.</p>
          <HBar rows={byType} fmt={(v) => pct(v, 0)} label="Median growth by availability type" />
        </div>
        <div className="figure">
          <h3>Median growth by yard</h3>
          <p className="cap">Firms with at least 8 closed availabilities. Differences mix yard performance with the ships and work they get.</p>
          <HBar rows={byFirm} fmt={(v) => pct(v, 0)} color={SERIES[1]} label="Median growth by yard" />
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
    .map(([k, v]) => ({ key: k, value: median(v), note: `${v.length} closed availabilities` }))
    .sort((a, b) => b.value - a.value);
}

function AvailTable({ rows }: { rows: Row[] }) {
  const [type, setType] = useState("");
  const [status, setStatus] = useState("closed");
  const [s, setS] = useState("");
  const types = useMemo(() => [...new Set(rows.map((r) => r.avail_type))].sort(), [rows]);
  const view = rows.filter((r) => (!type || r.avail_type === type) && (status === "all" || (status === "closed" ? r.closed : !r.closed))
    && (!s || `${r.hull} ${r.recipient_name} ${r.piid}`.toUpperCase().includes(s.toUpperCase())))
    .sort((a, b) => (b.g_exopt ?? -9) - (a.g_exopt ?? -9));
  return (
    <>
      <h2>All availabilities</h2>
      <div className="controls">
        <input type="search" placeholder="Search hull, yard or contract" value={s} onChange={(e) => setS(e.target.value)} />
        <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Type"><option value="">All types</option>{types.map((t) => <option key={t}>{t}</option>)}</select>
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status"><option value="closed">Closed</option><option value="open">Open</option><option value="all">All</option></select>
        <span className="muted small">{view.length} shown</span>
      </div>
      <div className="tablewrap">
        <table>
          <thead><tr><th>Hull</th><th>Type</th><th>Yard</th><th>Start</th><th className="num">Base + options</th><th className="num">Total</th><th className="num">Growth</th><th className="num">Mods</th></tr></thead>
          <tbody>
            {view.slice(0, 300).map((r) => (
              <tr key={r.contract_id}>
                <td className="mono"><Link to={`/vessels/${r.hull_slug}`}>{r.hull}</Link></td>
                <td>{r.avail_type}</td>
                <td>{r.firm ? <Link to={`/yards/${r.firm}`}>{r.recipient_name}</Link> : r.recipient_name}</td>
                <td>{r.first_action}</td>
                <td className="num">{money(r.base + r.options)}</td>
                <td className="num">{money(r.total)}</td>
                <td className="num">{pct(r.g_exopt)}{!r.closed && <span className="muted small"> (so far)</span>}</td>
                <td className="num">{r.n_mods}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
