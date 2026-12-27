import { useState, type FormEvent } from 'react';
import { Logo } from './brand';
import { GoogleSignIn } from './googleSignIn';
import { QrSignIn } from './qrSignIn';
import { CompanySignInButton } from './sso';
import { ForgotPassword } from './forgot';
import { api, WEB_APP_URL, setToken } from './api';
import { Field, FormError, useAction, useLoad } from './ui';
import { useRoute } from './router';
import { afterAnswer, cleanIdentifier, isCode, type SignInAnswer, type SignInStep } from './signinFlow';
import { onDevSite } from './devModel';

export function SignIn() {
  const name = onDevSite(useRoute(), location.hostname) ? 'for Business' : 'Ads Manager';   // the developer website says its own name
  const [step, setStep] = useState<SignInStep>({ kind: 'ask', method: 'code' });
  const [ident, setIdent] = useState(''); const [password, setPassword] = useState(''); const [code, setCode] = useState('');
  const a = useAction(); const [forgot, setForgot] = useState(false); const [qr, setQr] = useState(false);
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  const done = (r: SignInAnswer) => { const n = afterAnswer(r); if ('token' in n) setToken(n.token, n.refreshToken); else if ('step' in n) { setCode(''); setStep(n.step); } else throw new Error(n.error); };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    a.run(async () => {
      if (step.kind === 'mfa') return done(await api<SignInAnswer>('/auth/mfa/verify', { method: 'POST', body: { ticket: step.ticket, code: code.trim() } }));
      if (step.kind === 'code') return done(await api<SignInAnswer>('/auth/otp/verify', { method: 'POST', body: { identifier: step.identifier, code: code.trim() } }));
      const id = cleanIdentifier(ident);
      if (step.method === 'password') return done(await api<SignInAnswer>('/auth/login', { method: 'POST', body: { email: id, password } }));
      await api('/auth/otp/request', { method: 'POST', body: { identifier: id } }); setCode(''); setStep({ kind: 'code', identifier: id });
    });
  };
  const restart = () => { setStep({ kind: 'ask', method: 'code' }); setCode(''); };
  if (forgot) return <main className="auth" id="main"><ForgotPassword back={() => setForgot(false)} /></main>;
  if (qr) return <main className="auth" id="main"><div className="auth__glow" aria-hidden /><QrSignIn done={r => { done(r); setQr(false); }} back={() => setQr(false)} /></main>;
  const title = step.kind === 'mfa' ? 'Enter your 2-step code' : step.kind === 'code' ? 'Enter the code we sent' : name === 'for Business' ? 'Sign in to manage keys, messages and billing' : 'Sign in to advertise on Glow';
  return (
    <main className="auth" id="main">
      <div className="auth__glow" aria-hidden />
      <form data-mscreen="SignIn" className="card auth__card rise" onSubmit={submit} aria-labelledby="auth-h">
        <p className="brand brand--lg"><Logo size={36} /> <span>LoopVib <b>{name}</b></span></p>
        <h1 id="auth-h">{title}</h1>
        <p className="muted">{step.kind === 'code' ? `If ${step.identifier} belongs to a LoopVib account, a 6-digit code is on its way.` : 'Use your LoopVib account. There is no separate ' + (name === 'for Business' ? 'business' : 'advertiser') + ' password.'}</p>
        {step.kind === 'mfa' ? (
          <Field label="6-digit code or backup code"><input value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" required autoFocus /></Field>
        ) : step.kind === 'code' ? (
          <Field label="6-digit code"><input value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" maxLength={8} required autoFocus /></Field>
        ) : (<>
          <Field label={step.method === 'code' ? 'Email, phone or @handle' : 'Email or @handle'}><input value={ident} onChange={e => setIdent(e.target.value)} autoComplete="username" required autoFocus /></Field>
          {step.method === 'password' && <Field label="Password"><input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required /></Field>}
        </>)}
        <FormError err={a.err} />
        <button className="btn btn--primary btn--block" disabled={a.busy || (step.kind === 'code' && !isCode(code))}>
          {a.busy ? 'Please wait…' : step.kind === 'ask' ? (step.method === 'code' ? 'Send me a code' : 'Sign in') : 'Verify'}</button>
        {step.kind === 'ask'
          ? <button type="button" className="btn btn--link" onClick={() => setStep({ kind: 'ask', method: step.method === 'code' ? 'password' : 'code' })}>{step.method === 'code' ? 'Use a password instead' : 'Email me a code instead'}</button>
          : <button type="button" className="btn btn--link" onClick={restart}>Start again</button>}
        {step.kind === 'ask' && step.method === 'password' && <button type="button" className="btn btn--link" onClick={() => setForgot(true)}>Forgot password?</button>}
        {step.kind === 'ask' && name === 'for Business' && cfg.data?.features?.qrPair === true && <button type="button" className="btn btn--block" onClick={() => setQr(true)}>Sign in with a QR code</button>}
        {step.kind === 'ask' && <GoogleSignIn run={a.run} done={done} />}
        {step.kind === 'ask' && <CompanySignInButton run={a.run} done={done} />}
        <p className="muted small">New to LoopVib? <a href={`${WEB_APP_URL}?space=glow`}>Open Glow on the web</a> to create an account, then come back here.{' '}
          {name === 'for Business' ? 'Then add your business with its GSTIN or PAN.' : 'Hush stays ad-free — advertising runs on Glow only.'}</p>
      </form>
    </main>
  );
}

// ================= business account =================
