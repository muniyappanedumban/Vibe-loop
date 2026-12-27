/* R135 §8: outcome billing on the campaign page: pay per lead / install / download bid, the billed outcomes list with disputes,
   and the report's outcome cards. Shown only while features.adsOutcomeBilling is on; the server answers 404 while it is off,
   which shows an honest "not available". Rules in outcomeModel.ts. */
import { FULL_BID_NOTE } from './outcomeModel';
import { useState } from 'react';
import { api, ApiError, rupees, type Report } from './api';
import { Empty, ErrorBox, Field, FormError, Loading, Stat, useAction, useLoad } from './ui';
import { BID_LABEL, KIND_TEXT, STATUS_PILL, bidMinimum, DUP_TEXT, canDispute, disputeDays, dupReason, possibleDuplicates, shownTotals, isOutcomeBid, mergeEvents, offeredBids, isMoreBid, moreBidsOn, MORE_NOTE, outcomeBillingOn, outcomesOf, reasonProblem,
  type BidType, type BillingEvent } from './outcomeModel';

type Cfg = { features?: Record<string, unknown>; limits?: Record<string, unknown>; prices?: Record<string, unknown> } | null;
type Bid = { bidType: BidType; maxBid: number; freqCapPerDay: number; pacing: 'even' | 'asap'; bidMin?: Record<string, unknown> };
const notThere = (e: unknown) => e instanceof ApiError && (e.status === 404 || e.status === 405 || e.status === 501);
const num = (n: number) => n.toLocaleString('en-IN');

export function OutcomeBilling({ c }: { c: Report }) {
  const cfg = useLoad<Cfg>(() => api<Cfg>('/app-config').catch(() => null), []);
  const open = !['completed', 'cancelled', 'rejected', 'archived'].includes(c.status);
  if (!outcomeBillingOn(cfg.data?.features) && moreBidsOn(cfg.data?.features) && open) return <OutcomeBid id={c.id} cfg={cfg.data} />;
  if (!outcomeBillingOn(cfg.data?.features)) return null;
  return (<div data-mscreen="OutcomeBilling">
    <OutcomeCards report={c} />
    {open && <OutcomeBid id={c.id} cfg={cfg.data} />}
    <BilledOutcomes id={c.id} days={disputeDays(cfg.data?.limits)} outcomes={outcomesOf(c)} />
  </div>);
}

function OutcomeCards({ report }: { report: Report }) {
  const o = outcomesOf(report);
  if (!o) return null;
  return (<><h2>Outcomes</h2><div className="stats">
    <Stat label="Leads" value={num(o.leads)} /><Stat label="App installs" value={num(o.installs)} /><Stat label="Downloads" value={num(o.downloads)} />
    <Stat label="Billed for outcomes" value={rupees(o.billed)} />{o.refunded > 0 && <Stat label="Refunded outcomes" value={rupees(o.refunded)} />}
  </div></>);
}

function OutcomeBid({ id, cfg }: { id: string; cfg: Cfg }) {
  const q = useLoad(() => api<Bid>(`/business/campaigns/${id}/bid`).catch(e => { if (notThere(e)) return null; throw e; }), [id]);
  const [type, setType] = useState<BidType | null>(null); const [price, setPrice] = useState('');
  const a = useAction(); const [saved, setSaved] = useState(false);
  if (q.loading && !q.data) return <Loading rows={1} label="Loading the price setting" />;
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (!q.data) return null;
  const b = q.data; const t = type ?? b.bidType;
  const min = isOutcomeBid(t) ? bidMinimum(t, b.bidMin, cfg?.prices) : null;
  const paise = Math.round(Number(price || b.maxBid / 100) * 100);
  const ok = Number.isFinite(paise) && paise > 0;
  return (
    <form className="card" onSubmit={e => { e.preventDefault(); if (!ok) return; setSaved(false);
      a.run(async () => { const now = await api<Bid>(`/business/campaigns/${id}/bid`);      // the daily limit may have changed on this page since
        await api(`/business/campaigns/${id}/bid`, { method: 'PUT', body: { ...now, bidMin: undefined, bidType: t, maxBid: paise } }); setPrice(''); setType(null); setSaved(true); q.reload(); }); }}>
      <h2>How you pay</h2>
      <Field label="Pay for"><select value={t} onChange={e => { setType(e.target.value as BidType); setSaved(false); }}>
        {offeredBids(cfg?.features, b.bidType).map(x => <option key={x} value={x}>{BID_LABEL[x]}</option>)}</select></Field>
      <Field label={isOutcomeBid(t) ? `You pay per ${t === 'cpl' ? 'lead' : t === 'cpi' ? 'install' : 'download'} (₹)` : t === 'day' || t === 'dur' ? 'Price (₹)' : t === 'cpa' ? 'You pay per action (₹)' : 'Highest bid (₹)'}
        hint={[min != null ? `LoopVib's minimum: ${rupees(min)}.` : '', isOutcomeBid(t) ? FULL_BID_NOTE : '', isMoreBid(t) ? MORE_NOTE[t] : ''].filter(Boolean).join(' ') || undefined}>
        <input type="number" min={0} step="0.01" inputMode="decimal" value={price || String(b.maxBid / 100)} onChange={e => { setPrice(e.target.value); setSaved(false); }} aria-invalid={!ok} /></Field>
      {isOutcomeBid(t) && <p className="muted small">You are charged only for each counted {t === 'cpl' ? 'lead' : t === 'cpi' ? 'install' : 'download'}, once. You can dispute a charge from the list below.</p>}
      <FormError err={a.err} />{saved && <p className="muted small" role="status">Saved.</p>}
      <button className="btn" disabled={a.busy || !ok || (t === b.bidType && paise === b.maxBid)}>Save</button>
    </form>
  );
}

type Page = { items: BillingEvent[]; next: number | string | null; totals?: unknown };
const eventsPage = (id: string, after: number | string | null) =>
  api<Page>(`/business/campaigns/${id}/billing-events?${after != null ? `after=${encodeURIComponent(String(after))}&` : ''}limit=200`)
    .catch(e => { if (notThere(e)) return null; throw e; });

function BilledOutcomes({ id, days, outcomes }: { id: string; days: number; outcomes: { billed?: unknown; refunded?: unknown } | null }) {
  const q = useLoad<Page | null>(() => eventsPage(id, null).then(p => p && { items: mergeEvents([], p.items ?? []), next: p.next ?? null, totals: p.totals }), [id]);
  const more = useAction(); const [msg, setMsg] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null);
  const loadMore = (pg: Page) => more.run(async () => { const r = await eventsPage(id, pg.next); if (r) q.setData({ items: mergeEvents(pg.items, r.items ?? []), next: r.next !== pg.next ? r.next ?? null : null, totals: r.totals ?? pg.totals }); });
  const now = Date.now();
  if (!q.error && !q.loading && !q.data) return null;
  return (<>
    <h2>Billed outcomes</h2>
    {q.error ? <FormError err={q.error.message} /> : q.loading && !q.data ? <Loading rows={2} label="Loading billed outcomes" />
    : !q.data ? null
    : !q.data.items.length ? <Empty title="No billed outcomes yet">Each lead, install or download you are charged for appears here once.</Empty> : (() => {
      const pg = q.data; const t = shownTotals(pg.items, pg.totals, outcomes); const dups = possibleDuplicates(pg.items);
      return (<>
        <p className="muted small">{num(t.count)} shown · billed {rupees(t.billed)}{t.refunded ? ` · refunded ${rupees(t.refunded)}` : ''}{t.fromServer ? '' : ' (added up from the rows shown)'}{dups.size ? ` · ${dups.size} marked as possible duplicate charge` : ''}. You can dispute a charge within {days} days.</p>
        <div className="table-wrap"><table><thead><tr><th scope="col">When</th><th scope="col">Outcome</th><th scope="col">Reference</th><th scope="col">Amount</th><th scope="col">Status</th><th scope="col">Action</th></tr></thead>
          <tbody>{pg.items.map(e => { const [txt, tone] = STATUS_PILL[e.status] ?? [e.status, 'muted'];
            return <tr key={e.id}><td>{new Date(e.at).toLocaleString('en-IN')}</td><td>{KIND_TEXT[e.kind] ?? e.kind}</td><td className="small">{e.ref}</td><td>{rupees(e.amount)}</td>
              <td><span className={`pill pill--${tone}`}>{txt}</span>{dups.has(e.id) && <> <span className="pill pill--warn">{DUP_TEXT}</span></>}</td>
              <td>{canDispute(e, now, days, dups.has(e.id)) && (open === e.id ? <Dispute cid={id} e={e} initial={dups.has(e.id) ? dupReason(e.dedupKey) : ''} done={m => { setOpen(null); setMsg(m); q.reload(); }} cancel={() => setOpen(null)} />
                : <button className="btn btn--link" onClick={() => { setOpen(e.id); setMsg(null); }}>Dispute</button>)}</td></tr>; })}</tbody></table></div>
        {pg.next != null && <p><button className="btn" disabled={more.busy} aria-busy={more.busy} onClick={() => loadMore(pg)}>{more.busy ? 'Loading…' : 'Load more'}</button></p>}
        <FormError err={more.err} /></>);
    })()}
    {msg && <p className="notice" role="status">{msg}</p>}
  </>);
}

function Dispute({ cid, e, initial, done, cancel }: { cid: string; e: BillingEvent; initial: string; done: (msg: string) => void; cancel: () => void }) {
  const [reason, setReason] = useState(initial); const a = useAction();
  const problem = reasonProblem(reason);
  return (
    <form onSubmit={ev => { ev.preventDefault(); if (problem) return;
      a.run(async () => {
        try { await api(`/business/campaigns/${cid}/billing-events/${e.id}/dispute`, { method: 'POST', body: { reason: reason.trim() } }); done('Dispute sent. We will look at it and tell you the result.'); }
        catch (x) { if (x instanceof ApiError && x.status === 409) { done('This charge changed meanwhile (it may already be disputed or past the window). The list is refreshed.'); return; } throw x; }
      }); }}>
      <Field label="Why is this charge wrong?" hint={`${reason.trim().length}/300, at least 10`}><textarea value={reason} maxLength={300} rows={2} onChange={x => setReason(x.target.value)} aria-invalid={!!reason && !!problem} /></Field>
      {reason && problem && <p className="muted small">{problem}</p>}<FormError err={a.err} />
      <button className="btn btn--primary" disabled={a.busy || !!problem}>Send dispute</button> <button type="button" className="btn btn--link" onClick={cancel}>Cancel</button>
    </form>
  );
}
