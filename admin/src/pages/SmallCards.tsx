/* Small staff cards whose server had no buttons: reported secret cheers, the colour of the day, the product on a post, group calls, wallet credits, whose number it is. */
import { PersonBox } from './PersonBox';
import { useState } from 'react';
import { KIT } from '../App';
import { api, ApprovalPending, useApi } from '../api';
import { ask, sure } from '../Ask';
import { TurnOn, failOf } from '../TurnOn';
import { Got, words } from './Figures';
import { Fresh } from '../Fresh';

export function useRun(after: () => void = () => {}) {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; text: string; off?: string | null } | null>(null);
  const run = async (f: () => Promise<string | void>) => { setBusy(true); setMsg(null); try { const t = await f(); if (t) setMsg({ ok: true, text: t }); after(); } catch (e) { setMsg(e instanceof ApprovalPending ? { ok: true, text: 'Sent to a second person (Approvals). Nothing has changed yet.' } : { ok: false, text: failOf(e).error, off: failOf(e).off }); } finally { setBusy(false); } };
  return { busy, run, said: msg?.off ? <TurnOn k={msg.off} then={() => { setMsg(null); after(); }} /> : msg ? <p className={msg.ok ? 'small' : 'small error'} role={msg.ok ? 'status' : 'alert'}>{msg.text}</p> : null };
}
export const why = async (q: string, least = 3) => { const t = (await ask(q))?.trim(); if (t === undefined) return null; if (t.length < least) throw new Error(`Give a reason (${least} characters or more).`); return t; };
const num = (x: number) => x.toLocaleString('en-IN');

type Cheers = { items: { cheer: string; text: string; from: string; sender: string | null; receiver: string | null; at: number }[]; stopped: { id: string; handle: string; texts: string[] }[] };
export function CheerReports({ can }: { can: boolean }) {
  const { Card } = KIT; const r = useApi<Cheers>('/admin/cheers/reports'); const { busy, run, said } = useRun(r.reload);
  const act = (cid: string, action: 'close' | 'stop') => run(async () => { const reason = await why(action === 'stop' ? 'Why can’t this person send cheers any more?' : 'Why is this cheer all right?'); if (!reason) return; await api(`/admin/cheers/reports/${encodeURIComponent(cid)}`, { method: 'POST', body: { action, reason } }); return 'Done'; });
  return <Card title="Reported secret cheers">{said}<Got r={r}>{d => <>
    {!d.items.length ? <p className="empty">Nothing was reported.</p> : <table className="stack"><tbody>{[...d.items].reverse().map(i => <tr key={i.cheer}><td><b>{i.text}</b><div className="small muted">{i.sender ?? 'Deleted account'} to {i.receiver ?? 'Deleted account'} · {new Date(i.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' })}</div></td>
      <td className="r">{can ? <div className="row end"><button className="btn sm ghost" disabled={busy} onClick={() => act(i.cheer, 'close')}>Nothing wrong</button><button className="btn sm danger" disabled={busy} onClick={() => act(i.cheer, 'stop')}>Stop their cheers</button></div> : null}</td></tr>)}</tbody></table>}
    {d.stopped.length ? <><h4>Can’t send cheers</h4>{d.stopped.map(p => <div key={p.id} className="frow"><span className="grow"><b>{p.handle}</b>{p.texts.map((t, i) => <span key={i} className="small muted" style={{ display: 'block' }}>{t}</span>)}</span>{can ? <button className="btn sm ghost" aria-label={`Allow again: ${p.handle}`} disabled={busy} onClick={() => run(async () => { const reason = await why(`Why may ${p.handle} send cheers again?`); if (!reason) return; await api(`/admin/cheers/stopped/${encodeURIComponent(p.id)}?reason=${encodeURIComponent(reason)}`, { method: 'DELETE' }); return 'Done'; })}>Allow again</button> : null}</div>)}</> : null}</>}</Got></Card>;
}

type Day = { day: string; name: string; hex: string; own: boolean };
export function ColourDays({ can }: { can: boolean }) {
  const { Card } = KIT; const r = useApi<Day[]>('/admin/colorday'); const { busy, run, said } = useRun(r.reload); const [f, setF] = useState<Day | null>(null);
  const put = (body: object) => run(async () => { await api('/admin/colorday', { method: 'PATCH', body }); setF(null); return 'Saved successfully.'; });
  return <Card title="Colour of the day"><p className="note">Days you don’t set follow the built-in order.</p>{said}<Got r={r}>{d => <table className="stack"><tbody>{d.map(x => <tr key={x.day}>
    <td><div className="row"><span aria-hidden style={{ width: 22, height: 22, borderRadius: 11, background: x.hex, border: '1px solid var(--line)' }} /><b>{x.name}</b><span className="small muted">{new Date(x.day + 'T12:00:00Z').toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short' })}</span></div>
      {f?.day === x.day ? <div className="row mt"><input aria-label="Name of the colour" maxLength={30} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /><input aria-label="Colour" type="color" style={{ width: 56, padding: 4 }} value={f.hex} onChange={e => setF({ ...f, hex: e.target.value })} />
        <button className="btn sm" disabled={busy || f.name.trim().length < 2} onClick={() => put({ day: f.day, name: f.name.trim(), hex: f.hex })}>Save</button></div> : null}</td>
    <td className="r">{can ? <div className="row end"><button className="btn sm ghost" aria-expanded={f?.day === x.day} aria-label={`Change ${x.day}`} onClick={() => setF(f?.day === x.day ? null : x)}>{f?.day === x.day ? 'Cancel' : 'Change'}</button>{x.own ? <button className="btn sm ghost" aria-label={`Built-in colour for ${x.day}`} disabled={busy} onClick={() => put({ day: x.day })}>Use the built-in one</button> : null}</div> : null}</td></tr>)}</tbody></table>}</Got></Card>;
}

export function ProductOnPost() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [id, setId] = useState(''); const [reason, setReason] = useState('');
  return <Card title="Take the product off a post"><p className="note">The post stays. Its author is told the reason and can’t add a product to it again.</p>{said}
    <div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Number of the post" placeholder="Number of the post" maxLength={60} value={id} onChange={e => setId(e.target.value)} /><input aria-label="Reason the author reads" style={{ flex: '1 1 230px' }} placeholder="Reason (the author reads it)" maxLength={300} value={reason} onChange={e => setReason(e.target.value)} />
      <button className="btn sm danger" disabled={busy || id.trim().length < 3 || reason.trim().length < 3} onClick={() => run(async () => { if (!await sure('Take the product off this post? It can’t be put back.')) return; await api(`/admin/worthit/${encodeURIComponent(id.trim())}?reason=${encodeURIComponent(reason.trim())}`, { method: 'DELETE' }); setId(''); setReason(''); return 'Taken off'; })}>Take it off</button></div></Card>;
}

/** Shown only to staff who may read it: the page it stands on opens with another permission. */
export function With({ perm, children }: { perm: string; children: React.ReactNode }) { const me = useApi<{ perms: string[] }>('/admin/me/permissions'); return me.data?.perms.includes(perm) ? <>{children}</> : null; }

type Calls = { started24h: number; activeNow: number; avgMinutes24h: number; maxPeople24h: number; video24h: number };
export const GroupCallsNow = () => <With perm="ops.read"><GroupCallsCard /></With>;
export const WalletGiven = () => <With perm="finance.read"><WalletCard /></With>;
export const WhoseNumber = () => <With perm="support.write"><NumberCard /></With>;
function GroupCallsCard() {
  const { Card, Kpi } = KIT; const r = useApi<Calls>('/admin/calls/group');
  return <Card title="Group calls, last 24 hours" extra={<Fresh r={r} />}><Got r={r}>{d => <div className="kpis"><Kpi label="Going on now" value={num(d.activeNow)} /><Kpi label="Started" value={num(d.started24h)} sub={`${num(d.video24h)} with video`} /><Kpi label="Average length" value={`${d.avgMinutes24h} min`} /><Kpi label="Most people in one" value={num(d.maxPeople24h)} /></div>}</Got></Card>;
}

type Wallet = { byKind: Record<string, number>; people: number; notCash: string };
function WalletCard() {
  const { Card } = KIT; const w = useApi<Wallet>('/admin/wallet/report');
  return <Card title="Wallet credits given"><Got r={w}>{d => <>{Object.keys(d.byKind).length ? [...Object.entries(d.byKind).map(([k, v]): [string, string] => [words(k), num(v)]), ['People with credits', num(d.people)]].map(([k, v]) => <div key={k} className="frow"><span className="grow">{k}</span><b>{v}</b></div>) : <p className="empty">Nobody has wallet credits.</p>}<p className="note">{d.notCash}</p></>}</Got></Card>;
}

function NumberCard() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [mobile, setMobile] = useState('');
  return <Card title="Whose mobile number is it?"><p className="note">A number is no proof of who somebody is. Every search is in the audit log, without the number.</p>{said}
    <form className="row" onSubmit={e => { e.preventDefault(); run(async () => { const r = await api<{ found: boolean; userId?: string; handle?: string; phoneVerified?: boolean }>('/admin/access/lookup', { method: 'POST', body: { mobile: mobile.trim() } }); setMobile(''); return r.found ? `${r.handle} · ${r.userId} · number ${r.phoneVerified ? 'confirmed' : 'not confirmed'}` : 'No account has this number.'; }); }}>
      <input aria-label="Mobile number" type="tel" autoComplete="off" placeholder="Mobile number" maxLength={16} value={mobile} onChange={e => setMobile(e.target.value)} /><button className="btn sm" disabled={busy || mobile.trim().length < 8}>Find</button></form></Card>;
}

type Groups = { userId: string; handle: string; groups: string[] };
/** R132 screen 57: who a group's access rules are for (say "doctors", after staff have seen the licence). */
export function PersonGroups() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [id, setId] = useState(''); const [p, setP] = useState<Groups | null>(null); const [add, setAdd] = useState('');
  const path = (uid: string) => `/admin/access/people/${encodeURIComponent(uid)}/groups`;
  const save = (groups: string[]) => run(async () => { if (!p) return; const reason = await why('Why do their groups change?', 5); if (!reason) return;
    setP(await api<Groups>(path(p.userId), { method: 'PUT', body: { groups, was: p.groups, reason } })); setAdd(''); return 'Saved successfully.'; });
  const name = add.trim().toLowerCase().replace(/\s+/g, '-');
  return <Card title="Groups of one person"><p className="note">An access rule for a group counts for everyone in it. Put somebody in a profession’s group only after their papers were checked.</p>{said}
    <div className="row" style={{ flexWrap: 'wrap' }}><PersonBox aria-label="Person id for groups" placeholder="Name, @name or ID" maxLength={40} value={id} onChange={e => { setId(e.target.value); setP(null); }} />
      <button className="btn sm" disabled={busy || !id.trim()} onClick={() => run(async () => { setP(await api<Groups>(path(id.trim()))); })}>Show</button></div>
    {p ? <div className="mt"><b>{p.handle}</b>{p.groups.length ? null : <span className="small muted"> · in no group</span>}
      {p.groups.map(g => <div key={g} className="frow"><span className="grow">{g}</span><button className="btn sm ghost" disabled={busy} aria-label={`Take out of ${g}`} onClick={() => save(p.groups.filter(x => x !== g))}>Take out</button></div>)}
      <div className="row mt" style={{ flexWrap: 'wrap' }}><input aria-label="Group to add" placeholder="Group, for example doctors" maxLength={40} value={add} onChange={e => setAdd(e.target.value)} />
        <button className="btn sm" disabled={busy || !/^[a-z0-9][a-z0-9_-]{1,39}$/.test(name) || p.groups.includes(name) || p.groups.length >= 20} onClick={() => save([...p.groups, name])}>Add</button></div></div> : null}
  </Card>;
}
