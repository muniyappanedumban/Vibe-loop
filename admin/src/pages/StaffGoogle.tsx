// Staff sign-in with Google (features.staffGoogleSignIn, OFF). Two parts: the button on the sign-in page, shown only while the server says it is on
// (Google's script is loaded only then), and the card where security staff keep the list of allowed addresses.
import { useEffect, useRef, useState } from 'react';
import { KIT } from '../App';
import { api, useApi, loginStaffGoogle } from '../api';
import { ask } from '../Ask';

type Gsi = { accounts: { id: { initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void; renderButton: (el: HTMLElement, o: Record<string, unknown>) => void } } };
const gsi = () => (window as unknown as { google?: Gsi }).google?.accounts?.id;
type State = { on: boolean; googleReady: boolean; allowed: string[]; max: number };

/** One address on each line; spaces and capitals are cleaned, doubles dropped. */
export const addressesOf = (text: string): string[] => [...new Set(text.split(/[\n,]/).map(x => x.trim().toLowerCase()).filter(Boolean))];
export const badAddress = (list: string[]): string | null => list.find(x => !/^[a-z0-9._%+-]{1,64}@[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(x)) ?? null;

export function StaffGoogleButton({ onTicket, onError }: { onTicket: (t: string) => void; onError: (m: string) => void }) {
  const [id, setId] = useState<string | null>(null); const box = useRef<HTMLDivElement>(null); const [failed, setFailed] = useState(false); const latest = useRef({ onTicket, onError }); latest.current = { onTicket, onError };
  useEffect(() => { let live = true; api<{ enabled: boolean; clientId: string | null }>('/auth/staff/google/config').then(c => { if (live && c.enabled && c.clientId) setId(c.clientId); }).catch(() => {}); return () => { live = false; }; }, []);
  useEffect(() => {
    if (!id) return; let live = true;
    const mount = () => { const g = gsi(); if (!live || !g || !box.current) return;
      g.initialize({ client_id: id, callback: async r => { try { const a = await loginStaffGoogle(r.credential); if (a.mfaTicket) latest.current.onTicket(a.mfaTicket); } catch (e) { latest.current.onError((e as Error).message); } } });
      g.renderButton(box.current, { theme: 'outline', size: 'large', text: 'signin_with', width: 300 }); };
    if (gsi()) mount(); else { const s = document.createElement('script'); s.src = 'https://accounts.google.com/gsi/client'; s.async = true; s.onload = mount; s.onerror = () => live && setFailed(true); document.head.appendChild(s); }
    return () => { live = false; };
  }, [id]);
  if (!id) return null;
  return failed ? <p className="muted small" role="status">Google sign-in didn’t load. Use your password.</p> : <div ref={box} style={{ minHeight: 44, marginTop: 10 }} />;
}

export function StaffGoogleCard({ say }: { say: (m: string) => void }) {
  const { Card, Pill } = KIT; const q = useApi<State>('/admin/staff-google'); const [text, setText] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (q.error) return <Card title="Staff sign-in with Google"><p className="muted">Only security staff can open this list.</p></Card>;
  if (!q.data) return <Card title="Staff sign-in with Google"><p className="muted">Loading…</p></Card>;
  const d = q.data; const shown = text ?? d.allowed.join('\n'); const list = addressesOf(shown); const bad = badAddress(list); const dirty = text !== null && list.join('\n') !== d.allowed.join('\n');
  const save = async () => { const reason = await ask(`Allow ${list.length} address${list.length === 1 ? '' : 'es'} to sign in with Google?\nWhy? (kept in the history)`); if (reason === null) return;
    if (reason.trim().length < 5) { say('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    setBusy(true); try { await api('/admin/staff-google', { method: 'PUT', body: { allowed: list, reason: reason.trim() } }); say('Saved successfully.'); setText(null); q.reload(); } catch (e) { say(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <Card title="Staff sign-in with Google" extra={<Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'On' : 'Off'}</Pill>}>
    <p className="muted">Staff on this list can sign in to the admin panel with their Google account. The second step is still asked every time, and an account without one is refused. No account is ever made this way.</p>
    {!d.on ? <p className="note">It is switched off. Turn on “Staff sign-in with Google” in Switch desk to use it. The list can be kept ready now.</p> : null}
    {d.on && !d.googleReady ? <p className="note">“Sign in with Google” has no client ID yet. Add it under Plugs first.</p> : null}
    <label className="lbl" htmlFor="sg-list">Allowed addresses, one on each line</label>
    <textarea id="sg-list" rows={5} style={{ width: '100%', maxWidth: 520 }} value={shown} onChange={e => setText(e.target.value)} placeholder="name@yourcompany.in" />
    {bad ? <p className="errbox" role="alert">Not an email address: {bad}</p> : null}{list.length > d.max ? <p className="errbox" role="alert">At most {d.max} addresses.</p> : null}
    <div className="row mt"><button className="btn sm" disabled={busy || !dirty || !!bad || list.length > d.max} onClick={save}>Review and save</button><span className="muted small">{d.allowed.length} allowed now</span></div>
  </Card>;
}
