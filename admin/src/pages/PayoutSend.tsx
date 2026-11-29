/* Sends ONE approved payout. Shown only when the owner switched the screen on; that switch hides this screen, it doesn't block the API.
   GET/PUT /admin/payouts/send-screen[?pid=], POST /admin/payouts/{id}/send. Never a list, never more than one. */
import { useState } from 'react';
import { KIT } from '../App';
import { ApiError, ApprovalPending, api, useApi } from '../api';

type Prov = { name: string; configured: boolean; mode: 'test' | 'live' | null };
type Info = { on: boolean; providers: Prov[]; payout?: { id: string; amount: number; status: string; creator: string; kyc: string; hold: { reason: string; by: string; at: number } | null; dispute: { id: string; amount: number; at: number } | null;
  transfer: { provider: string; ref: string | null; status: string; error: string; sentBy: string; at: number; settledAt: number | null } | null } };
const NAME: Record<string, string> = { razorpayx: 'RazorpayX', cashfreePayouts: 'Cashfree Payouts', sandbox: 'Sandbox (no money)' };
const rs = (n: number) => `₹${n.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) + ' IST';

/** What is true about sending here, instead of a fixed sentence. */
export function PayoutRail() {
  const { ApiErr } = KIT; const q = useApi<Info>('/admin/payouts/send-screen'); const me = useApi<{ role: string }>('/admin/me/permissions'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  if (q.error) return <ApiErr msg={q.error} retry={q.reload} />;
  if (!q.data) return null;
  const on = q.data.providers.filter(p => p.configured);
  const set = async (v: boolean) => { setBusy(true); setMsg(''); try { await api('/admin/payouts/send-screen', { method: 'PUT', body: { on: v } }); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="banner"><p>{on.length ? `Set up for payouts: ${on.map(p => `${NAME[p.name] ?? p.name} (${p.mode === 'live' ? 'LIVE: real money' : 'test: no real money'})`).join(', ')}.` : 'No payout provider is set up, so nothing can be sent.'} Approving a payout doesn’t send it.</p>
    <p>The send screen is {q.data.on ? 'shown' : 'hidden'}. This only shows or hides it: finance staff can still send an approved payout through the API.</p>
    {me.data?.role === 'owner' ? <button className="btn sm ghost" disabled={busy} onClick={() => set(!q.data!.on)}>{q.data.on ? 'Hide the send screen' : 'Show the send screen'}</button> : null}{msg ? <p role="alert">{msg}</p> : null}</div>;
}

export function PayoutSend({ id, close, changed }: { id: string; close: () => void; changed: () => void }) {
  const { Card, ApiErr } = KIT; const q = useApi<Info>(`/admin/payouts/send-screen?pid=${encodeURIComponent(id)}`);
  const [prov, setProv] = useState(''); const [who, setWho] = useState(''); const [amt, setAmt] = useState(''); const [busy, setBusy] = useState(false); const [done, setDone] = useState<{ bad: boolean; text: string } | null>(null);
  if (q.error && !q.data) return <Card title={id}><ApiErr msg={q.error} retry={q.reload} /><button className="btn sm ghost" onClick={close}>Close</button></Card>;
  const p = q.data?.payout; if (!q.data || !p) return <Card title={id}><p className="muted">Loading…</p></Card>;
  const sel = q.data.providers.find(x => x.name === prov); const okWho = who.trim() === p.creator; const okAmt = /^\d{1,9}(\.\d{1,2})?$/.test(amt.trim()) && Math.round(Number(amt) * 100) === Math.round(p.amount * 100);
  const send = async () => { setBusy(true); setDone(null);
    try { const r = await api<{ status: string; ref?: string | null }>(`/admin/payouts/${encodeURIComponent(id)}/send`, { method: 'POST', body: { provider: prov } });
      setDone(r.status === 'paid' ? { bad: false, text: `Carried out: paid, reference ${r.ref ?? 'not given'}.` } : r.status === 'failed' ? { bad: true, text: 'Refused: the provider failed it. The amount is back in the creator’s balance.' } : { bad: false, text: `Handed to the provider, not paid yet (${r.status}). Its notice settles it.` }); }
    catch (e) { setDone(e instanceof ApprovalPending ? { bad: false, text: `${e.message} Nothing has been sent yet.` } : e instanceof ApiError && e.status >= 400 && e.status <= 502 && e.status !== 500 ? { bad: true, text: `Refused, nothing was sent: ${e.message}` }
      : { bad: true, text: `Unclear: ${(e as Error).message} The money may have been sent. Don’t send it another way before the provider’s dashboard has been checked.` }); }
    finally { setBusy(false); setWho(''); setAmt(''); q.reload(); changed(); } };
  return <Card title={`Send payout ${p.id}`} extra={<button className="btn sm ghost" onClick={close}>Close</button>}>
    {done ? <p role={done.bad ? 'alert' : 'status'} className={done.bad ? 'error' : ''}>{done.text}</p> : null}
    {q.error ? <ApiErr msg={q.error} retry={q.reload} /> : null}
    <table><tbody><tr><td>Creator</td><td>{p.creator} · payout details {p.kyc}</td></tr><tr><td>Amount</td><td>{rs(p.amount)}</td></tr><tr><td>Status</td><td>{p.status}</td></tr>
      <tr><td>Hold</td><td>{p.hold ? <b>On hold: {p.hold.reason}, since {when(p.hold.at)} ({p.hold.by})</b> : 'none'}</td></tr>
      <tr><td>Open dispute</td><td>{p.dispute ? <b>{p.dispute.id}, {p.dispute.amount ? rs(p.dispute.amount / 100) : 'amount not given'}, since {when(p.dispute.at)}</b> : 'none'}</td></tr>
      <tr><td>Last send</td><td>{p.transfer ? `${NAME[p.transfer.provider] ?? p.transfer.provider} · ${p.transfer.status} · reference ${p.transfer.ref ?? 'none'} · by ${p.transfer.sentBy}, ${when(p.transfer.at)}${p.transfer.settledAt ? ` · settled ${when(p.transfer.settledAt)}` : ''}${p.transfer.error ? ` · ${p.transfer.error}` : ''}` : 'never sent'}</td></tr></tbody></table>
    {p.status !== 'approved' ? <p className="note">{p.status === 'processing' ? 'It was handed to a provider and waits for the provider’s notice. It can’t be sent again.' : `Only approved payouts can be sent. This one is ${p.status}.`}</p>
      : !q.data.on ? <p className="note">The send screen is hidden by the owner.</p> : <>
        {p.hold || p.dispute ? <p role="alert"><b>Payouts are on hold or disputed.</b> The server doesn’t stop you. Check before you send.</p> : null}
        <label className="lbl">Send with<select value={prov} onChange={e => setProv(e.target.value)}><option value="">Choose</option>{q.data.providers.filter(x => x.configured).map(x => <option key={x.name} value={x.name}>{NAME[x.name] ?? x.name}, {x.mode === 'live' ? 'LIVE: real money' : 'test'}</option>)}</select></label>
        <label className="lbl">Type the creator to confirm ({p.creator})<input value={who} autoComplete="off" onChange={e => setWho(e.target.value)} /></label>
        <label className="lbl">Type the amount in ₹ to confirm ({p.amount.toFixed(2)})<input inputMode="decimal" value={amt} autoComplete="off" onChange={e => setAmt(e.target.value)} /></label>
        <button className="btn sm prism" disabled={busy || !sel || !okWho || !okAmt} aria-busy={busy} onClick={send}>{busy ? 'Sending…' : sel?.mode === 'live' ? `Send ${rs(p.amount)} of real money` : 'Send (test)'}</button></>}
  </Card>;
}
