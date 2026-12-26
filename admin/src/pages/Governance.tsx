/* Admin overview (owner 20 Dec; backend/app/governance.py, switch adminGovernance OFF): what waits for a decision, who can do what,
   each module's health, and ad views the server did not count. Read only. */
import { KIT } from '../App';
import { useApi } from '../api';
import { Off } from '../TurnOn';
import { codeWord } from '../plainWords';

type Waiting = { rows: { kind: string; count: number; page: string }[]; total: number };
type Roles = { verbs: string[]; roles: Record<string, { role: string | null; areas: Record<string, string[]> }>; note: string };
type Health = { modules: { key: string; name: string; on: boolean; lastChange: { at: number; by: string } | null }[]; waitingApprovals: number; lateOrdersAndRides: number | null };
type Refused = { campaigns: { id: string; reasons: Record<string, number>; total: number }[]; words: Record<string, string> };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });

export function Governance() {
  const { Card, Pill } = KIT;
  const w = useApi<Waiting>('/admin/governance/waiting'); const h = useApi<Health>('/admin/governance/health');
  const r = useApi<Roles>('/admin/governance/roles'); const f = useApi<Refused>('/admin/governance/refused-ads');
  return <div className="grid">
    <Card title={`Waiting for a decision${w.data ? ` · ${w.data.total}` : ''}`}>{w.error ? <Off r={w} /> : null}
      {w.data && !w.data.rows.length ? <p className="muted small">Nothing you can decide is waiting.</p> : null}
      {w.data?.rows.map(x => <div key={x.kind} className="frow"><div className="grow">{codeWord(x.kind)}</div><Pill tone={x.count ? 'violet' : 'gray'}>{x.count}</Pill><a className="link" href={x.page}>Open</a></div>)}
    </Card>
    <Card title="Module health">{h.error ? <Off r={h} /> : null}
      {h.data ? <p className="muted small">Waiting approvals: {h.data.waitingApprovals}. Late orders and rides: {h.data.lateOrdersAndRides ?? 'ops desk is off'}.</p> : null}
      {h.data?.modules.map(m => <div key={m.key} className="frow"><div className="grow"><b>{m.name}</b><small>{m.lastChange ? `Last changed ${when(m.lastChange.at)} by ${m.lastChange.by}` : 'Not changed here yet'}</small></div><Pill tone={m.on ? 'violet' : 'gray'}>{m.on ? 'On' : 'Off'}</Pill></div>)}
    </Card>
    <Card title="Who can do what">{r.error ? <Off r={r} /> : null}
      {r.data ? <p className="muted small">{r.data.note}</p> : null}
      {r.data ? Object.entries(r.data.roles).map(([name, x]) => <details key={name}><summary>{name}{Object.keys(x.areas).length ? '' : ' · no admin access'}</summary>
        {Object.entries(x.areas).map(([area, v]) => <p key={area} className="small">{area}: {v.join(', ')}</p>)}</details>) : null}
    </Card>
    <Card title="Ad views not counted">{f.error ? <Off r={f} /> : null}
      {f.data && !f.data.campaigns.length ? <p className="muted small">The server counted every view and tap so far.</p> : null}
      {f.data?.campaigns.map(c => <p key={c.id} className="small"><b>{c.id}</b> · {c.total}: {Object.entries(c.reasons).map(([k, n]) => `${f.data!.words[k] ?? k} ${n}`).join(', ')}</p>)}
    </Card>
  </div>;
}
