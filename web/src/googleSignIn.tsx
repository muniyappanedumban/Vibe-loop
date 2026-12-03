// ONE LIST 874 (port of a25334ddc): "Sign in with Google" on the Ads Manager sign-in card. Shown only when an admin switched it on and gave
// an OAuth client id (GET /auth/google/config). Google's script is loaded only then. The server checks the token and never creates an account.
import { useEffect, useRef, useState } from 'react';
import { api, ApiError } from './api';
import { googleOn, NO_GOOGLE_ACCOUNT, type GoogleConfig, type SignInAnswer } from './signinFlow';
import { useLoad } from './ui';

type Gsi = { accounts: { id: { initialize: (o: { client_id: string; callback: (r: { credential: string }) => void }) => void; renderButton: (el: HTMLElement, o: Record<string, unknown>) => void } } };
const gsi = () => (window as unknown as { google?: Gsi }).google?.accounts?.id;

export function GoogleSignIn({ run, done }: { run: (f: () => Promise<void>) => void; done: (r: SignInAnswer) => void }) {
  const q = useLoad(() => api<GoogleConfig>('/auth/google/config').catch(() => null), []);
  const id = googleOn(q.data); const box = useRef<HTMLDivElement>(null); const [failed, setFailed] = useState(false);
  const latest = useRef({ run, done }); latest.current = { run, done };
  useEffect(() => {
    if (!id) return; let live = true;
    const mount = () => { const g = gsi(); if (!live || !g || !box.current) return;
      g.initialize({ client_id: id, callback: r => latest.current.run(async () => {
        try { latest.current.done(await api<SignInAnswer>('/auth/google', { method: 'POST', body: { idToken: r.credential } })); }
        catch (e) { throw e instanceof ApiError && e.status === 404 ? new Error(NO_GOOGLE_ACCOUNT) : e; } }) });
      g.renderButton(box.current, { theme: 'outline', size: 'large', text: 'signin_with', width: 300 }); };
    if (gsi()) mount(); else { const s = document.createElement('script'); s.src = 'https://accounts.google.com/gsi/client'; s.async = true; s.onload = mount; s.onerror = () => live && setFailed(true); document.head.appendChild(s); }
    return () => { live = false; };
  }, [id]);
  if (!id) return null;
  return failed ? <p className="muted small" role="status">Google sign-in didn’t load. Use a code instead.</p> : <div ref={box} data-google-signin style={{ minHeight: 44, marginTop: 8 }} />;
}
