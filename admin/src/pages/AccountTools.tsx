/* One person's account, for staff who were asked about it: agreed documents, nominee (DPDP s.14), a one-time password code (owner only), holds on a chat.
   Below: the location gate (location_gate.py): who may test places, and the two-person legal sign-off, which opens nothing by itself. */
import { PersonBox } from './PersonBox';
import { useState, type ReactNode } from 'react';
import { sure } from '../Ask';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { Allowed } from './Allowed';
import { codeWord } from '../plainWords';

const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '');
function useDo() { const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<unknown>, ok = '') => { setBusy(true); setMsg(''); try { await fn(); setMsg(ok); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  return { busy, msg, go }; }
const Text = ({ label, v, on, max = 300, type = 'text' }: { label: string; v: string; on: (v: string) => void; max?: number; type?: string }) => <input aria-label={label} placeholder={label} type={type} autoComplete={type === 'password' ? 'current-password' : 'off'} maxLength={max} value={v} onChange={e => on(e.target.value)} />;

type Doc = { current: string; acceptedVersion: string | null; accepted: boolean; needsConsent: boolean; at: number | null };
function Legal() { const { Card } = KIT; const [id, setId] = useState(''); const { busy, msg, go } = useDo(); const [c, setC] = useState<{ userId: string; state: Record<string, Doc> } | null>(null); const [n, setN] = useState<{ handle: string; nominee: Record<string, unknown> | null } | null>(null);
  const clear = (v: string) => { setId(v); setC(null); setN(null); }; const u = encodeURIComponent(id.trim());
  return <Card title="Agreed documents and nominee"><p className="note">Looking up a nominee is kept in the history.</p><div className="row"><PersonBox aria-label="Person’s id" placeholder="Name, @name or ID" maxLength={40} value={id} onChange={e => clear(e.target.value)} />
    <button className="btn sm" disabled={busy || !id.trim()} onClick={() => go(async () => setC(await api(`/admin/privacy/consents?userId=${u}`)))}>Agreed documents</button><button className="btn sm ghost" disabled={busy || !id.trim()} onClick={() => go(async () => setN(await api(`/admin/users/${u}/nominee`)))}>Nominee</button></div>
    {msg ? <p className="small" role="alert">{msg}</p> : null}
    {c ? <table className="tbl mt"><thead><tr><th>Document</th><th>Agreed to</th><th>Now in force</th></tr></thead><tbody>{Object.entries(c.state).map(([d, s]) => <tr key={d}><td>{d}</td><td>{s.acceptedVersion ? `${s.acceptedVersion}, ${when(s.at)}` : 'Not agreed'}</td><td>{s.current}{s.needsConsent ? ' (must agree)' : ''}</td></tr>)}</tbody></table> : null}
    {n ? <p className="mt">{n.handle}: {n.nominee ? Object.entries(n.nominee).filter(([, v]) => typeof v === 'string').map(([k, v]) => `${k} ${v}`).join(', ') : 'has named nobody.'}</p> : null}</Card>; }

function PasswordCode() { const { Card } = KIT; const [v, setV] = useState({ id: '', pw: '', totp: '', why: '' }); const { busy, msg, go } = useDo(); const [code, setCode] = useState<{ code: string; expiresAt: number; message: string } | null>(null);
  const make = async () => { setCode(null); await go(async () => setCode(await api(`/admin/users/${encodeURIComponent(v.id.trim())}/password-reset`, { method: 'POST', body: { password: v.pw, totp: v.totp.trim() || null, reason: v.why.trim() } }))); setV(x => ({ ...x, pw: '', totp: '' })); };
  return <Card title="One-time password code"><p className="note">For somebody who can’t get into their account. Only the owner can make one, after typing their own password. Check who is asking first.</p>
    <div className="row" style={{ flexWrap: 'wrap' }}><Text label="Id of the person who is locked out" max={40} v={v.id} on={id => { setV({ ...v, id }); setCode(null); }} /><Text label="Reason" max={200} v={v.why} on={why => setV({ ...v, why })} /><Text label="Your own password" type="password" max={200} v={v.pw} on={pw => setV({ ...v, pw })} /><Text label="Your two-factor code" max={24} v={v.totp} on={totp => setV({ ...v, totp })} />
      <button className="btn sm danger" disabled={busy || !v.id.trim() || !v.pw || v.why.trim().length < 5} onClick={make}>Make a code</button></div>
    {msg ? <p className="small" role="alert">{msg}</p> : null}{code ? <div className="mt"><p><code>{code.code}</code></p><p className="small">{code.message} Until {when(code.expiresAt)}.</p><button className="btn sm ghost" onClick={() => setCode(null)}>Hide it</button></div> : null}</Card>; }

function ChatHold() { const { Card } = KIT; const r = useApi<{ cid: string; kind: string; reason: string; by: string; at: number }[]>('/admin/conv/holds'); const [v, setV] = useState({ cid: '', kind: 'moderation', why: '' }); const { busy, msg, go } = useDo();
  const put = async () => { if (await go(() => api(`/admin/conv/${encodeURIComponent(v.cid.trim())}/hold`, { method: 'PUT', body: { kind: v.kind, reason: v.why.trim() } }), 'On hold')) setV({ cid: '', kind: 'moderation', why: '' }); r.reload(); };
  return <Card title="Keep a chat’s messages"><p className="note">Messages in a chat on hold aren’t deleted automatically. Staff can’t read them because of it.</p><div className="row"><Text label="Chat id" max={60} v={v.cid} on={cid => setV({ ...v, cid })} /><select aria-label="Kind of hold" value={v.kind} onChange={e => setV({ ...v, kind: e.target.value })}><option value="moderation">for moderation</option><option value="legal">by law</option></select>
    <Text label="Why" v={v.why} on={why => setV({ ...v, why })} /><button className="btn sm" disabled={busy || !v.cid.trim() || v.why.trim().length < 5} onClick={put}>Keep</button></div>{msg ? <p className="small" role="status">{msg}</p> : null}{r.error ? <Off r={r} /> : null}
    {r.data?.length ? <ul className="small">{r.data.map(h => <li key={h.cid}><code>{h.cid}</code> {codeWord(h.kind)}, {h.reason} ({h.by}, {when(h.at)}) <button className="btn sm ghost" disabled={busy} onClick={async () => { if (!await sure('End this hold? The chat’s messages can be deleted automatically again.')) return; await go(() => api(`/admin/conv/${encodeURIComponent(h.cid)}/hold`, { method: 'DELETE' }), 'Ended'); r.reload(); }}>End</button></li>)}</ul> : null}</Card>; }

type Gate = { stage: boolean; signedOff: boolean; signoff: { text?: string; by?: string; approvedAt?: number | null } | null; testers: string[] };
function Location() { const { Card } = KIT; const r = useApi<Gate>('/admin/location/gate'); const [who, setWho] = useState(''); const [why, setWhy] = useState(''); const [text, setText] = useState(''); const { busy, msg, go } = useDo(); const ok = why.trim().length >= 10; const d = r.data; const waits = !!d?.signoff?.text && !d.signoff.approvedAt;
  const post = async (p: string, body: unknown, done: string) => { const x = await go(() => api(p, { method: 'POST', body }), done); r.reload(); return x; };
  return <Card title="Location gate"><p className="note">Places stay closed for everybody except test accounts on a test server. The legal sign-off needs two people and opens nothing by itself.</p>{r.error ? <Off r={r} /> : !d ? <p className="muted">Loading…</p> : <>
    <p>{d.stage ? 'This is a registered test server.' : 'This server is not registered for testing, so places are closed.'} {d.signedOff ? 'Signed off.' : waits ? 'The sign-off waits for a second person.' : 'Not signed off.'}</p>
    <Text label="Reason (10 letters or more)" v={why} on={setWhy} /><div className="row mt"><Text label="Id of a test account" max={40} v={who} on={setWho} /><button className="btn sm" disabled={busy || !who.trim() || !ok} onClick={async () => { if (await post('/admin/location/testers', { userId: who.trim(), reason: why.trim() }, 'Added')) setWho(''); }}>Add</button></div>
    <ul className="small">{d.testers.map(t => <li key={t}><code>{t}</code> <button className="btn sm ghost" disabled={busy || !ok} onClick={() => post(`/admin/location/testers/${encodeURIComponent(t)}/remove`, { reason: why.trim() }, 'Removed')}>Remove</button></li>)}</ul>
    {waits ? <><blockquote>{d.signoff!.text}</blockquote><button className="btn sm" disabled={busy} onClick={() => post('/admin/location/signoff/approve', { text: d.signoff!.text }, 'Signed off')}>I read this and agree, as the second person</button></> : null}
    {d.signoff?.text ? <button className="btn sm danger" disabled={busy || !ok} onClick={() => post('/admin/location/signoff/withdraw', { reason: why.trim() }, 'Withdrawn')}>Withdraw the sign-off</button>
      : <><textarea aria-label="Legal advice" rows={3} maxLength={2000} style={{ width: '100%' }} placeholder="The legal advice (20 letters or more)" value={text} onChange={e => setText(e.target.value)} /><button className="btn sm" disabled={busy || text.trim().length < 20} onClick={async () => { if (await post('/admin/location/signoff', { text: text.trim() }, 'Waits for a second person')) setText(''); }}>Ask for the sign-off</button></>}</>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>; }

const CARDS: [string, () => ReactNode][] = [['privacy', Legal], ['users', PasswordCode], ['privacy', ChatHold], ['config', Location]];
export const AccountTools = () => <Allowed cards={CARDS} />;
