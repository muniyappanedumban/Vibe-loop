/* Earn & Books (vlq #37): Mission Control pages for the creator-money ledger APIs. Needs finance.read (view) / finance.write (decide).
   - Monetization queue:  GET /admin/earn/creators?status=, POST /admin/earn/creators/{id} {status, note}
   - Creator liability:   GET /admin/books/liability (+ CSV)  — what we owe each creator right now
   - Creator statement:   GET /admin/books/statements/{creatorId}?month=YYYY-MM (+ CSV)
   - Settlement report:   GET /admin/books/settlement?fromMs&toMs&provider (+ CSV)
   Amounts from these APIs are paise (minor units). */
import { ask } from '../Ask';
import { useState } from 'react';
import { usePeriod } from '../period';
import { CreatorMoney, StoreAccess } from './StaffTools';
import { KIT } from '../App';
import { todayIST } from '../financeHome';
import { api, useApi, downloadCsv, useShows } from '../api';
import { codeWord } from '../plainWords';
import { PageActions } from '../PageHead';

const paise = (n: number) => '₹' + (n / 100).toLocaleString('en-IN', { minimumFractionDigits: n % 100 ? 2 : 0, maximumFractionDigits: 2 });
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
type Creator = { creatorId: string; handle: string; status: string; features: Record<string, boolean>; note: string; reviewedBy: string | null; at: number;
  followers: number; adult: boolean; twoFactor: boolean; accountAgeDays: number | null; members?: number; pausedNew?: boolean };
type Liab = { currency: string; total: number; count?: number; availableTotal?: number; pendingTotal?: number; payoutRequestedTotal?: number; creators: { creatorId: string; handle: string; available: number; pending: number; held: number; payoutRequested: number; owed: number; paidToDate: number; onHold: boolean }[] };
type Stmt = { creatorId: string; month: string; opening: number; closing: number; gross: number; commission: number; totalsByKind: Record<string, number>;
  lines: { date: string; kind: string; orderId: string; payoutId: string; gross: number; commission: number; tax: number; net: number; status: string; reference: string; note: string }[]; note: string };
type Settle = { orders: number; totals: { gross: number; refunded: number; creatorShare: number; platformNet: number }; rows: { orderId: string; paidAt: string; provider: string; kind: string; creatorId: string; gross: number; refunded: number; creatorShare: number; platformNet: number; status: string }[]; note: string };

export function EarnBooksPage() {
  const [tab, setTab] = useState<'queue' | 'liability' | 'statement' | 'settlement'>('queue');
  const tabs: [typeof tab, string][] = [['queue', 'Requests to earn'], ['liability', 'Owed to creators'], ['statement', 'Creator statement'], ['settlement', 'Settlement report']];
  return <>
    <div className="row" role="tablist" style={{ gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
      {tabs.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={'btn sm ' + (tab === k ? 'prism' : 'ghost')} onClick={() => setTab(k)}>{l}</button>)}
    </div>
    {tab === 'queue' && <Queue />}
    {tab === 'statement' && <><CreatorMoney /><StoreAccess /></>}
    {tab === 'liability' && <Liability />}
    {tab === 'statement' && <Statement />}
    {tab === 'settlement' && <Settlement />}
  </>;
}

function Queue() {
  const { Gate, Card, Pill } = KIT;
  const [status, setStatus] = useState('pending');
  const r = useApi<Creator[]>(`/admin/earn/creators${status ? '?status=' + status : ''}`);
  const [busy, setBusy] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const decide = async (c: Creator, s: 'approved' | 'rejected' | 'suspended') => {
    const note = await ask(s === 'approved' ? 'Note to the creator (optional)' : 'Reason (shown to the creator)') ?? null;
    if (note === null) return;
    setBusy(c.creatorId); setMsg(null);
    try { await api(`/admin/earn/creators/${c.creatorId}`, { method: 'POST', body: { status: s, note } }); setMsg(`${c.handle}: ${s}`); r.reload(); }
    catch (e: any) { setMsg(e?.message ?? 'Failed'); } finally { setBusy(''); }
  };
  const sum = useApi<{ members: number; creators: number; paused: number }>('/admin/earn/members');
  const pause = async (c: Creator) => {
    const reason = (await ask(c.pausedNew ? `Why may ${c.handle} have new members again? They read it.` : `Why can’t ${c.handle} have new members? They read it.`))?.trim(); if (reason === undefined) return;
    if (reason.length < 3) { setMsg('Give a reason (3 characters or more).'); return; }
    setBusy(c.creatorId); setMsg(null);
    try { await api(`/admin/earn/creators/${c.creatorId}/members`, { method: 'POST', body: { paused: !c.pausedNew, reason } }); setMsg('Saved successfully.'); r.reload(); sum.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(''); }
  };
  return <Card title="Requests to start earning" extra={<select aria-label="status filter" value={status} onChange={e => setStatus(e.target.value)}>
    {['pending', 'approved', 'rejected', 'suspended', ''].map(x => <option key={x || 'all'} value={x}>{x ? codeWord(x) : 'All'}</option>)}</select>}>
    <p className="note">Creators apply from the app (Earn → Monetization). Nothing is switched on from follower counts alone. Teens can't be approved, and the server refuses it.</p>
    {sum.data ? <p className="note">{sum.data.members.toLocaleString('en-IN')} running memberships at {sum.data.creators.toLocaleString('en-IN')} creators. {sum.data.paused.toLocaleString('en-IN')} can’t take new members now (paused).</p> : null}
    {msg && <p className="note" role="status">{msg}</p>}
    <Gate rs={[r]}>{() => <table className="stack"><thead><tr><th>Creator</th><th>Asked for</th><th>Checks</th><th>Followers</th><th>Status</th><th>Applied</th><th /></tr></thead><tbody>
      {r.data!.map(c => <tr key={c.creatorId}><td className="mono">{c.handle}</td>
        <td data-l="Asked for">{Object.entries(c.features || {}).filter(([, v]) => v).map(([k]) => k).join(', ') || '—'}</td>
        <td>{c.adult ? <Pill tone="mint">18+</Pill> : <Pill tone="red">age?</Pill>} {c.twoFactor ? <Pill tone="mint">2FA</Pill> : <Pill tone="amber">no 2FA</Pill>} {c.accountAgeDays != null && <small className="muted">{c.accountAgeDays} d old</small>}</td>
        <td className="num" data-l="Followers">{c.followers}{c.members ? <small className="muted"> · {c.members} members</small> : null}</td><td><Pill tone={c.status === 'approved' ? 'mint' : c.status === 'pending' ? 'amber' : 'red'}>{c.status}</Pill>{c.reviewedBy && <small className="muted"> by {c.reviewedBy}</small>}</td>
        <td className="muted" data-l="Applied">{when(c.at)}</td>
        <td className="r"><div className="row end">
          {c.status !== 'approved' && <button className="btn sm prism" disabled={!!busy || !c.adult} onClick={() => decide(c, 'approved')}>Approve</button>}
          {c.status === 'pending' && <button className="btn sm ghost" disabled={!!busy} onClick={() => decide(c, 'rejected')}>Reject</button>}
          {c.status === 'approved' && <button className="btn sm danger" disabled={!!busy} onClick={() => decide(c, 'suspended')}>Suspend</button>}
          {c.status === 'approved' || c.pausedNew ? <button className="btn sm ghost" disabled={!!busy} onClick={() => pause(c)}>{c.pausedNew ? 'Allow new members' : 'Pause new members'}</button> : null}
        </div></td></tr>)}
      {!r.data!.length && <tr><td colSpan={7} className="empty">No applications{status ? ` with status ${status}` : ''}.</td></tr>}
    </tbody></table>}</Gate>
  </Card>;
}

function Liability() {
  const { Gate, Card, Kpi, Pill } = KIT;
  const r = useApi<Liab>('/admin/books/liability?limit=200');
  const [err, setErr] = useState<string | null>(null);
  return <Gate rs={[r]}>{() => <>
    <div className="kpis"><Kpi label="Owed to creators" value={paise(r.data!.total)} sub={`${r.data!.count ?? r.data!.creators.length} creators`} />
      <Kpi label="Available now" value={paise(r.data!.availableTotal ?? r.data!.creators.reduce((a, c) => a + c.available, 0))} />
      <Kpi label="Pending (refund window)" value={paise(r.data!.pendingTotal ?? r.data!.creators.reduce((a, c) => a + c.pending, 0))} />
      <Kpi label="Payouts requested" value={paise(r.data!.payoutRequestedTotal ?? r.data!.creators.reduce((a, c) => a + c.payoutRequested, 0))} /></div>
    <Card title="Owed to creators" extra={<><PageActions><button className="btn sm ghost" onClick={() => downloadCsv('/admin/books/liability?format=csv&limit=1000', 'creator-liability.csv').catch(e => setErr(e.message))}>Download CSV</button></PageActions> <button className="btn sm ghost" onClick={() => downloadCsv('/admin/books/liability?format=xlsx&limit=1000', 'creator-liability.xlsx').catch(e => setErr(e.message))}>Excel</button></>}>
      {err && <p className="note">{err}</p>}
      <table><thead><tr><th>Creator</th><th className="r">Available</th><th className="r">Pending</th><th className="r">Held</th><th className="r">Requested</th><th className="r">Owed</th><th className="r">Paid to date</th><th /></tr></thead><tbody>
        {r.data!.creators.map(c => <tr key={c.creatorId}><td className="mono">{c.handle || c.creatorId}</td><td className="r num">{paise(c.available)}</td><td className="r num">{paise(c.pending)}</td>
          <td className="r num">{paise(c.held)}</td><td className="r num">{paise(c.payoutRequested)}</td><td className="r num"><b>{paise(c.owed)}</b></td><td className="r num">{paise(c.paidToDate)}</td>
          <td>{c.onHold && <Pill tone="red">payout hold</Pill>}</td></tr>)}
        {!r.data!.creators.length && <tr><td colSpan={8} className="empty">Nothing owed right now.</td></tr>}
      </tbody></table>
    </Card></>}</Gate>;
}

function Statement() {
  const { Card, Kpi } = KIT;
  const [cid, setCid] = useState(''); const [month, setMonth] = useState(todayIST().slice(0, 7));
  const [s, setS] = useState<Stmt | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const path = `/admin/books/statements/${encodeURIComponent(cid.trim())}?month=${month}`; useShows(s ? path : null);
  const load = async () => {
    if (!cid.trim()) return setErr('Enter a creator id (from Owed to creators or People)');
    setBusy(true); setErr(null);
    try { setS(await api<Stmt>(path)); } catch (e: any) { setS(null); setErr(e?.message ?? 'Could not load'); } finally { setBusy(false); }
  };
  return <Card title="Creator statement">
    <div className="row"><input aria-label="creator id" placeholder="Creator id (usr_…)" value={cid} onChange={e => setCid(e.target.value)} />
      <input aria-label="month" type="month" value={month} onChange={e => setMonth(e.target.value)} />
      <button className="btn sm prism" disabled={busy} onClick={load}>Show</button>
      {s && <button className="btn sm ghost" onClick={() => downloadCsv(path + '&format=csv', `statement-${s.creatorId}-${s.month}.csv`).catch(e => setErr(e.message))}>Download CSV</button>}
      {s && <button className="btn sm ghost" onClick={() => downloadCsv(path + '&format=xlsx', `statement-${s.creatorId}-${s.month}.xlsx`).catch(e => setErr(e.message))}>Excel</button>}</div>
    {err && <p className="note">{err}</p>}
    {s && <>
      <div className="kpis mt"><Kpi label="Opening" value={paise(s.opening)} /><Kpi label="Gross" value={paise(s.gross)} /><Kpi label="Fees" value={paise(s.commission)} /><Kpi label="Closing" value={paise(s.closing)} /></div>
      <table className="mt"><thead><tr><th>Date</th><th>Kind</th><th>Order / payout</th><th className="r">Gross</th><th className="r">Fee</th><th className="r">Tax</th><th className="r">Net</th><th>Status</th></tr></thead><tbody>
        {s.lines.map((l, i) => <tr key={i}><td className="muted">{l.date}</td><td>{codeWord(l.kind)}</td><td className="mono">{l.orderId || l.payoutId || '—'}</td><td className="r num">{paise(l.gross)}</td>
          <td className="r num">{paise(l.commission)}</td><td className="r num">{paise(l.tax)}</td><td className="r num">{paise(l.net)}</td><td>{codeWord(l.status)}</td></tr>)}
        {!s.lines.length && <tr><td colSpan={8} className="empty">No activity in {s.month}.</td></tr>}
      </tbody></table>
      <p className="note">{s.note}</p></>}
  </Card>;
}

function Settlement() {
  const { Card, Kpi } = KIT;
  const today = todayIST();      // days are India's days, as on every bill
  const [{ from, to }, setP] = usePeriod({ from: today.slice(0, 8) + '01', to: today }); const setFrom = (v: string) => setP({ from: v }), setTo = (v: string) => setP({ to: v });
  const [provider, setProvider] = useState(''); const [s, setS] = useState<Settle | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const fromMs = Date.parse(from + 'T00:00:00+05:30'), toMs = Date.parse(to + 'T00:00:00+05:30') + 86_400_000;
  const path = `/admin/books/settlement?fromMs=${fromMs}&toMs=${toMs}${provider ? '&provider=' + provider : ''}`; useShows(s ? path : null);
  const load = async () => { setBusy(true); setErr(null); try { setS(await api<Settle>(path)); } catch (e: any) { setS(null); setErr(e?.message ?? 'Could not load'); } finally { setBusy(false); } };
  return <Card title="Settlement report (live paid orders)">
    <div className="row"><input aria-label="from date" type="date" value={from} onChange={e => setFrom(e.target.value)} /><input aria-label="to date" type="date" value={to} onChange={e => setTo(e.target.value)} />
      <select aria-label="provider" value={provider} onChange={e => setProvider(e.target.value)}><option value="">All providers</option><option value="razorpay">Razorpay</option><option value="cashfree">Cashfree</option><option value="phonepe">PhonePe</option><option value="paytm">Paytm</option><option value="payu">PayU</option></select>
      <button className="btn sm prism" disabled={busy} onClick={load}>Run</button>
      {s && <button className="btn sm ghost" onClick={() => downloadCsv(path + '&format=csv', `settlement-${from}-${to}.csv`).catch(e => setErr(e.message))}>Download CSV</button>}
      {s && <button className="btn sm ghost" onClick={() => downloadCsv(path + '&format=xlsx', `settlement-${from}-${to}.xlsx`).catch(e => setErr(e.message))}>Excel</button>}</div>
    {err && <p className="note">{err}</p>}
    {s && <>
      <div className="kpis mt"><Kpi label="Orders" value={String(s.orders)} /><Kpi label="Gross" value={paise(s.totals.gross)} /><Kpi label="Refunded" value={paise(s.totals.refunded)} />
        <Kpi label="Creator share" value={paise(s.totals.creatorShare)} /><Kpi label="Platform net" value={paise(s.totals.platformNet)} /></div>
      <table className="mt"><thead><tr><th>Paid</th><th>Order</th><th>Provider</th><th>Kind</th><th className="r">Gross</th><th className="r">Refunded</th><th className="r">Creator</th><th className="r">Platform</th><th>Status</th></tr></thead><tbody>
        {s.rows.slice(0, 500).map(o => <tr key={o.orderId}><td className="muted">{o.paidAt}</td><td className="mono">{o.orderId}</td><td>{codeWord(o.provider)}</td><td>{codeWord(o.kind)}</td><td className="r num">{paise(o.gross)}</td>
          <td className="r num">{paise(o.refunded)}</td><td className="r num">{paise(o.creatorShare)}</td><td className="r num">{paise(o.platformNet)}</td><td>{codeWord(o.status)}</td></tr>)}
        {!s.rows.length && <tr><td colSpan={9} className="empty">No live paid orders in this window (test-mode and demo orders are excluded).</td></tr>}
      </tbody></table>{s.rows.length > 500 ? <p className="small muted">The first 500 of {s.rows.length} are shown; the totals count all of them.</p> : null}
      <p className="note">{s.note}</p></>}
  </Card>;
}
