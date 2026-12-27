/* One real rupee to the company's own UPI ID, through the same steps as every payment there (backend/app/pay_own_test.py). It works while paying is still off for people; the money is real and goes back afterwards. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { dateTime } from '../lib/locale';
import { Quiet } from '../TurnOn';
import { testStep, type OwnTestView } from '../ownTest';

type Id = { id: string; upiId: string; on: boolean; default: boolean };
export function OwnTest({ upis, write, go }: { upis: Id[]; write: boolean; go: (t: 'check') => void }) {
  const { Card, Pill } = KIT; const r = useApi<OwnTestView>('/admin/money/upi-test'); const on = upis.filter(x => x.on); const [got, setGot] = useState<OwnTestView | null>(null), [no, setNo] = useState(''), [id, setId] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState('');
  if (r.error) return <Quiet r={r} title="Test your UPI ID with ₹1" />;
  const d = got ?? r.data; if (!d) return null; const t = d.test, step = testStep(d);
  const run = async (f: () => Promise<OwnTestView>) => { setBusy(true); setMsg(''); try { setGot(await f()); setNo(''); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const begin = () => run(() => api<OwnTestView>('/admin/money/upi-test', { method: 'POST', body: id ? { upiId: id } : {} }));
  const start = write ? <div className="row wrap">{on.length > 1 ? <select aria-label="UPI ID to test" value={id} onChange={e => setId(e.target.value)}><option value="">The default one</option>{on.filter(x => !x.default).map(x => <option key={x.id} value={x.id}>{x.upiId}</option>)}</select> : null}<button className="btn sm" disabled={busy || !d.can} onClick={() => void begin()}>{t ? 'Test again' : 'Start the ₹1 test'}</button></div> : null;
  return <Card title="Test your UPI ID with ₹1" extra={step === 'none' ? undefined : <Pill tone={step === 'paid' || step === 'back' ? 'mint' : 'amber'}>{{ pay: 'Pay now', check: 'Waiting for your check', again: 'Number not found', paid: 'It works', back: 'It works, money given back', over: 'Ended' }[step]}</Pill>}>
    <p className="small muted">You pay one real rupee yourself, find it in your bank and give it back. People see nothing of it. It is marked as a test and never counted as income.</p>
    {d.locked ? <p className="note">Payments are locked on the server itself, so the test can’t start yet.</p> : d.stopped ? <p className="note">All payments are stopped. Allow them again first.</p> : null}
    {step === 'none' || step === 'over' ? <>{step === 'over' ? <p>The last test ended without a payment.</p> : null}{start}</> : null}
    {t && (step === 'pay' || step === 'again') ? <>{t.picture ? <div className="row wrap"><img src={t.picture} width={180} height={180} alt={`QR code to pay ₹1 to ${t.upiId}`} /><div className="grow"><b>1. Scan it with your UPI app and pay ₹1</b><small>To {t.payee}, {t.upiId}.{t.until ? ` Open until ${dateTime(new Date(t.until))}.` : ''}</small></div></div> : null}
      {step === 'again' ? <p role="alert">The number {t.utr} was not found in the bank. Look at it again and send it once more.</p> : null}
      {write ? <form className="row wrap mt" onSubmit={e => { e.preventDefault(); void run(() => api<OwnTestView>('/admin/money/upi-test/utr', { method: 'POST', body: { utr: no } })); }}><label>2. The 12-digit number (UTR) your UPI app shows<input inputMode="numeric" autoComplete="off" maxLength={12} value={no} onChange={e => setNo(e.target.value.replace(/\D/g, ''))} /></label><button className="btn sm" disabled={busy || no.length !== 12}>Send the number</button></form> : null}
      <p className="small muted">You paid ₹1 to this ID before? Then type the number of that payment and don’t pay again.</p></> : null}
    {t && step === 'check' ? <p>3. Look in your bank for ₹1 with the number {t.utr}. <button className="btn sm" onClick={() => go('check')}>Open payments to check</button> <button className="btn sm ghost" onClick={() => { setGot(null); r.reload(); }}>Look again</button></p> : null}
    {t && step === 'paid' ? <><p>Found in the bank{t.paidAt ? ` on ${dateTime(new Date(t.paidAt))}` : ''}. Your UPI ID works. {t.coming ? 'The refund is written down: finish it on the Refunds page.' : 'Now give the ₹1 back: send it from your bank, then write it down.'} Payment number: {t.orderId}</p><div className="row wrap"><a className="btn sm" href="#/refunds">Open Refunds</a>{start}</div></> : null}
    {t && step === 'back' ? <><p>The rupee came and went back. Everything works.</p>{start}</> : null}
    {msg ? <p className="small" role="alert">{msg}</p> : null}
  </Card>;
}
