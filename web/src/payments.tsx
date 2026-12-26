// Payments on the business website: what became of one, paying to LoopVib's own UPI ID (payDirectUpi, OFF), and the papers as files (invoicePdf, OFF): invoices, receipts, the month of the ad wallet.
import { useEffect, useState, type ReactNode } from 'react';
import qrcode from 'qrcode-generator';
import { api, download, when, type Advertiser } from './api';
import { istToday } from './companyModel';
import { hasReceipt, phaseOf, planRows, startsAgain, stillOpen, upiToPay, words, type Direct, type Seen } from './payState';
import { go } from './router';
import { qrPath } from './signinFlow';
import { SupportMail } from './supportMail';
import { AlertLogo, Field, FormError, useAction, useLoad } from './ui';

const rupees = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;

/** One file the server makes for this business. When it can't be made, the reason stays beside the button, with Try again. */
export function SaveFile({ path, name, children, small }: { path: string; name: string; children: ReactNode; small?: boolean }) {
  const a = useAction(); const get = () => void a.run(() => download(path, name));
  return <span className="savefile noprint"><button type="button" className={small ? 'btn btn--sm' : 'btn'} disabled={a.busy} onClick={get}>{a.busy ? 'Making the file…' : children}</button>
    {a.err && <span className="form-err small" role="alert"><AlertLogo />{a.err} <button type="button" className="btn btn--link btn--sm" onClick={get}>Try again</button></span>}</span>;
}
/** Papers as files are on (features.invoicePdf). */
export const usePapers = (): boolean => useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => c?.features?.invoicePdf === true).catch(() => false), []).data === true;

/** What this person paid for a plan, each with its receipt. The plan is theirs and not the business's, so nobody else in the team sees it. */
export function PlanPayments() {
  const on = usePapers(); const rows = planRows(useLoad(() => on ? api<{ orders: Seen[] }>('/me/orders?kind=subscription&limit=100').then(r => r.orders) : Promise.resolve([]), [on]).data ?? []); if (!rows.length) return null;
  return <div className="card" data-mscreen="PlanPayments"><h2>What you paid for plans</h2><div className="table-wrap"><table><thead><tr><th scope="col">When (IST)</th><th scope="col">Plan</th><th scope="col">Amount</th><th scope="col">State</th><th scope="col"><span className="sr">Receipt</span></th></tr></thead>
    <tbody>{rows.map(o => <tr key={o.id}><td className="nowrap">{when(o.at)}</td><td>{o.label}</td><td className="nowrap">{rupees(o.amount)}</td><td>{o.word ?? 'Paid'}</td><td>{hasReceipt(o) ? <SaveFile small path={`/me/invoices/${encodeURIComponent(o.id)}/pdf`} name={`loopvib-receipt-${o.id}.pdf`}>Receipt</SaveFile> : null}</td></tr>)}</tbody></table></div></div>;
}

export function WalletStatement() {
  const on = usePapers(); const [m, setM] = useState(istToday().slice(0, 7)); if (!on) return null;
  return <div className="card" data-mscreen="WalletStatement"><h2>Statement of your ad wallet</h2><p className="muted small">What the month began with, every payment and every cost, and what was left.</p>
    <div className="row row--field"><Field label="Month"><input type="month" value={m} max={istToday().slice(0, 7)} onChange={e => { if (e.target.value) setM(e.target.value); }} /></Field>
      {([['pdf', 'PDF'], ['xlsx', 'Excel'], ['csv', 'CSV']] as const).map(([k, n]) => <SaveFile key={m + k} path={`/business/billing/statement?month=${m}&fmt=${k}`} name={`ad-wallet-${m}.${k}`}>{n}</SaveFile>)}</div></div>;
}

/** Paying to LoopVib's own UPI ID: the code, then the 12 digits the UPI app shows. Our team compares them with the bank statement; nothing here says "paid". */
function UpiPay({ order, done }: { order: Seen; done: () => void }) {
  const given = order.direct!, again = given.utr === 'refused'; const [other, setOther] = useState<Direct | null>(null); const d = other ? { ...given, ...other } : given;
  const a = useAction(); const [utr, setUtr] = useState(''); const [payNow, setPayNow] = useState(!again); const id = encodeURIComponent(order.id);
  const qr = (() => { if (!payNow || !d.intent) return null; const q = qrcode(0, 'M'); q.addData(d.intent); q.make(); return qrPath(q.getModuleCount(), (y, x) => q.isDark(y, x)); })();
  return <div className="card" data-mscreen="UpiPay">
    {payNow ? <><h2>Pay {rupees(d.amount ?? order.amount)} with your UPI app</h2>
      {(d.accounts?.length ?? 0) > 1 && !given.utr && <Field label="Pay to"><select value={d.accounts!.find(x => x.upiId === d.upiId)?.id ?? ''} disabled={a.busy} onChange={e => { const to = e.target.value; void a.run(async () => setOther(await api<Direct>(`/me/orders/${id}/upi-account`, { method: 'POST', body: { id: to } }))); }}>{d.accounts!.map(x => <option key={x.id} value={x.id}>{x.name && x.name !== x.upiId ? `${x.name} · ${x.upiId}` : x.upiId}</option>)}</select></Field>}
      <p>To <b>{d.payee}</b>, <code>{d.upiId}</code></p>
      {qr && <svg role="img" aria-label={`UPI code to pay ${rupees(d.amount ?? order.amount)}`} viewBox={qr.box} shapeRendering="crispEdges" style={{ display: 'block', width: 208, maxWidth: '100%', margin: '12px 0', background: '#fff', borderRadius: 16 }}><path d={qr.d} fill="#0E1838" /></svg>}
      <p className="muted small">Scan it with any UPI app. Your UPI app asks for your PIN; we never do. On a phone you can also <a href={d.intent}>open your UPI app</a>.</p></>
      : <button type="button" className="btn btn--link" onClick={() => setPayNow(true)}>I haven’t paid yet</button>}
    <form onSubmit={e => { e.preventDefault(); void a.run(async () => { await api(`/me/orders/${id}/utr`, { method: 'POST', body: { utr } }); setUtr(''); done(); }); }}>
      <Field label="UTR (12 digits)" hint={again ? 'Look at this payment in your UPI app and type the number again.' : 'After you paid, your UPI app shows it as UTR or reference.'}><input value={utr} onChange={e => setUtr(e.target.value.replace(/\D/g, '').slice(0, 12))} inputMode="numeric" autoComplete="off" /></Field>
      <FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy || utr.length !== 12}>{a.busy ? 'Sending…' : 'Send UTR'}</button></form></div>;
}

/** Stops a payment that was begun and not paid, so another plan or amount can be chosen. Money sent for it already would have to be sent back by hand: said before the second tap. */
function CancelPay({ id, done }: { id: string; done: () => void }) {
  const a = useAction(); const [sure, setSure] = useState(false);
  if (!sure) return <button type="button" className="btn btn--link" onClick={() => setSure(true)}>Cancel this payment</button>;
  return <div className="card" role="group" aria-label="Cancel this payment"><p>Have you paid already? Then keep it: a cancelled payment can’t take your money any more, and we would have to send it back.</p>
    <div className="row"><button type="button" className="btn btn--danger" disabled={a.busy} onClick={() => void a.run(async () => { await api(`/me/orders/${encodeURIComponent(id)}/cancel`, { method: 'POST', body: {} }); done(); })}>{a.busy ? 'Cancelling…' : 'I haven’t paid, cancel it'}</button><button type="button" className="btn" disabled={a.busy} onClick={() => setSure(false)}>Keep it</button></div><FormError err={a.err} /></div>;
}

/** Shown after returning from the payment page. It never trusts the way back: the server says what became of the order, and the wallet says whether the money is there. */
export function PaymentResult({ refresh, adv }: { refresh: () => void; adv: Advertiser }) {
  const order = new URLSearchParams(location.hash.split('?')[1] ?? '').get('order') ?? (() => { try { return sessionStorage.getItem('vibeloop.adworks.pendingOrder'); } catch { return null; } })();
  const [o, setO] = useState<Seen | null>(null); const [n, setN] = useState(0); const papers = usePapers(); const at = `/me/orders/${encodeURIComponent(order ?? '')}`;
  useEffect(() => { let here = true; if (order) api<Seen>(at).then(x => { if (here) setO(x); }, () => {}); return () => { here = false; }; }, [order, at, n]);      // no answer: what was known stays
  const reopen = useAction(), look = useAction();
  const entry = adv.walletHistory?.find(e => e.orderId === order && e.kind === 'topup'), open = !!order && stillOpen(o, !!entry), p = phaseOf(o), w = words(o, entry ? entry.amount : null, rupees);
  // It looks again by itself: every 5 seconds for 2 minutes, and when the person comes back to this tab.
  useEffect(() => {
    if (!open) return; let k = 0; const again = () => { if (document.visibilityState === 'visible') setN(x => x + 1); };
    const t = window.setInterval(() => { if (k++ < 24) again(); else window.clearInterval(t); }, 5000); document.addEventListener('visibilitychange', again);
    return () => { window.clearInterval(t); document.removeEventListener('visibilitychange', again); };
  }, [open]);
  const waits = p === 'paid' && !entry && (o?.kind ?? 'ad_topup') === 'ad_topup'; useEffect(() => { if (waits) refresh(); }, [waits]);      // eslint-disable-line react-hooks/exhaustive-deps
  const check = () => void look.run(async () => { if (order && o) setO(await api<Seen>(`${at}/check`, { method: 'POST' })); refresh(); });
  const pay = () => void reopen.run(async () => { const r = await api<{ payUrl: string }>(`${at}/retry`, { method: 'POST' }); const win = window.open(r.payUrl, '_blank'); if (win) win.opener = null; else window.location.assign(r.payUrl); });
  const home = o?.kind === 'subscription' ? '/plan' : '/billing';
  return (
    <section data-mscreen="PaymentResult" className="page narrow">
      <div className="card" role="status" aria-live="polite"><h1>{w.title}</h1><p>{w.say}</p>{o?.back?.coming ? <p>{rupees(o.back.coming)} is on its way back to you.</p> : null}</div>
      {o && upiToPay(o) ? <UpiPay order={o} done={() => setN(n + 1)} /> : null}
      <div className="row">
        {open && !(o && upiToPay(o) && p === 'unpaid') && <button className="btn btn--primary" disabled={look.busy} onClick={check}>{look.busy ? 'Asking…' : 'Check again'}</button>}
        {open && o?.canRetry && <button className="btn" disabled={reopen.busy} onClick={pay}>Open payment again</button>}
        {waits && <button className="btn" onClick={refresh}>Refresh wallet</button>}
        {startsAgain(o) && !entry && <button className="btn btn--primary" onClick={() => go(home)}>Try again</button>}
        {papers && order && (entry || p === 'paid' || p === 'part_back' || p === 'back') && <SaveFile path={entry ? `/business/billing/receipts/${encodeURIComponent(order)}/pdf` : `/me/invoices/${encodeURIComponent(order)}/pdf`} name={`loopvib-receipt-${order}.pdf`}>Receipt (PDF)</SaveFile>}
        <button className="btn" onClick={() => go(home)}>{home === '/plan' ? 'Back to your plan' : 'Back to billing'}</button>
      </div>
      <FormError err={look.err ?? reopen.err} />
      {order && o?.canCancel && !entry && <CancelPay key={order} id={order} done={() => setN(n + 1)} />}
      {order && <p className="muted small">Order reference: <code>{order}</code>. Questions? <SupportMail subject={`Payment ${order}`} /></p>}
    </section>
  );
}
