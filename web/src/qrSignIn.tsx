// Owner 15 Dec: sign in to the business website with a QR code from a phone that is already signed in (features.qrPair, OFF). The server part is
// the app's own /auth/qr-pair: 2 minutes, used once, approved on the phone. With qrPairCode on, the phone also shows 6 numbers to type here.
import { useEffect, useRef, useState } from 'react';
import qrcode from 'qrcode-generator';
import { api, ApiError } from './api';
import { qrPath, qrStep, type QrAnswer, type QrStep, type SignInAnswer } from './signinFlow';
import { ErrorBox, Field, FormError, Loading, useAction } from './ui';

type Ask = { requestId: string; secret: string; qr: string; until: number };
export function QrSignIn({ done, back }: { done: (r: SignInAnswer) => void; back: () => void }) {
  const [ask, setAsk] = useState<Ask | null>(null); const [step, setStep] = useState<QrStep>('pending'); const [err, setErr] = useState<Error | null>(null); const [code, setCode] = useState('');
  const a = useAction(); const [turn, setTurn] = useState(0); const latest = useRef(done); latest.current = done;
  useEffect(() => {
    let live = true; setAsk(null); setErr(null); setCode(''); setStep('pending');
    api<{ requestId: string; secret: string; qr: string; expiresIn: number }>('/auth/qr-pair', { method: 'POST' })
      .then(r => { if (live) setAsk({ ...r, until: Date.now() + r.expiresIn * 1000 }); }).catch(e => { if (live) setErr(e as Error); });
    return () => { live = false; };
  }, [turn]);
  useEffect(() => {
    if (!ask || step !== 'pending') return;
    let live = true; let t = 0;
    const look = async () => {
      if (Date.now() > ask.until) return setStep('expired');
      try {
        const r = await api<QrAnswer>('/auth/qr-pair/poll', { method: 'POST', body: { requestId: ask.requestId, secret: ask.secret } }); if (!live) return;
        const n = qrStep(r); if (n === 'in') return latest.current(r); if (n !== 'pending') return setStep(n);
      } catch (e) { if (!live) return; if (e instanceof ApiError && e.status >= 400 && e.status < 500) return setErr(e); }      // a lost connection just tries again until the code ends
      t = window.setTimeout(look, 3000);
    };
    t = window.setTimeout(look, 2000); return () => { live = false; clearTimeout(t); };
  }, [ask, step]);
  const path = (() => { if (!ask) return null; const q = qrcode(0, 'M'); q.addData(ask.qr); q.make(); return qrPath(q.getModuleCount(), (y, x) => q.isDark(y, x)); })();
  return (
    <form data-mscreen="QrSignIn" className="card auth__card rise" aria-labelledby="qr-h" onSubmit={e => { e.preventDefault(); if (ask && step === 'code') a.run(async () => {
      try { latest.current(await api<SignInAnswer>('/auth/qr-pair/code', { method: 'POST', body: { requestId: ask.requestId, secret: ask.secret, code } })); }
      catch (x) { setCode(''); if (x instanceof ApiError && (x.status === 404 || /again/i.test(x.message))) setStep('expired'); else throw x; } }); }}>
      <h1 id="qr-h">Sign in with your phone</h1>
      {err ? <ErrorBox error={err} retry={() => setTurn(turn + 1)} /> : step === 'code' ? <>
        <Field label="6 numbers from your phone"><input value={code} onChange={e => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))} inputMode="numeric" autoComplete="off" required autoFocus /></Field>
        <FormError err={a.err} /><button className="btn btn--primary btn--block" disabled={a.busy || code.length !== 6}>{a.busy ? 'Please wait…' : 'Sign in'}</button></>
        : step === 'pending' ? <><p className="muted">On your signed-in phone, open LoopVib, choose Scan to join, scan this code and tap Approve.</p>
          {path ? <svg role="img" aria-label="Sign-in QR code" viewBox={path.box} shapeRendering="crispEdges" style={{ display: 'block', width: 224, maxWidth: '100%', margin: '12px auto', background: '#fff', borderRadius: 16 }}><path d={path.d} fill="#0E1838" /></svg> : <Loading />}
          <p className="muted small">The code works for 2 minutes. Only scan it on this page, and never send it to anyone.</p></>
        : <><p role="status">{step === 'denied' ? 'Denied on your phone.' : 'This code has expired.'}</p><button type="button" className="btn btn--primary btn--block" onClick={() => setTurn(turn + 1)}>Show a new code</button></>}
      <button type="button" className="btn btn--link" onClick={back}>Use a code or password instead</button>
    </form>);
}
