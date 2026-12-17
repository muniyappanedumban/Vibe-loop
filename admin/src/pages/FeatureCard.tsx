/* REST_23 W 52: one feature on one card: on or off, for whom, from, until, how many, asked for first (GET /admin/access/card/…). It only shows; each line says where it is changed. */
import { useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { MODELS, stateOf, timesWords, type Grant } from '../accessGrants';

type CardOf = { id: string; name: string; purpose: string; on: boolean | null; alwaysOn: boolean; rule: boolean; limits: Record<string, number>; times: { on: boolean; startAt: number; endAt?: number | null; zones?: string[] | null }[];
  asked: { admin_approval?: boolean; verification?: boolean; mobile?: boolean }; grants: Grant[] };
const at = (t?: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }) : 'no end');

export function FeatureCard() {
  const { Card, Pill } = KIT; const [k, setK] = useState(''); const [c, setC] = useState<CardOf | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const look = async () => { setBusy(true); setMsg(null); try { setC(await api<CardOf>(`/admin/access/card/${encodeURIComponent(k.trim())}`)); } catch (e) { setC(null); setMsg((e as Error).message); } finally { setBusy(false); } };
  const row = (what: string, v: React.ReactNode, page: string, where: string) => <tr><td><b>{what}</b></td><td>{v}</td><td><a className="small" href={page}>{where}</a></td></tr>;
  const now = Date.now(); const need = c ? [c.asked.admin_approval && 'our team says yes', c.asked.verification && 'a checked account', c.asked.mobile && 'a confirmed number'].filter(Boolean).join(', ') : '';
  return <Card title="One feature, all its rules">
    <div className="row"><input aria-label="Feature to look at" list="access-features" placeholder="Feature" value={k} onChange={e => setK(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && k.trim()) look(); }} /><button className="btn sm" disabled={busy || !k.trim()} onClick={look}>Show</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {c ? <><p><b>{c.name}</b>{c.on === null ? null : <> <Pill tone={c.on ? 'mint' : 'gray'}>{c.on ? 'On' : 'Off'}</Pill></>}</p>{c.purpose ? <p className="muted small">{c.purpose}</p> : null}
      <table className="tbl"><tbody>
        {row('On or off', c.alwaysOn ? 'Always on: it protects people' : c.on === null ? 'Part of a plan' : c.on ? 'On for everybody its rule allows' : 'Off for everybody', '#/switchdesk', 'Switch desk')}
        {row('Set times', c.times.length ? c.times.map((t, i) => <div key={i}>{t.on ? 'On' : 'Off'} from {at(t.startAt)} to {at(t.endAt)}{t.zones?.length ? ` · ${t.zones.join(', ')}` : ''}</div>) : 'None', '#/schedules', 'Set times')}
        {row('How many', Object.entries(c.limits).map(([p, n]) => `${p}: ${n}`).join(' · ') || 'No limit set', '#/switchdesk', 'Switch desk')}
        {row('Asked for first', need || 'No', '#/accessdesk', 'Requests, below')}
        {row('For whom', c.grants.length ? c.grants.map(g => <div key={g.id}>{g.subject} <code>{g.subjectId}</code> · {MODELS.find(m => m[0] === g.model)?.[1] ?? g.model} · {stateOf(g, now)} · from {at(g.startAt)} to {at(g.endAt)}{g.uses ? ` · ${timesWords(g.uses)}` : ''}</div>) : 'No rule for a person or a group', '#/accessdesk', 'Give or refuse, below')}
      </tbody></table></> : null}
  </Card>;
}
