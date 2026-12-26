/* Staff tools whose server had no buttons, each shown on the page it belongs to: refunds, commission, creator balance, store access, connections, ads, filters, short IDs, server calls. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { Got, rupees, words } from './Figures';
import { useRun, why, With } from './SmallCards';
import { codeWord } from '../plainWords';
import { NewShortId } from './CheckCards';

const num = (x: number) => x.toLocaleString('en-IN');
const Rows = ({ of }: { of: [string, string][] }) => <>{of.map(([k, v]) => <div key={k} className="frow"><span className="grow">{k}</span><b>{v}</b></div>)}</>;
const paiseOf = (v: string) => /^\d{1,7}(\.\d{1,2})?$/.test(v.trim()) ? Math.round(Number(v) * 100) : 0;

/* ---- Refunds page ---- */
export function RefundTools({ reload }: { reload: () => void }) {
  const { Card } = KIT; const { busy, run, said } = useRun(reload); const [days, setDays] = useState(''); const d = Number(days); const ok = Number.isInteger(d) && d >= 1 && d <= 180;
  return <Card title="Refund rules and status">{said}<div className="row" style={{ flexWrap: 'wrap' }}>
    <With perm="refunds.write"><button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { await api('/admin/money/refunds/sync', { method: 'POST' }); return 'Asked the payment company about refunds on their way'; })}>Check refunds on their way</button></With>
    <With perm="finance.write"><label className="small inline">People can ask for a refund for <input aria-label="Days to ask for a refund" inputMode="numeric" placeholder="7" style={{ width: 64 }} value={days} onChange={e => setDays(e.target.value)} /> days after paying</label>
    <button className="btn sm" disabled={busy || !ok} onClick={() => run(async () => { await api('/admin/money/refund-requests/settings', { method: 'PUT', body: { windowDays: d } }); setDays(''); return `Saved: ${d} days`; })}>Save</button></With></div></Card>;
}

/* ---- Creator earnings page ---- */
const PRODUCTS: [string, string][] = [['tip', 'Tip'], ['membership', 'Membership'], ['gift', 'Gift'], ['digital', 'Digital product'], ['campaign', 'Brand campaign']];
type Split = { gross: number; creatorShare: number; commission: number };
type Balance = { available: number; pending: number; held: number; onHold?: boolean };
export function CreatorMoney() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [f, setF] = useState({ amount: '', product: 'tip', creator: '' }); const [s, setS] = useState<Split | null>(null); const [b, setB] = useState<Balance | null>(null);
  const set = (x: Partial<typeof f>) => { setF({ ...f, ...x }); setS(null); setB(null); }; const amount = paiseOf(f.amount); const who = f.creator.trim();
  return <Card title="What a creator gets">{said}<div className="row" style={{ flexWrap: 'wrap' }}>
    <select aria-label="What is sold" value={f.product} onChange={e => set({ product: e.target.value })}>{PRODUCTS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
    <input aria-label="Price in rupees" inputMode="decimal" placeholder="Price in ₹" style={{ width: 120 }} value={f.amount} onChange={e => set({ amount: e.target.value })} />
    <input aria-label="Creator’s number" placeholder="Creator’s number (optional)" maxLength={40} value={f.creator} onChange={e => set({ creator: e.target.value })} />
    <button className="btn sm" disabled={busy || !amount} onClick={() => run(async () => { setS(await api<Split>(`/admin/commission/preview?amount=${amount}&product=${f.product}${who ? `&creatorId=${encodeURIComponent(who)}` : ''}`)); })}>Work it out</button>
    <button className="btn sm ghost" disabled={busy || !who} onClick={() => run(async () => { setB(await api<Balance>(`/admin/ledger/creators/${encodeURIComponent(who)}`)); })}>Their balance</button></div>
    {s ? <Rows of={[['The buyer pays', rupees(s.gross)], ['The creator gets', rupees(s.creatorShare)], ['LoopVib keeps', rupees(s.commission)]]} /> : null}
    {b ? <Rows of={[['Can be paid out', rupees(b.available)], ['Not due yet', rupees(b.pending)], ['On hold', rupees(b.held)]]} /> : null}</Card>;
}
export function StoreAccess() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [f, setF] = useState({ productId: '', userId: '', reason: '' }); const ok = f.productId.trim() && f.userId.trim() && f.reason.trim().length >= 5;
  const go = (revoked: boolean) => run(async () => { if (revoked && !await sure('Take away what this person bought? They are told the reason.')) return; await api('/admin/store/access', { method: 'PUT', body: { productId: f.productId.trim(), userId: f.userId.trim(), reason: f.reason.trim(), revoked } }); return revoked ? 'Taken away' : 'Given back'; });
  return <Card title="Access to something bought">{said}<div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Product number" placeholder="Product number" maxLength={39} value={f.productId} onChange={e => setF({ ...f, productId: e.target.value })} /><input aria-label="Buyer’s number" placeholder="Buyer’s number" maxLength={40} value={f.userId} onChange={e => setF({ ...f, userId: e.target.value })} />
    <input aria-label="Reason the buyer reads" placeholder="Reason (the buyer reads it)" style={{ flex: '1 1 230px' }} maxLength={300} value={f.reason} onChange={e => setF({ ...f, reason: e.target.value })} />
    <button className="btn sm danger" disabled={busy || !ok} onClick={() => go(true)}>Take away</button><button className="btn sm ghost" disabled={busy || !ok} onClick={() => go(false)}>Give back</button></div></Card>;
}

/* ---- Vibe Connect page ---- */
type Conn = { global: { emergencyOff?: boolean; reason?: string }; routes: Record<string, { primary?: string; fallback?: string | null }>; capabilities: Record<string, string[]> };
const USED = ['sms', 'email', 'payments'];      // what the server asks a choice for today (auth_otp.py, routes_money.py)
export function ConnectRoutes({ o, reload }: { o: Conn; reload: () => void }) {
  const { Card } = KIT; const { busy, run, said } = useRun(reload); const off = !!o.global.emergencyOff; const caps = USED.map((c): [string, string[]] => [c, o.capabilities[c] ?? []]).filter(([, p]) => p.length);
  const stop = () => run(async () => { const reason = await why(off ? 'Why may outside services be used again?' : 'Why stop all outside services? Nobody gets a sign-in code and nobody can pay until it’s on again.', 5); if (!reason) return; await api('/admin/connect/emergency', { method: 'POST', body: { on: !off, reason } }); return off ? 'Running again' : 'Stopped'; });
  const put = (cap: string, primary: string, fallback: string | null) => run(async () => { const reason = await why('Why this change?'); if (!reason) return; await api('/admin/connect/routes', { method: 'PUT', body: { routes: { [cap]: { primary, fallback } }, reason } }); return 'Saved successfully.'; });
  return <Card title="Which service is used" extra={<button className={'btn sm ' + (off ? '' : 'danger')} disabled={busy} onClick={stop}>{off ? 'Use outside services again' : 'Stop all outside services'}</button>}>
    {said}{off ? <p className="small error" role="status">All outside services are stopped. {o.global.reason}</p> : null}
    <table className="stack"><thead><tr><th>For</th><th>First</th><th>If that fails</th></tr></thead><tbody>{caps.map(([c, ps]) => { const r = o.routes[c] ?? {}; return <tr key={c}><td>{words(c)}</td>
      <td data-l="First"><select aria-label={`${words(c)}: first`} disabled={busy} value={r.primary ?? ''} onChange={e => put(c, e.target.value, r.fallback === e.target.value ? null : r.fallback ?? null)}>{r.primary ? null : <option value="" disabled>Not chosen</option>}{ps.map(p => <option key={p} value={p}>{codeWord(p)}</option>)}</select></td>
      <td data-l="If that fails"><select aria-label={`${words(c)}: if that fails`} disabled={busy || !r.primary} value={r.fallback ?? ''} onChange={e => put(c, r.primary!, e.target.value || null)}><option value="">Nothing</option>{ps.filter(p => p !== r.primary).map(p => <option key={p} value={p}>{codeWord(p)}</option>)}</select></td></tr>; })}</tbody></table></Card>;
}

/* ---- Ads desk ---- */
type Auction = { candidates: { campaignId: string; name: string; ecpm: number; rank: number; freqCapped: boolean; pacedOut: boolean; cantPay?: boolean; belowFloor: boolean; belowMinimum: boolean }[]; winner: { campaignId: string } | null };
export const WhichAd = () => <With perm="moderation.read"><AdCard /><WhyCard /></With>;
function AdCard() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [id, setId] = useState(''); const [r, setR] = useState<Auction | null>(null);
  const not = (c: Auction['candidates'][number]) => [c.freqCapped && 'seen often enough', c.pacedOut && 'today’s budget is spread out', c.cantPay && 'can’t pay for a result', c.belowFloor && 'below the lowest price', c.belowMinimum && 'bid too low'].filter(Boolean).join(', ');
  return <Card title="Which ad would this person see?"><p className="note">Nothing is shown or charged.</p>{said}<div className="row"><input aria-label="Person’s number" placeholder="Person’s number" maxLength={40} value={id} onChange={e => { setId(e.target.value); setR(null); }} />
    <button className="btn sm" disabled={busy || !id.trim()} onClick={() => run(async () => { setR(await api<Auction>(`/admin/ads/auction/preview?userId=${encodeURIComponent(id.trim())}`)); })}>Look</button></div>
    {r ? r.candidates.length ? r.candidates.map(c => <div key={c.campaignId} className="frow"><span className="grow"><b>{c.name}</b><span className="small muted" style={{ display: 'block' }}>{rupees(c.ecpm)} for 1,000 views{not(c) ? ` · ${not(c)}` : ''}</span></span>{r.winner?.campaignId === c.campaignId ? <b>Shown</b> : null}</div>) : <p className="empty">No ad is running for this person.</p> : null}</Card>;
}

type Why = { shows: boolean; stoppedAt: { step: string; why: string } | null; steps: { step: string; ok: boolean; why: string | null }[]; note: string };
/** R170: why one ad didn't show to one person: the first condition that stops it, in the order delivery asks them. Nothing is charged. */
function WhyCard() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [cid, setCid] = useState(''); const [uid, setUid] = useState(''); const [r, setR] = useState<Why | null>(null);
  return <Card title="Why didn’t this ad show?"><p className="note">The first condition that stops it, in the order delivery checks them. Nothing is shown or charged.</p>{said}
    <div className="row"><input aria-label="Campaign number" placeholder="Campaign number" maxLength={40} value={cid} onChange={e => { setCid(e.target.value); setR(null); }} />
      <input aria-label="Person’s number" placeholder="Person’s number" maxLength={40} value={uid} onChange={e => { setUid(e.target.value); setR(null); }} />
      <button className="btn sm" disabled={busy || !cid.trim() || !uid.trim()} onClick={() => run(async () => { setR(await api<Why>(`/admin/ads/why?campaignId=${encodeURIComponent(cid.trim())}&userId=${encodeURIComponent(uid.trim())}`)); })}>Explain</button></div>
    {r ? <><p><b>{r.shows ? 'Nothing stops it.' : `Stopped at: ${r.stoppedAt?.why}`}</b></p>
      <ol className="small">{r.steps.map(x => <li key={x.step} className={x.ok ? 'muted' : ''}>{x.ok ? 'passes' : 'stops'}: {x.step}{x.why ? ` · ${x.why}` : ''}</li>)}</ol>
      <p className="small muted">{r.note}</p></> : null}
  </Card>;
}

/* ---- Smart Filters page ---- */
export function PhotoLooks() {
  const { Card, Toggle } = KIT; const r = useApi<{ id: string; label: string; on: boolean }[]>('/admin/magic/filters'); const { busy, run, said } = useRun(r.reload);
  return <Card title="Photo looks">{said}<Got r={r}>{d => <>{d.map(x => <div key={x.id} className="frow"><span className="grow">{x.label}</span><Toggle label={x.label} on={x.on} disabled={busy} onClick={() => run(async () => { const now = await api<typeof d>('/admin/magic/filters'); await api('/admin/magic/filters', { method: 'PUT', body: { off: now.filter(y => y.id === x.id ? x.on : !y.on).map(y => y.id) } }); return 'Saved successfully.'; })} /></div>)}</>}</Got></Card>;
}
export function FilterPerson() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [id, setId] = useState('');
  const go = (blocked: boolean) => run(async () => { const reason = await why('Why? It goes in the audit log.', 5); if (!reason) return; await api(`/admin/smart-filters/users/${encodeURIComponent(id.trim())}`, { method: 'PUT', body: { blocked, reason } }); return blocked ? 'They can’t use smart filters now' : 'They can use smart filters again'; });
  return <Card title="Smart filters for one person">{said}<div className="row"><input aria-label="Person’s number" placeholder="Person’s number" maxLength={40} value={id} onChange={e => setId(e.target.value)} /><button className="btn sm danger" disabled={busy || !id.trim()} onClick={() => go(true)}>Take away</button><button className="btn sm ghost" disabled={busy || !id.trim()} onClick={() => go(false)}>Allow</button></div></Card>;
}

/* ---- Access page ---- */
export const ShortIds = () => <With perm="users.read"><ShortIdCard /></With>;
function ShortIdCard() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [id, setId] = useState('');
  const all = () => run(async () => { let n = 0; for (;;) { const r = await api<{ given: number; more: boolean }>('/admin/short-ids/backfill?batch=1000', { method: 'POST' }); n += r.given; if (!r.more || !r.given) return `${num(n)} people got an ID`; } });
  return <Card title="Short IDs">{said}<div className="row"><input aria-label="Short ID" placeholder="Short ID" maxLength={5} style={{ width: 120 }} value={id} onChange={e => setId(e.target.value)} />
    <button className="btn sm" disabled={busy || id.trim().length < 5} onClick={() => run(async () => { const u = await api<{ id: string; handle: string; name: string }>(`/admin/users/by-short-id/${encodeURIComponent(id.trim())}`); return `${u.handle} · ${u.name} · ${u.id}`; })}>Find the person</button>
    <With perm="users.write"><button className="btn sm ghost" disabled={busy} onClick={all}>Give an ID to everybody without one</button></With></div><NewShortId /></Card>;
}

/* ---- Vitals page ---- */
type Usage = { since: number; routes: { route: string; calls: number; serverErrors: number; avgMs: number; maxMs: number }[]; totals: { calls: number; serverErrors: number } };
export const ServerCalls = () => <With perm="analytics.read"><CallsCard /></With>;
function CallsCard() {
  const { Card } = KIT; const r = useApi<Usage>('/admin/pulse/api-usage?limit=25');
  return <Card title="Most used server calls" extra={<button className="btn sm ghost" onClick={r.reload}>Refresh</button>}><Got r={r}>{d => <><p className="note">One server process, since {new Date(d.since).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}: {num(d.totals.calls)} calls, {num(d.totals.serverErrors)} failed.</p>
    <table><thead><tr><th>Call</th><th className="num">Times</th><th className="num">Failed</th><th className="num">Average</th><th className="num">Slowest</th></tr></thead><tbody>{d.routes.map(x => <tr key={x.route}><td className="mono">{x.route}</td><td className="num">{num(x.calls)}</td><td className="num">{num(x.serverErrors)}</td><td className="num">{x.avgMs} ms</td><td className="num">{x.maxMs} ms</td></tr>)}</tbody></table></>}</Got></Card>;
}

/* ---- Access page: wallet ---- */
export const WalletFix = () => <With perm="finance.write"><FixCard /></With>;
function FixCard() {
  const { Card } = KIT; const { busy, run, said } = useRun(); const [f, setF] = useState({ id: '', amount: '', reason: '' }); const [key, setKey] = useState(() => crypto.randomUUID());
  const set = (x: Partial<typeof f>) => { setF({ ...f, ...x }); setKey(crypto.randomUUID()); }; const n = Number(f.amount); const ok = f.id.trim() && Number.isInteger(n) && n !== 0 && f.reason.trim().length >= 5;      // one key per exact change: pressing again never corrects twice
  return <Card title="Correct a wallet entry"><p className="note">The old entry stays. A new one is added with the difference, for example -50.</p>{said}<div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Number of the entry" placeholder="Number of the entry" maxLength={40} value={f.id} onChange={e => set({ id: e.target.value })} />
    <input aria-label="Difference in credits" placeholder="Difference" style={{ width: 110 }} value={f.amount} onChange={e => set({ amount: e.target.value })} /><input aria-label="Reason" placeholder="Why" maxLength={300} value={f.reason} onChange={e => set({ reason: e.target.value })} />
    <button className="btn sm" disabled={busy || !ok} onClick={() => run(async () => { const r = await api<{ balance?: number }>(`/admin/wallet/entries/${encodeURIComponent(f.id.trim())}/correct`, { method: 'POST', body: { amount: n, reason: f.reason.trim(), idemKey: key } }); set({ id: '', amount: '', reason: '' }); return `Saved. They now have ${r.balance} credits.`; })}>Correct</button></div></Card>;
}
