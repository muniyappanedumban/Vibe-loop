/* "Confirm it's you" for the ads portal: same server rules and methods as the admin and the app (POST /me/step-up). Mounted once. */
import { AlertLogo } from './ui';
import { useEffect, useRef, useState } from 'react';
import { api, setStepUpHandler, type StepUpNeed } from './api';

type Pending = StepUpNeed & { resolve: (t: string | null) => void };
const LABEL: Record<string, string> = { password: 'Password', totp: 'Authenticator code', email_code: 'Code by email', sms_code: 'Code by SMS' };
const channel = (m: string) => (m === 'sms_code' ? 'sms' : 'email');

export function StepUpSheet() {
  const [p, setP] = useState<Pending | null>(null); const cur = useRef<Pending | null>(null);
  const [method, setMethod] = useState(''); const [value, setValue] = useState(''); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [sent, setSent] = useState(false);
  useEffect(() => {
    setStepUpHandler(n => new Promise(resolve => {
      cur.current?.resolve(null);   // one question at a time
      const x = { ...n, resolve }; cur.current = x; setP(x); setMethod(n.methods[0] ?? ''); setValue(''); setErr(''); setSent(false); setBusy(false);
    }));
    const over = () => { cur.current?.resolve(null); cur.current = null; setP(null); setValue(''); };   // signed out or in: the question is over, answered "no"
    addEventListener('vl-auth', over);
    return () => { removeEventListener('vl-auth', over); over(); setStepUpHandler(null); };
  }, []);
  if (!p) return null;
  const done = (t: string | null) => { p.resolve(t); if (cur.current !== p) return; cur.current = null; setP(null); setValue(''); };   // a newer question is never closed by an older one's answer
  const mine = () => cur.current === p;
  const code = method === 'email_code' || method === 'sms_code';
  const run = async (f: () => Promise<void>) => { setBusy(true); setErr(''); try { await f(); } catch (e) { if (mine()) setErr((e as Error).message); } finally { if (mine()) setBusy(false); } };
  const send = () => run(async () => { await api('/me/step-up/code', { method: 'POST', body: { scope: p.scope, channel: channel(method) } }); if (mine()) setSent(true); });
  const confirm = () => run(async () => {
    const what = method === 'password' ? { password: value } : method === 'totp' ? { totp: value.trim() } : { code: value.trim(), channel: channel(method) };
    done((await api<{ stepUpToken: string }>('/me/step-up', { method: 'POST', body: { scope: p.scope, ...what } })).stepUpToken);
  });
  return (
    <div data-mscreen="StepUpSheet" role="dialog" aria-modal="true" aria-labelledby="stepup-h" onKeyDown={e => e.key === 'Escape' && done(null)}
      style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.45)', display: 'grid', placeItems: 'center', zIndex: 1000 }}>
      <form className="card" style={{ width: 380, maxWidth: '92vw' }} onSubmit={e => { e.preventDefault(); if (value && !busy && (!code || sent)) void confirm(); }}>
        <h2 id="stepup-h">Confirm it’s you</h2>
        <p>{p.message ?? 'This action needs a fresh confirmation.'}</p>
        {p.methods.length > 1 ? <div className="tabs">{p.methods.map(m => <button type="button" key={m} aria-pressed={m === method} onClick={() => { setMethod(m); setValue(''); setSent(false); setErr(''); }}>{LABEL[m] ?? m}</button>)}</div> : null}
        {!method ? <p>There is no way to confirm on this account yet. Set a password or an authenticator in the LoopVib app, under Login and security.</p>
          : code && !sent ? <button type="button" className="btn" disabled={busy} onClick={() => void send()}>Send code</button>
          : <input autoFocus type={method === 'password' ? 'password' : 'text'} inputMode={method === 'password' ? undefined : 'numeric'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} aria-label={LABEL[method] ?? method} value={value} onChange={e => setValue(e.target.value)} />}
        {err ? <p role="alert"><AlertLogo />{err}</p> : null}
        <p><button type="submit" className="btn btn--primary" disabled={busy || !method || !value || (code && !sent)}>Confirm</button> <button type="button" className="btn" disabled={busy} onClick={() => done(null)}>Cancel</button></p>
      </form>
    </div>
  );
}
