/* Step-up sheet (HGV2-05, #281). Mounted once in App; api() calls it when a sensitive route needs the admin to confirm
   it's them. Methods come from the server: password, totp, email/sms code (POST /me/step-up/code). */
import { useEffect, useRef, useState } from 'react';
import { api, setStepUpHandler, type StepUpNeed } from './api';
import { Dialog } from './Dialog';

type Pending = StepUpNeed & { resolve: (t: string | null) => void };
const LABEL: Record<string, string> = { password: 'Password', totp: 'Authenticator code', email_code: 'Code by email', sms_code: 'Code by SMS' };
const channel = (m: string) => (m === 'sms_code' ? 'sms' : 'email');

export function StepUpSheet() {
  const [p, setP] = useState<Pending | null>(null);
  const [method, setMethod] = useState(''); const [value, setValue] = useState('');
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [sent, setSent] = useState(false);
  const cur = useRef<Pending | null>(null);
  useEffect(() => {
    setStepUpHandler(n => new Promise<string | null>(resolve => {
      cur.current?.resolve(null);  // only one prompt at a time
      const x = { ...n, resolve }; cur.current = x; setP(x);
      setMethod(n.methods[0] ?? 'password'); setValue(''); setErr(null); setSent(false); setBusy(false);
    }));
    return () => { cur.current?.resolve(null); cur.current = null; setStepUpHandler(null); };
  }, []);
  if (!p) return null;
  const done = (t: string | null) => { p.resolve(t); if (cur.current !== p) return; cur.current = null; setP(null); setValue(''); };   // a newer question is never closed by an older one's answer
  const mine = () => cur.current === p;
  const isCode = method === 'email_code' || method === 'sms_code';
  const send = async () => { setBusy(true); setErr(null);
    try { await api('/me/step-up/code', { method: 'POST', body: { scope: p.scope, channel: channel(method) } }); if (mine()) setSent(true); } catch (e) { if (mine()) setErr((e as Error).message); } finally { if (mine()) setBusy(false); } };
  const confirm = async () => { setBusy(true); setErr(null);
    const body: Record<string, string> = { scope: p.scope };
    if (method === 'password') body.password = value; else if (method === 'totp') body.totp = value.trim(); else { body.code = value.trim(); body.channel = channel(method); }
    try { const r = await api<{ stepUpToken: string }>('/me/step-up', { method: 'POST', body }); done(r.stepUpToken); }
    catch (e) { if (mine()) setErr((e as Error).message); } finally { if (mine()) setBusy(false); } };
  return (
    <Dialog backClassName="modal-back" labelledBy="stepup-h" onClose={() => { if (!busy) done(null); }} closeOnBack={false}
      backStyle={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', zIndex: 1000 }} className="card" style={{ width: 380, maxWidth: '92vw' }}>
        <header className="card-h"><h3 id="stepup-h">Confirm it’s you</h3></header>
        <p className="note">{p.message ?? 'This action needs a fresh confirmation.'} <span className="muted small">({p.scope.replace(/_/g, ' ')})</span></p>
        {p.methods.length > 1 && <div className="row wrap">{p.methods.map(m =>
          <button key={m} className={'btn sm ' + (m === method ? 'prism' : 'ghost')} onClick={() => { setMethod(m); setValue(''); setSent(false); setErr(null); }}>{LABEL[m] ?? m}</button>)}</div>}
        {isCode && !sent ? <button className="btn mt" disabled={busy} onClick={send}>Send code</button> :
          <input autoFocus className="mt" aria-label="Code or password" type={method === 'password' ? 'password' : 'text'} inputMode={method === 'password' ? undefined : 'numeric'}
            autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} placeholder={LABEL[method] ?? method} value={value}
            onChange={e => setValue(e.target.value)} onKeyDown={e => e.key === 'Enter' && value && confirm()} />}
        {err && <div className="errbox" role="alert">{err}</div>}
        <div className="row mt">
          <button className="btn prism" disabled={busy || !value || (isCode && !sent)} onClick={confirm}>Confirm</button>
          <button className="btn ghost" disabled={busy} onClick={() => done(null)}>Cancel</button>
          {isCode && sent && <button className="btn sm ghost" disabled={busy} onClick={send}>Resend</button>}
        </div>
    </Dialog>
  );
}
