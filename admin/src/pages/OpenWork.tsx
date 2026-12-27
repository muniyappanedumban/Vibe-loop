/* Work that waited on the server without a screen. Money: problems found by reconciliation, disputed ad charges, gifts, corrections of a creator's balance.
   Moderation: follower reviews creators asked for, questions people ask creators. Operations: messages that could not be delivered. */
import { useState, type ReactNode } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { Allowed } from './Allowed';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;

function useRun(reload: () => void) {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (path: string, body: unknown, ok: string, method = 'POST') => { setBusy(true); setMsg(''); try { const x = await api<{ duplicate?: boolean } | null>(path, { method, body }); setMsg(x?.duplicate ? 'Already booked, nothing changed' : ok); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); reload(); } };
  return { busy, msg, run };
}
function List({ title, note, extra, r, n, msg, none, head, children }: { title: string; note?: string; extra?: ReactNode; r: { error: string | null; off?: string | null; data?: unknown; reload: () => void }; n: number; msg: string; none: string; head: string[]; children: ReactNode }) {
  const { Card } = KIT;
  return <Card title={title} extra={extra}>{note ? <p className="note">{note}</p> : null}{msg ? <p className="small" role="status">{msg}</p> : null}
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !n ? <p className="muted">{none}</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr>{head.map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{children}</tbody></table></div>}</Card>;
}

type Ex = { key: string; kind: string; severity: string; detail?: string; message?: string; orderId?: string; seenAt: number; status: string; notes: { by: string; at: number; text: string }[]; history?: { by: string; at: number; from: string; to: string }[] };
function Exceptions() { const first = useUrgentFirst('mismatches'); const [st, setSt] = useState('open'); const r = useApi<{ items: Ex[]; counts: Record<string, number> }>(`/admin/money/exceptions?status=${st}`); const { busy, msg, run } = useRun(r.reload); const [note, setNote] = useState<Record<string, string>>({});
  const put = async (x: Ex, status: string) => { if (await run(`/admin/money/exceptions/${encodeURIComponent(x.key)}`, { status, note: (note[x.key] ?? '').trim() }, 'Saved successfully.', 'PUT')) setNote({ ...note, [x.key]: '' }); };
  return <List title="Payments that do not match" r={r} n={r.data?.items.length ?? 0} msg={msg} none="None." head={['Problem', 'Seen', 'Notes', 'Decide']}
    extra={<select aria-label="Which problems" value={st} onChange={e => setSt(e.target.value)}>{['open', 'investigating', 'resolved'].map(k => <option key={k} value={k}>{k}{r.data ? ` (${r.data.counts[k] ?? 0})` : ''}</option>)}</select>}>
    {first(r.data?.items ?? [], x => x.status !== 'resolved' && x.key).map(x => <tr key={x.key}><td>{x.severity}: {codeWord(x.kind)}<br /><small className="muted">{x.detail ?? x.message} {x.orderId}</small>{x.status === 'resolved' ? null : <WorkLine q="mismatches" id={x.key} at={x.seenAt} label={`${x.kind} ${x.orderId ?? ''}`.trim()} />}</td><td>{when(x.seenAt)}</td><td className="small">{x.notes.map((n, i) => <div key={i}>{n.by}: {n.text}</div>)}{(x.history ?? []).map((h, i) => <div key={`h${i}`} className="muted">{when(h.at)}, {h.by}: {codeWord(h.from)} → {codeWord(h.to)}</div>)}</td>
      <td><div className="row"><input aria-label={`Note on ${x.key}`} placeholder="Note" maxLength={500} value={note[x.key] ?? ''} onChange={e => setNote({ ...note, [x.key]: e.target.value })} /><button className="btn sm ghost" disabled={busy} onClick={() => put(x, 'investigating')}>Looking into it</button>
        <button className="btn sm" disabled={busy || !(note[x.key] ?? '').trim()} title="Needs a note" onClick={() => put(x, 'resolved')}>Solved</button></div></td></tr>)}</List>; }

type Charge = { id: string; kind: string; amount: number; reason: string | null; at: number; campaignId: string; advertiserId: string };
function Charges() { const first = useUrgentFirst('adcharges'); const r = useApi<Charge[]>('/admin/ads/billing-disputes'); const { busy, msg, run } = useRun(r.reload); const [why, setWhy] = useState<Record<string, string>>({});
  const go = (c: Charge, action: string) => run(`/admin/ads/billing-events/${encodeURIComponent(c.id)}/decide`, { action, reason: why[c.id].trim() }, action === 'refund' ? 'Refunded' : 'Charge kept');
  return <List title="Ad charges advertisers dispute" note="The advertiser gets your reason." r={r} n={r.data?.length ?? 0} msg={msg} none="None." head={['Charge', 'Advertiser says', 'Decide']}>{first(r.data ?? [], c => c.id).map(c => <tr key={c.id}><td>{rs(c.amount)} for one {codeWord(c.kind)}<br /><small className="muted"><code>{c.campaignId}</code> {when(c.at)}</small><WorkLine q="adcharges" id={c.id} at={c.at} label={`the charge ${c.id}`} /></td><td>{c.reason}</td>
    <td><div className="row"><input aria-label={`Reason for charge ${c.id}`} placeholder="Reason" maxLength={300} value={why[c.id] ?? ''} onChange={e => setWhy({ ...why, [c.id]: e.target.value })} />{([['refund', 'Refund'], ['keep', 'Keep']] as const).map(([k, l]) => <button key={k} className="btn sm ghost" disabled={busy || (why[c.id] ?? '').trim().length < 3} onClick={() => go(c, k)}>{l}</button>)}</div></td></tr>)}</List>; }

type Gift = { id: string; name: string; icon: string; price: number; animation: string; active: boolean; sort: number };
const ANIM = ['pop', 'rain', 'spin', 'burst', 'glow']; const NEW: Gift = { id: '', name: '', icon: '', price: 1000, animation: 'pop', active: false, sort: 0 };
function GiftRow({ g, done }: { g: Gift; done: () => void }) { const [v, setV] = useState({ ...g, rupees: String(g.price / 100) }); const { busy, msg, run } = useRun(done); const price = Math.round(Number(v.rupees) * 100); const ok = v.name.trim() && v.icon.trim() && price >= 100 && price <= 10_000_000;
  const save = async () => { if (await run(g.id ? `/admin/earn/gifts/${encodeURIComponent(g.id)}` : '/admin/earn/gifts', { name: v.name.trim(), icon: v.icon.trim(), price, animation: v.animation, active: v.active, sort: v.sort }, 'Saved successfully.', g.id ? 'PUT' : 'POST') && !g.id) setV({ ...NEW, rupees: '10' }); };
  const n = g.name || 'the new gift';
  return <tr><td><input aria-label={`Name of ${n}`} placeholder="Name" maxLength={40} value={v.name} onChange={e => setV({ ...v, name: e.target.value })} /></td><td><input aria-label={`VibeMoji number of ${n}`} placeholder="VibeMoji no." maxLength={16} size={6} value={v.icon} onChange={e => setV({ ...v, icon: e.target.value })} /></td>
    <td><input aria-label={`Price of ${n} in rupees`} type="number" min={1} max={100000} value={v.rupees} onChange={e => setV({ ...v, rupees: e.target.value })} /></td><td><select aria-label={`Animation of ${n}`} value={v.animation} onChange={e => setV({ ...v, animation: e.target.value })}>{ANIM.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select></td>
    <td><input type="checkbox" aria-label={`${n} can be bought`} checked={v.active} onChange={e => setV({ ...v, active: e.target.checked })} /></td><td><button className="btn sm" disabled={busy || !ok} onClick={save}>{g.id ? 'Save' : 'Add'}</button> <small role="status">{msg}</small></td></tr>; }
function Gifts() { const r = useApi<Gift[]>('/admin/earn/gifts'); return <List title="Gifts" note="Prices in rupees. A gift that can’t be bought any more stays on old payments." r={r} n={1} msg="" none="" head={['Name', 'Picture', 'Price', 'Animation', 'For sale', '']}>{r.data?.map(g => <GiftRow key={g.id} g={g} done={r.reload} />)}<GiftRow g={NEW} done={r.reload} /></List>; }

function Correction() { const { Card } = KIT; const [v, setV] = useState({ who: '', amount: '', why: '' }); const [idem, setIdem] = useState(() => crypto.randomUUID()); const { busy, msg, run } = useRun(() => {}); const amount = Math.round(Number(v.amount) * 100);
  const set = (x: Partial<typeof v>) => { setV({ ...v, ...x }); setIdem(crypto.randomUUID()); };      /* pressing again with the same values never books twice */
  return <Card title="Correct a creator’s balance"><p className="note">Plus adds money to the balance, minus takes it away. Big amounts wait for a second person.</p><div className="row"><input aria-label="Creator’s id" placeholder="Creator’s id" maxLength={40} value={v.who} onChange={e => set({ who: e.target.value })} />
    <input aria-label="Amount in rupees" type="number" step="0.01" placeholder="Rupees" value={v.amount} onChange={e => set({ amount: e.target.value })} /><input aria-label="Reason for the correction" placeholder="Reason" maxLength={150} value={v.why} onChange={e => set({ why: e.target.value })} />
    <button className="btn sm danger" disabled={busy || !v.who.trim() || !amount || Math.abs(amount) > 100_000_000 || v.why.trim().length < 3} onClick={() => run('/admin/ledger/adjustments', { creatorId: v.who.trim(), amount, reason: v.why.trim(), idempotencyKey: idem }, 'Booked')}>Book it</button></div>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>; }

type Aud = { userId: string; at: number; unusual: number; followers: number };
const FOUND = [['looks_fine', 'Followers look fine'], ['accounts_actioned', 'Acted on some accounts'], ['needs_more', 'Needs more time']] as const;
function Followers() { const first = useUrgentFirst('followers'); const r = useApi<Aud[]>('/admin/audience/reviews'); const { busy, msg, run } = useRun(r.reload); const [note, setNote] = useState<Record<string, string>>({});
  return <List title="Follower reviews creators asked for" note="Act on accounts one by one, on their own page. The creator gets your answer, not your note." r={r} n={r.data?.length ?? 0} msg={msg} none="None." head={['Creator', 'Unusual', 'Answer']}>{first(r.data ?? [], x => x.userId).map(x => <tr key={x.userId}><td><code>{x.userId}</code><br /><small className="muted">{when(x.at)}</small><WorkLine q="followers" id={x.userId} at={x.at} label={x.userId} /></td><td>{x.unusual} of {x.followers}</td>
    <td><div className="row"><input aria-label={`What you found for ${x.userId}`} placeholder="What you found" maxLength={300} value={note[x.userId] ?? ''} onChange={e => setNote({ ...note, [x.userId]: e.target.value })} />{FOUND.map(([k, l]) => <button key={k} className="btn sm ghost" disabled={busy || (note[x.userId] ?? '').trim().length < 5} onClick={() => run(`/admin/audience/reviews/${encodeURIComponent(x.userId)}`, { outcome: k, note: note[x.userId].trim() }, 'Answered')}>{l}</button>)}</div></td></tr>)}</List>; }

type Ask = { id: string; kind: string; text: string; status: string; votes: number; at: number };
function Asks() { const r = useApi<{ items: Ask[] }>('/admin/asks'); const { busy, msg, run } = useRun(r.reload);
  return <List title="Questions and requests to creators" note="The newest 300." r={r} n={r.data?.items.length ?? 0} msg={msg} none="None." head={['Text', 'Votes', 'State', '']}>{r.data?.items.map(x => <tr key={x.id}><td>{x.text}<br /><small className="muted">{codeWord(x.kind)} {when(x.at)}</small></td><td>{x.votes}</td><td>{codeWord(x.status)}</td>
    <td>{x.status === 'withdrawn' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => run(`/admin/asks/${encodeURIComponent(x.id)}/${x.status === 'hidden' ? 'restore' : 'hide'}`, undefined, 'Saved successfully.')}>{x.status === 'hidden' ? 'Show again' : 'Hide'}</button>}</td></tr>)}</List>; }

type Dead = { id: number; source: string; ref: string; error: string; attempts: number; nextAt: number | null; at: number };
function Undelivered() { const first = useUrgentFirst('undelivered'); const [st, setSt] = useState<'open' | 'dropped'>('open'); const r = useApi<Dead[]>(`/admin/dead-letters?status=${st}`); const { busy, msg, run } = useRun(r.reload);
  return <List title="Messages that could not be delivered" extra={<select aria-label="Which messages" value={st} onChange={e => setSt(e.target.value as 'open' | 'dropped')}><option value="open">Waiting for another try</option><option value="dropped">Given up</option></select>} note={st === 'open' ? 'They are tried again by themselves. Give up only when the receiver is gone for good.' : 'The newest 200 that nobody tries any more. “Try now” sends one again, with all the rules that hold today.'} r={r} n={r.data?.length ?? 0} msg={msg} none="None." head={['Message', 'Error', 'Tries', '']}>{first(r.data ?? [], d => String(d.id)).map(d => <tr key={d.id}><td>{d.source}<br /><small className="muted">{d.ref} {when(d.at)}</small><WorkLine q="undelivered" id={String(d.id)} at={d.at} label={`${d.source} ${d.ref}`} /></td><td className="small">{d.error}</td><td>{d.attempts}{d.nextAt && st === 'open' ? <small className="muted"> next {when(d.nextAt)}</small> : null}</td>
    <td className="row"><button className="btn sm ghost" disabled={busy} onClick={() => run(`/admin/dead-letters/${d.id}/retry`, undefined, 'Tried again')}>Try now</button>{st === 'open' ? <button className="btn sm ghost" disabled={busy} onClick={() => run(`/admin/dead-letters/${d.id}/drop`, undefined, 'Given up')}>Give up</button> : null}</td></tr>)}</List>; }

const CARDS: [string, () => ReactNode][] = [['finance', Exceptions], ['finance', Charges], ['finance', Correction], ['finance', Gifts], ['moderation', Followers], ['moderation', Asks], ['ops', Undelivered]];
export const OpenWork = () => <Allowed cards={CARDS} />;
