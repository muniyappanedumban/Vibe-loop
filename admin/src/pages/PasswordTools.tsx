/* Change my password, and (owner only) a one-time reset code for a member. Values live in this component only and are cleared after use. */
import { useState } from 'react';
import { api, getUser } from '../api';

const Pw = ({ label, value, set, auto }: { label: string; value: string; set: (v: string) => void; auto: string }) =>
  <label className="small">{label} <input type="password" autoComplete={auto} maxLength={200} value={value} onChange={e => set(e.target.value)} /></label>;
const Totp = ({ value, set }: { value: string; set: (v: string) => void }) =>
  <label className="small">Authenticator code (if you use one) <input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={value} onChange={e => set(e.target.value.replace(/\D/g, ''))} /></label>;

export function ChangePassword({ onDone }: { onDone: () => void }) {
  const [open, setOpen] = useState(false); const [cur, setCur] = useState(''); const [a, setA] = useState(''); const [b, setB] = useState(''); const [t, setT] = useState('');
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const clear = () => { setCur(''); setA(''); setB(''); setT(''); };
  const save = async () => {
    if (a !== b) { setMsg("The two new passwords don't match."); return; }
    setBusy(true); setMsg('');
    try { await api('/me/password', { method: 'POST', body: { current: cur, new: a, ...(t ? { totp: t } : {}) } }); clear(); onDone(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  if (!open) return <button className="btn sm ghost" onClick={() => setOpen(true)}>Change password</button>;
  return <div className="modal-back" role="dialog" aria-modal="true" aria-labelledby="chpw"><div className="card" style={{ maxWidth: 420, padding: 20, display: 'grid', gap: 10 }}>
    <h3 id="chpw">Change password</h3><p className="small muted">14 characters or more. You will be signed out on every device.</p>
    <Pw label="Current password" value={cur} set={setCur} auto="current-password" /><Pw label="New password" value={a} set={setA} auto="new-password" /><Pw label="New password again" value={b} set={setB} auto="new-password" /><Totp value={t} set={setT} />
    {msg ? <p role="alert" className="small">{msg}</p> : null}
    <div className="row"><button className="btn sm prism" disabled={busy || !cur || a.length < 14 || !b} onClick={save}>{busy ? 'Saving…' : 'Change password'}</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => { clear(); setMsg(''); setOpen(false); }}>Cancel</button></div>
  </div></div>;
}

export function ResetCode({ id }: { id: string }) {
  const [open, setOpen] = useState(false); const [pw, setPw] = useState(''); const [t, setT] = useState(''); const [reason, setReason] = useState('');
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [out, setOut] = useState<{ code: string; expiresAt: number; page: string } | null>(null);
  const go = async () => { setBusy(true); setMsg('');
    try { setOut(await api(`/admin/users/${encodeURIComponent(id)}/password-reset`, { method: 'POST', body: { password: pw, reason, ...(t ? { totp: t } : {}) } })); }
    catch (e) { setMsg((e as Error).message); } finally { setPw(''); setT(''); setBusy(false); } };
  if (getUser()?.role !== 'owner') return null;   // the server refuses everyone else too
  if (!open) return <button className="btn sm ghost" onClick={() => setOpen(true)}>Password reset code</button>;
  if (out) return <div><p className="small" role="status">Shown once. Give it to the person yourself. It works once, until {new Date(out.expiresAt).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata' })} IST, on the page <code>{out.page}</code> of this server.</p>
    <p className="mono" style={{ overflowWrap: 'anywhere' }}>{out.code}</p><button className="btn sm ghost" onClick={() => { setOut(null); setReason(''); setOpen(false); }}>Done</button></div>;
  return <div style={{ display: 'grid', gap: 8 }}><label className="small">Why (kept in the audit log) <input value={reason} maxLength={200} onChange={e => setReason(e.target.value)} /></label>
    <Pw label="Your own password" value={pw} set={setPw} auto="current-password" /><Totp value={t} set={setT} />
    {msg ? <p role="alert" className="small">{msg}</p> : null}
    <div className="row"><button className="btn sm danger" disabled={busy || !pw || reason.trim().length < 5} onClick={go}>Make a one-time code</button><button className="btn sm ghost" disabled={busy} onClick={() => { setPw(''); setT(''); setMsg(''); setOpen(false); }}>Cancel</button></div></div>;
}
