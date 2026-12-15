// Company sign-in (backend/app/enterprise_sso.py; features.entSso, OFF): the button on the sign-in page, the way back from the company's own page,
// connecting your own account, and the company's setup. Every part draws nothing while the server says it is closed.
import { useEffect, useState } from 'react';
import { api, ApiError, getToken } from './api';
import { ask } from './ask';
import { awayOk, backFrom } from './ssoModel';
import type { SignInAnswer } from './signinFlow';
import { CopyButton, Field, FormError, useAction, useLoad } from './ui';

const KEY = 'vibeloop.adworks.sso';
const away = (r: { url: string; state: string }) => { if (!awayOk(r.url, location.hostname)) throw new Error('Your company’s sign-in address is not safe to open.'); sessionStorage.setItem(KEY, r.state); location.assign(r.url); };

// Read once, before the first draw, and taken out of the address bar: a code is used once and never stays in the history.
const back = (() => { try { const b = backFrom(location.search, sessionStorage.getItem(KEY)); if (b) { sessionStorage.removeItem(KEY); history.replaceState(null, '', location.pathname + (getToken() ? '#/company' : location.hash)); } return b; } catch { return null; } })();
let answer: Promise<SignInAnswer & { linked?: boolean }> | null = null;
const finish = () => answer ??= back && 'code' in back ? api('/auth/company/finish', { method: 'POST', body: back }) : Promise.reject(new Error('Your company’s page did not sign you in. Try again.'));

export function CompanySignInButton({ run, done }: { run: (f: () => Promise<void>) => void; done: (r: SignInAnswer) => void }) {
  const q = useLoad(() => api<{ enabled: boolean }>('/auth/company/config').catch(() => null), []); const [open, setOpen] = useState(false); const [email, setEmail] = useState('');
  useEffect(() => { if (back) run(async () => done(await finish())); }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!q.data?.enabled) return null;
  if (!open) return <button type="button" className="btn btn--block" style={{ marginTop: 8 }} onClick={() => setOpen(true)}>Sign in with my company</button>;
  const start = () => run(async () => away(await api<{ url: string; state: string }>('/auth/company/start', { method: 'POST', body: { email: email.trim() } })));
  return <div className="field" style={{ marginTop: 8 }}><Field label="Your company email"><input type="email" value={email} autoComplete="email" autoFocus maxLength={200} onChange={e => setEmail(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); start(); } }} /></Field>
    <button type="button" className="btn btn--block" disabled={!/^\S+@\S+\.\S+$/.test(email.trim())} onClick={start}>Go to my company’s sign-in</button></div>;
}

type Sso = { status: 'none' | 'waiting' | 'on' | 'refused' | 'stopped'; connected: boolean; canManage: boolean; returnUrl: string; issuer?: string; clientId?: string; hasSecret?: boolean; domains?: string[]; note?: string };
const SAY: Record<Sso['status'], string> = { none: 'Not set up', waiting: 'LoopVib is checking it', on: 'Working', refused: 'Not approved', stopped: 'Stopped by LoopVib' };

export function CompanySso({ setup }: { setup: boolean }) {
  const q = useLoad(() => api<Sso>('/ent/sso').catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 403)) return null; throw e; }), []); const a = useAction(); const [said, setSaid] = useState('');
  useEffect(() => { if (back) void a.run(async () => { const r = await finish(); if (r.linked) setSaid('Connected. From now on you can sign in with your company.'); q.reload(); }); }, []);      // eslint-disable-line react-hooks/exhaustive-deps
  const s = q.data; if (!s || (s.status !== 'on' && !s.connected && !(setup && s.canManage))) return null;
  return <><div className="card" data-mscreen="CompanySso"><h2>Company sign-in {s.connected ? <span className="pill pill--ok">Connected</span> : null}</h2>
    {s.connected ? <p className="muted">Your account is connected: you can sign in here with your company’s own sign-in. It opens the company’s pages on this website only, never your chats, posts or settings. “Sign out everywhere” or a new password disconnects it.</p>
      : s.status === 'on' ? <p className="muted">Connect your account once, then sign in here with your company’s own sign-in. It opens the company’s pages on this website only: your company can never open your chats, posts or settings with it. Your other ways to sign in keep working.</p> : <p className="muted">People can connect after LoopVib has approved the setup.</p>}
    <FormError err={a.err} />{said && !a.err ? <p role="status">{said}</p> : null}
    {s.connected ? <button className="btn" disabled={a.busy} onClick={() => void a.run(async () => { if (!await ask('Disconnect company sign-in from your account?', 'Disconnect')) return; await api('/ent/sso/link', { method: 'DELETE' }); setSaid(''); q.reload(); })}>Disconnect</button>
      : s.status === 'on' ? <button className="btn btn--primary" disabled={a.busy} onClick={() => void a.run(async () => away(await api('/ent/sso/link', { method: 'POST' })))}>Connect company sign-in</button> : null}</div>
    {setup && s.canManage ? <Setup key={`${s.status}${s.issuer}`} s={s} reload={q.reload} /> : null}</>;
}

function Setup({ s, reload }: { s: Sso; reload: () => void }) {
  const [v, setV] = useState({ issuer: s.issuer ?? '', clientId: s.clientId ?? '', clientSecret: '', domains: (s.domains ?? []).join(', ') }); const a = useAction();
  const set = (k: keyof typeof v) => (e: { target: { value: string } }) => setV({ ...v, [k]: e.target.value });
  return <form className="card" data-mscreen="CompanySsoSetup" onSubmit={e => { e.preventDefault(); void a.run(async () => { await api('/ent/sso', { method: 'PUT', body: { ...v, domains: v.domains.split(',').map(x => x.trim()).filter(Boolean) } }); reload(); }); }}>
    <h2>Set up company sign-in <span className={`pill pill--${s.status === 'on' ? 'ok' : s.status === 'waiting' ? 'warn' : 'muted'}`}>{SAY[s.status]}</span></h2>
    {s.note ? <p role="status">{s.note}</p> : null}
    <p className="muted small">For the person who runs your company’s accounts (Google Workspace, Microsoft Entra, Okta and others that speak OpenID Connect). Every change is checked by LoopVib before it works.</p>
    {s.returnUrl ? <p className="small">Return address to enter in your system: <span className="mono">{s.returnUrl}</span> <CopyButton text={s.returnUrl} /></p> : <p className="muted small">LoopVib has not entered the return address yet. You can save your part now.</p>}
    <div className="grid2"><Field label="Address of your sign-in (issuer)" hint="Like https://accounts.google.com"><input type="url" value={v.issuer} onChange={set('issuer')} pattern="https://.*" required maxLength={300} /></Field>
      <Field label="Client ID"><input value={v.clientId} onChange={set('clientId')} required maxLength={300} autoComplete="off" /></Field>
      <Field label="Client secret" hint={s.hasSecret ? 'Saved. Leave empty to keep it.' : 'Kept locked on our server and never shown again.'}><input type="password" value={v.clientSecret} onChange={set('clientSecret')} maxLength={500} autoComplete="new-password" /></Field>
      <Field label="Email domains" hint="Your company’s own, separated by commas: nilafoods.in"><input value={v.domains} onChange={set('domains')} required maxLength={600} /></Field></div>
    <FormError err={a.err} /><div className="row"><button className="btn btn--primary" disabled={a.busy}>Save and send for checking</button>
      {s.status !== 'none' ? <button type="button" className="btn" disabled={a.busy} onClick={() => void a.run(async () => { if (!await ask('Remove company sign-in? Everybody in the company is disconnected and signs in the usual way.', 'Remove')) return; await api('/ent/sso', { method: 'DELETE' }); reload(); })}>Remove</button> : null}</div></form>;
}
