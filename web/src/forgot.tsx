import { AlertLogo } from './ui';
import { useState, type FormEvent } from 'react';
import { api, ApiError } from './api';

// vl5 audit #31: forgot password, by a code sent to the email or phone (features.forgotPassword, OFF: the server answers 404 and this
// says to use a sign-in code instead). The server's answer never says whether an account exists.
export const forgotOff = (e: unknown) => e instanceof ApiError && e.status === 404;

export function ForgotPassword({ back }: { back: () => void }) {
  const [ident, setIdent] = useState(''); const [code, setCode] = useState(''); const [pw, setPw] = useState('');
  const [step, setStep] = useState<'ask' | 'code' | 'done' | 'off'>('ask'); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const run = (f: () => Promise<void>) => async (e: FormEvent) => { e.preventDefault(); setBusy(true); setErr(null);
    try { await f(); } catch (x) { if (forgotOff(x)) setStep('off'); else setErr(x instanceof Error ? x.message : 'Something went wrong. Try again.'); } finally { setBusy(false); } };
  if (step === 'off') return <div className="card"><p>Password reset isn't open right now. Use “Send me a code” to sign in.</p><button type="button" className="btn btn--link" onClick={back}>Back to sign in</button></div>;
  if (step === 'done') return <div className="card" role="status"><p>Password set. Every device was signed out. You can sign in now.</p><button type="button" className="btn btn--link" onClick={back}>Back to sign in</button></div>;
  return <form data-mscreen="ForgotPassword" className="card" onSubmit={run(async () => {
    if (step === 'ask') { await api('/auth/password-forgot', { method: 'POST', body: { identifier: ident.trim() } }); setStep('code'); return; }
    await api('/auth/password-forgot/reset', { method: 'POST', body: { identifier: ident.trim(), code: code.trim(), new: pw } }); setStep('done'); })}>
    <h2>Forgot your password?</h2>
    {step === 'ask' ? <label className="field"><span className="field__label">Email, mobile number or @handle</span><input value={ident} onChange={e => setIdent(e.target.value)} autoComplete="username" required /></label>
      : <><p className="muted small">If that matches an account, a 6-digit code is on its way. It works once, for 30 minutes.</p>
        <label className="field"><span className="field__label">6-digit code</span><input value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" maxLength={6} autoComplete="one-time-code" required /></label>
        <label className="field"><span className="field__label">New password</span><input type="password" value={pw} onChange={e => setPw(e.target.value)} autoComplete="new-password" required minLength={8} /></label></>}
    {err && <p className="form-err small" role="alert"><AlertLogo />{err}</p>}
    <button className="btn btn--primary btn--block" disabled={busy}>{busy ? 'Please wait…' : step === 'ask' ? 'Send me a code' : 'Set new password'}</button>
    <button type="button" className="btn btn--link" onClick={back}>Back to sign in</button>
  </form>;
}
