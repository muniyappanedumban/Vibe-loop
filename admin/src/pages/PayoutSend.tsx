/* Sends ONE approved payout. Shown only when the owner switched the screen on; that switch hides this screen, it doesn't block the API.
   GET/PUT /admin/payouts/send-screen[?pid=], POST /admin/payouts/{id}/send, …/paid and …/failed. Never a list, never more than one.
   Tax held back (payoutTax, OFF): the creator gets `net`, and `net` is what is typed, sent and compared; `amount` leaves their balance. */
import { Off } from '../TurnOn';
import { sure } from '../Ask';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { ApiError, ApprovalPending, api, useApi } from '../api';
import { codeWord } from '../plainWords';

type Prov = { name: string; configured: boolean; mode: 'test' | 'live' | null };
type Info = { on: boolean; live: boolean; providers: Prov[]; payout?: { id: string; amount: number; tax?: number; net?: number; status: string; creator: string; kyc: string; hold: { reason: string; by: string; at: number } | null; dispute: { id: string; amount: number; at: number } | null; waits: boolean;
  transfer: { provider: string; ref: string | null; status: string; error: string; sentBy: string; at: number; settledAt: number | null } | null } };
const NAME: Record<string, string> = { razorpayx: 'RazorpayX', cashfreePayouts: 'Cashfree Payouts', sandbox: 'Sandbox (no money)' };
const rs = (n: number) => `₹${n.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const sent = (p: { amount: number; net?: number }) => p.net ?? p.amount;
const taxSay = (p: { amount: number; tax?: number }) => p.tax ? ` ${rs(p.tax)} of the ${rs(p.amount)} is tax (TDS) held back.` : '';
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) + ' IST';

type Live = { live: boolean; gateways: { name: string; set: boolean; webhookSet: boolean; mode: 'test' | 'live' | null; source: 'server' | 'admin' | null }[] };
/** Taking real money from customers: are the keys there, test or live, and the owner's switch (OFF until the owner activates a payment company). Keys are never shown. */
export function PayLive() {
  const { ApiErr } = KIT; const q = useApi<Live>('/admin/money/live'); const me = useApi<{ role: string }>('/admin/me/permissions'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (q.error) return <ApiErr msg={q.error} off={q.off} retry={q.reload} />;
  if (!q.data) return q.error ? <Off r={q} /> : <p className="muted" role="status">Loading…</p>;
  const set = async (on: boolean) => { if (on && !(await sure('Allow live payments? Customers will then pay real money when live keys are set.'))) return; setBusy(true); setMsg('');
    try { await api('/admin/money/live', { method: 'PUT', body: { on } }); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="banner"><p><b>Customer payments</b></p>
    {q.data.gateways.map(g => <p key={g.name}>{({ razorpay: 'Razorpay', cashfree: 'Cashfree', phonepe: 'PhonePe', paytm: 'Paytm', payu: 'PayU' } as Record<string, string>)[g.name] ?? g.name}: {g.set ? `keys set (${g.source === 'server' ? 'server secrets' : 'saved in admin'}), ${g.mode === 'live' ? 'LIVE: real money' : 'test: no real money'}, webhook secret ${g.webhookSet ? 'set' : 'not set'}` : 'keys not set'}.</p>)}
    <p>Taking real money is {q.data.live ? <b>ALLOWED by the owner</b> : 'refused by the server until the owner allows it'}.</p>
    {q.data.live ? <button className="btn sm" disabled={busy} onClick={() => set(false)}>Stop live payments</button> : me.data?.role === 'owner' ? <a className="btn sm ghost" href="#/finance">Open Payments</a> : null}
    {msg ? <p role="alert">{msg}</p> : null}</div>;
}

/** What is true about sending here, instead of a fixed sentence. */
export function PayoutRail() {
  const { ApiErr } = KIT; const q = useApi<Info>('/admin/payouts/send-screen'); const me = useApi<{ role: string }>('/admin/me/permissions'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (q.error) return <ApiErr msg={q.error} off={q.off} retry={q.reload} />;
  if (!q.data) return q.error ? <Off r={q} /> : <p className="muted" role="status">Loading…</p>;
  const on = q.data.providers.filter(p => p.configured);
  const live = async (v: boolean) => { setBusy(true); setMsg(''); try { await api('/admin/payouts/live', { method: 'PUT', body: { on: v } }); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const set = async (v: boolean) => { setBusy(true); setMsg(''); try { await api('/admin/payouts/send-screen', { method: 'PUT', body: { on: v } }); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <><PayLive /><div className="banner"><p>{on.length ? `Set up for payouts: ${on.map(p => `${NAME[p.name] ?? p.name} (${p.mode === 'live' ? 'LIVE: real money' : 'test: no real money'})`).join(', ')}.` : 'No payout provider is set up, so nothing can be sent.'} Approving a payout doesn’t send it.</p>
    <p>The send screen is {q.data.on ? 'shown' : 'hidden'}. This only shows or hides it.</p>
    <p>Sending real money is {q.data.live ? <b>ALLOWED by the owner</b> : 'refused by the server until the owner allows it'}.</p>
    {me.data?.role === 'owner' ? <button className="btn sm ghost" disabled={busy} onClick={() => set(!q.data!.on)}>{q.data.on ? 'Hide the send screen' : 'Show the send screen'}</button> : null}{q.data.live && me.data ? <button className="btn sm" disabled={busy} onClick={() => live(false)}>Refuse live payouts again</button> : me.data?.role === 'owner' ? <button className="btn sm ghost" disabled={busy} onClick={async () => await sure('Allow sending REAL money to creators? Finance staff can then send approved payouts.') && live(true)}>Allow live payouts</button> : null}{msg ? <p role="alert">{msg}</p> : null}</div></>;
}

/** Only what OUR server clearly answered. A proxy's own 502, a timeout or a lost connection has no code and is never a no. */
function saysNo(e: unknown): { bad: boolean; text: string } | null {
  if (!(e instanceof ApiError)) return null;
  if (e.code === 'payout_refused') return { bad: true, text: `Refused, nothing was sent: ${e.message}` };
  if (e.code === 'payouts_stopped') return { bad: true, text: e.message };
  if (e.status === 409) return { bad: true, text: `This click sent nothing: ${e.message}` };
  return [400, 401, 403, 404, 422, 429].includes(e.status) ? { bad: true, text: `Not accepted, this click sent nothing: ${e.message}` } : null;
}

/** The second person confirms a send the same way: creator and amount typed, hold and dispute in view. */
export function SendConfirm({ pid, provider, onOk }: { pid: string; provider: string; onOk: (ok: boolean) => void }) {
  const q = useApi<Info>(`/admin/payouts/send-screen?pid=${encodeURIComponent(pid)}`); const [who, setWho] = useState(''); const [amt, setAmt] = useState(''); const p = q.data?.payout;
  const ready = !!p && !q.error && !p.waits && p.status === 'approved' && q.data!.providers.some(x => x.name === provider && x.configured && (x.mode !== 'live' || q.data!.live));
  const good = ready && who.trim() === p!.creator && amountIs(amt, sent(p!));
  useEffect(() => { onOk(good); return () => onOk(false); }, [good]);   // what is typed HERE and now: not on mount, not after leaving, not without the payout
  if (q.error) return <p role="alert">Couldn’t load this payout, so it can’t be approved here: {q.error} <button className="btn sm ghost" onClick={q.reload}>Try again</button></p>;
  if (!p) return <p className="muted">Loading the payout…</p>;
  const mode = q.data!.providers.find(x => x.name === provider && x.configured)?.mode;
  return <div className="small"><p>Approving SENDS {rs(sent(p))} to {p.creator} with {NAME[provider] ?? provider} ({mode === 'live' ? 'LIVE: real money' : mode === 'test' ? 'test' : 'not set up now'}).{taxSay(p)} The payout is {codeWord(p.status)}.</p>
    {p.hold ? <p role="alert"><b>Payouts on hold: {p.hold.reason}, since {when(p.hold.at)} ({p.hold.by}).</b></p> : null}{p.dispute ? <p role="alert"><b>Open dispute {p.dispute.id}, since {when(p.dispute.at)}.</b></p> : null}
    <input aria-label={`Type the creator ${p.creator}`} placeholder={`Type ${p.creator}`} value={who} autoComplete="off" onChange={e => setWho(e.target.value)} />
    <input aria-label="Type the amount in rupees" placeholder={`Type ${sent(p).toFixed(2)}`} inputMode="decimal" value={amt} autoComplete="off" onChange={e => setAmt(e.target.value)} />{!ready ? <p role="alert">{p.waits ? 'It can’t be sent: it waits until the hold and the dispute are over.' : p.status !== 'approved' ? `It can’t be sent: the payout is ${p.status}.` : 'This provider isn’t set up now, so it can’t be sent.'}</p> : null}</div>;
}
const amountIs = (s: string, want: number) => /^\d{1,9}(\.\d{1,2})?$/.test(s.trim()) && Math.round(Number(s) * 100) === Math.round(want * 100);

export function PayoutSend({ id, close, changed }: { id: string; close: () => void; changed: () => void }) {
  const { Card, ApiErr } = KIT; const q = useApi<Info>(`/admin/payouts/send-screen?pid=${encodeURIComponent(id)}`);
  const [prov, setProv] = useState(''); const [who, setWho] = useState(''); const [amt, setAmt] = useState(''); const [utr, setUtr] = useState(''); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false); const [done, setDone] = useState<{ bad: boolean; text: string } | null>(null);
  if (q.error && !q.data) return <Card title={id}><ApiErr msg={q.error} off={q.off} retry={q.reload} /><button className="btn sm ghost" onClick={close}>Close</button></Card>;
  const p = q.data?.payout; if (!q.data || !p) return <Card title={id}><p className="muted">Loading…</p></Card>;
  const sel = q.data.providers.find(x => x.name === prov); const okWho = who.trim() === p.creator; const okAmt = amountIs(amt, sent(p));
  const send = async () => { setBusy(true); setDone(null);
    try { const r = await api<{ status: string; ref?: string | null }>(`/admin/payouts/${encodeURIComponent(id)}/send`, { method: 'POST', body: { provider: prov } });
      setDone(r.status === 'paid' ? { bad: false, text: `Carried out: paid, reference ${r.ref ?? 'not given'}.` } : r.status === 'failed' ? { bad: true, text: 'Refused: the provider failed it. The amount is back in the creator’s balance.' } : { bad: false, text: `Handed to the provider, not paid yet (${r.status}). Its notice settles it.` }); }
    catch (e) { setDone(e instanceof ApprovalPending ? { bad: false, text: `${e.message} Nothing has been sent yet.` } : saysNo(e) ?? { bad: true, text: `Unclear: ${(e as Error).message} The money may have been sent. Don’t send it another way before the provider’s dashboard has been checked.` }); }
    finally { setBusy(false); setWho(''); setAmt(''); q.reload(); changed(); } };
  const unclear = p.status === 'processing' && !p.transfer?.ref;
  const mark = async () => { setBusy(true); setDone(null);
    try { await api(`/admin/payouts/${encodeURIComponent(id)}/paid`, { method: 'POST', body: { reference: utr.trim() } }); setDone({ bad: false, text: 'Marked paid.' }); }
    catch (e) { setDone(e instanceof ApprovalPending ? { bad: false, text: `${e.message} Nothing is marked yet.` } : { bad: true, text: `Not marked: ${(e as Error).message}` }); }
    finally { setBusy(false); q.reload(); changed(); } };
  const back = async () => { if (!await sure(`Put ${rs(p.amount)} back into the balance of ${p.creator}? ${p.status === 'paid' ? 'Do this only when the bank shows that the money came back.' : 'Do this only when nothing was sent.'}`)) return; setBusy(true); setDone(null);
    try { await api(`/admin/payouts/${encodeURIComponent(id)}/failed`, { method: 'POST', body: { reason: why.trim() } }); setWhy(''); setDone({ bad: false, text: `Noted. ${rs(p.amount)} is back in the creator’s balance, and they were told why.` }); }
    catch (e) { setDone(e instanceof ApprovalPending ? { bad: false, text: `${e.message} Nothing has changed yet.` } : { bad: true, text: `Not noted: ${(e as Error).message}` }); }
    finally { setBusy(false); q.reload(); changed(); } };
  return <Card title={`Send payout ${p.id}`} extra={<button className="btn sm ghost" onClick={close}>Close</button>}>
    {done ? <p role={done.bad ? 'alert' : 'status'} className={done.bad ? 'error' : ''}>{done.text}</p> : null}
    {q.error ? <ApiErr msg={q.error} off={q.off} retry={q.reload} /> : null}
    <table><tbody><tr><td>Creator</td><td>{p.creator} · payout details {p.kyc}</td></tr><tr><td>Amount</td><td>{rs(p.amount)}</td></tr>{p.tax ? <><tr><td>Tax held back (TDS)</td><td>{rs(p.tax)}</td></tr><tr><td>To be sent</td><td><b>{rs(sent(p))}</b></td></tr></> : null}<tr><td>Status</td><td>{codeWord(p.status)}</td></tr>
      <tr><td>Hold</td><td>{p.hold ? <b>On hold: {p.hold.reason}, since {when(p.hold.at)} ({p.hold.by})</b> : 'none'}</td></tr>
      <tr><td>Open dispute</td><td>{p.dispute ? <b>{p.dispute.id}, {p.dispute.amount ? rs(p.dispute.amount / 100) : 'amount not given'}, since {when(p.dispute.at)}</b> : 'none'}</td></tr>
      <tr><td>Last send</td><td>{p.transfer ? `${NAME[p.transfer.provider] ?? p.transfer.provider} · ${p.transfer.status} · reference ${p.transfer.ref ?? 'none'} · by ${p.transfer.sentBy}, ${when(p.transfer.at)}${p.transfer.settledAt ? ` · settled ${when(p.transfer.settledAt)}` : ''}${p.transfer.error ? ` · ${p.transfer.error}` : ''}` : 'never sent'}</td></tr></tbody></table>
    {unclear ? <div><label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>Reference the provider’s dashboard shows<input value={utr} maxLength={80} autoComplete="off" onChange={e => setUtr(e.target.value)} /></label><button className="btn sm" disabled={busy || utr.trim().length < 3} aria-busy={busy} onClick={mark}>Ask to mark it paid</button></div> : null}
    {p.status !== 'approved' ? <p className="note">{p.status === 'processing' ? 'It was handed to a provider and waits for the provider’s notice. It can’t be sent again.' + (p.transfer?.ref ? '' : ' The provider gave no clear answer. If its dashboard shows it paid, enter the reference below; a second person must confirm it, always.') : `Only approved payouts can be sent. This one is ${p.status}.`}</p>
      : !q.data.on ? <p className="note">The send screen is hidden by the owner.</p> : <>
        {p.waits ? <p role="alert"><b>It waits.</b> While payouts are on hold or a dispute is open, the server sends nothing. The button comes back when that is over.</p> : p.dispute ? <p role="alert">The dispute is open, but two people ended its hold.</p> : null}
        <label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>Send with<select value={prov} onChange={e => setProv(e.target.value)}><option value="">Choose</option>{q.data.providers.filter(x => x.configured).map(x => <option key={x.name} value={x.name}>{NAME[x.name] ?? x.name}, {x.mode === 'live' ? 'LIVE: real money' : 'test'}</option>)}</select></label>
        <label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>Type the creator to confirm ({p.creator})<input value={who} autoComplete="off" onChange={e => setWho(e.target.value)} /></label>
        <label className="lbl" style={{ display: 'grid', gap: 4, maxWidth: 420 }}>Type the amount in ₹ to confirm ({sent(p).toFixed(2)})<input inputMode="decimal" value={amt} autoComplete="off" onChange={e => setAmt(e.target.value)} /></label>
        <button className="btn sm prism" disabled={busy || p.waits || (sel?.mode === 'live' && !q.data.live) || !sel || !okWho || !okAmt} aria-busy={busy} onClick={send}>{busy ? 'Sending…' : p.waits ? 'Waits' : !sel ? 'Choose a provider' : sel.mode === 'live' && !q.data.live ? 'Live payouts are off' : sel.mode === 'live' ? `Send ${rs(sent(p))} of real money` : 'Send (test)'}</button></>}
    {p.status === 'approved' || p.status === 'paid' ? <details className="mt"><summary>{p.status === 'approved' ? 'Sent by hand, or it can’t be sent' : 'The money came back'}</summary><p className="small">This only notes what happened. It sends nothing.</p>
      {p.status === 'approved' ? <div className="row wrap"><label className="lbl grow">The bank’s reference for the {rs(sent(p))} you sent yourself<input value={utr} maxLength={80} autoComplete="off" onChange={e => setUtr(e.target.value)} /></label><button className="btn sm" disabled={busy || utr.trim().length < 3} onClick={mark}>Note that it was paid</button></div> : null}
      <div className="row wrap"><label className="lbl grow">What happened (the creator reads it)<input value={why} maxLength={150} onChange={e => setWhy(e.target.value)} /></label><button className="btn sm danger" disabled={busy || why.trim().length < 3} onClick={back}>Put it back in their balance</button></div></details> : null}
  </Card>;
}
