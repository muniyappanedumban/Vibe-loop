// LoopVib for Business: the developer website (owner "OK all" 15 Dec, preview board "Business API + missing features", sections 1-6).
// One page at #/developers while bizApi is ON. It reuses what exists, with no second copies: the Business API card (keys, templates,
// use, guide), "Send events to your own system" (webhooks), Billing, Team and the business inbox. Server routes: vibeloop4's biz_api.py.
import { useEffect, useState, type ReactNode } from 'react';
import { api, ApiError, API_URL, rupees, WEB_APP_URL, type Advertiser } from './api';
import { BusinessApi } from './bizApi';
import { BusinessEvents } from './bizTools';
import { planLine, type Panel } from './bizApiModel';
import { Logo } from './brand';
import { Icon } from './icons';
import { accessProblem, accessTicket, devLooks, devSections, LOOK_WORDS, openRequest, pickLook, saveLook, savedLook, tryProblem, type DevLook } from './devModel';
import { applySkyline } from './skyline';
import { Empty, Field, FormError, Stat, useAction, useLoad } from './ui';

export function Developers({ adv, f }: { adv: Advertiser; f?: Record<string, unknown> | null }) {
  const q = useLoad(() => api<Panel>('/business/api').catch(e => { if (e instanceof ApiError && [403, 404].includes(e.status)) return null; throw e; }), []);
  const c = q.data;
  return (
    <section className="page" data-mscreen="Developers" aria-labelledby="dev-title">
      <h1 id="dev-title">Dashboard</h1>
      <p className="muted">Connect your shop, booking or billing system to LoopVib. Prices are set by LoopVib; nothing is charged while no price is set.</p>
      <div id="dev-overview" className="stats">
        <Stat label="Messages, last 30 days" value={c ? c.usage.month.toLocaleString('en-IN') : '—'} note="Test keys not counted" />
        <Stat label="Wallet" value={rupees(adv.wallet)} note="Prepaid, shared with your ads" />
        <Stat label="Plan" value={c ? planLine(c.plan) : '—'} />
        <Stat label="Live keys" value={c ? 'Allowed' : 'After approval'} note={c ? undefined : 'Keys open when LoopVib allows your business.'} />
      </div>
      {!c && !q.loading && <AskAccess business={adv.businessName} />}
      <div id="dev-keys"><BusinessApi /></div>
      {c && devSections(f).some(([id]) => id === "dev-try") && <TryIt />}
      <div id="dev-webhooks"><BusinessEvents /></div>
      <section id="dev-logs" className="card"><h2>Logs</h2><Empty title="No logs to show yet">Each request and webhook call will be listed here with its time (IST) and answer.</Empty></section>
      <section id="dev-more" className="card"><h2>Inbox, billing and team</h2>
        <ul className="small">
          <li><a href={`${WEB_APP_URL}?space=hush`}>Customer inbox in Hush</a>: replies from people, assigned to your staff.</li>
          <li><a href="#/billing">Billing and wallet</a>: add money, bills (GST invoices).</li>
          <li><a href="#/team">Team and roles</a>: only the owner can make or revoke keys.</li>
        </ul>
      </section>
    </section>
  );
}

/** Playground: one real request with a key the developer pastes. Use a test key: it reaches only your own team and is never billed. */
function TryIt() {
  const a = useAction(); const [key, setKey] = useState(''); const [to, setTo] = useState(''); const [text, setText] = useState('Your order is ready.'); const [out, setOut] = useState('');
  const send = () => a.run(async () => {
    const p = tryProblem(key, to, text); if (p) throw new Error(p);
    const r = await fetch(`${API_URL}/business-api/messages`, { method: 'POST', headers: { Authorization: `Bearer ${key.trim()}`, 'Content-Type': 'application/json', 'Idempotency-Key': `try-${Date.now()}` }, body: JSON.stringify({ to: to.trim(), text: text.trim() }) });
    setOut(`${r.status} ${JSON.stringify(await r.json().catch(() => null))}`);
  });
  return <section id="dev-try" className="card"><h2>Try a request</h2>
    <p className="small muted">Paste a test key. It reaches only your own team and is never billed. The key is not saved.</p>
    <form onSubmit={e => { e.preventDefault(); send(); }}>
      <Field label="Key"><input value={key} onChange={e => setKey(e.target.value)} autoComplete="off" spellCheck={false} placeholder="lvb_test_…" /></Field>
      <div className="grid2"><Field label="To (customer ID)"><input value={to} onChange={e => setTo(e.target.value)} /></Field>
        <Field label="Message"><input value={text} onChange={e => setText(e.target.value)} maxLength={1000} /></Field></div>
      <FormError err={a.err} /><div className="row"><button className="btn btn--primary" disabled={a.busy}>Send test</button></div>
    </form>
    {out && <pre className="small" role="status" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{out}</pre>}
  </section>;
}

/** Point 68: one button that asks our staff, through the support desk that already exists. Nothing opens by itself. */
function AskAccess({ business }: { business: string }) {
  const a = useAction(); const [about, setAbout] = useState(''); const [id, setId] = useState('');
  const mine = useLoad(() => api<{ id: string; details?: string; status?: string }[]>('/speakup/mine').catch(() => []), []);
  const open = id || openRequest(mine.data);
  const send = () => a.run(async () => { const p = accessProblem(about); if (p) throw new Error(p); setId((await api<{ id: string }>('/support/tickets', { method: 'POST', body: accessTicket(business, about) })).id); });
  return <section className="card" aria-labelledby="dev-ask"><h2 id="dev-ask">The Business API is not open for your business yet</h2>
    {mine.loading ? <p className="muted">Loading…</p> : open ? <p role="status">You asked for access. Our staff check your business and answer in <a href={`#/support/${encodeURIComponent(open)}`}>your request</a>.</p>
      : <form onSubmit={e => { e.preventDefault(); send(); }}>
        <p className="muted">LoopVib opens it for one business at a time, after a check by our staff.</p>
        <Field label="What will you use it for?" hint="Like order updates from your shop"><textarea rows={3} maxLength={500} value={about} onChange={e => setAbout(e.target.value)} /></Field>
        <FormError err={a.err} /><div className="row"><button className="btn btn--primary" disabled={a.busy}>{a.busy ? 'Sending…' : 'Ask for access'}</button></div>
      </form>}
  </section>;
}

type Cfg = Parameters<typeof devLooks>[0] & Parameters<typeof applySkyline>[0];
/** Point 67: the developer website's own frame (name, menu, looks), separate from the Ads Manager. Same sign-in, same business account. */
export function DevShell({ cfg, f, business, signOut, children }: { cfg: Cfg; f?: Record<string, unknown> | null; business?: string; signOut: () => void; children: ReactNode }) {
  const [menu, setMenu] = useState(false); const looks = devLooks(cfg);
  const [look, setLook] = useState<DevLook | null>(null);
  useEffect(() => { setLook(pickLook(cfg, savedLook())); }, [cfg]);
  useEffect(() => { applySkyline(cfg); return () => applySkyline(cfg); }, [look, cfg]);
  const jump = (id: string) => { setMenu(false); document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); };
  return <div className="shell">
    <a className="skip" href="#main" onClick={e => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
    <header className="top">
      <button className="btn btn--icon menu-btn" aria-expanded={menu} aria-controls="nav" onClick={() => setMenu(!menu)} aria-label="Menu"><Icon name="menu" size={20} /></button>
      <span className="brand"><Logo /><span>LoopVib <b>for Business</b></span></span>
      <span className="grow" />
      {business && <span className="muted small biz">{business}</span>}
      <button className="btn btn--link" onClick={signOut}>Sign out</button>
    </header>
    <nav id="nav" className={`side${menu ? ' open' : ''}`} aria-label="LoopVib for Business">
      {devSections(f).map(([id, label]) => <a key={id} href={`#${id}`} onClick={e => { e.preventDefault(); jump(id); }}>{label}</a>)}
      <a href="#/campaigns" className="small">Open Ads Manager</a>
      {looks.length > 1 && <div role="group" aria-label="Look" className="row" style={{ flexWrap: 'wrap', padding: 12, gap: 6 }}>{looks.map(l => <button key={l} type="button" className="btn" aria-pressed={look === l} style={look === l ? { borderColor: 'var(--brand)', boxShadow: 'inset 0 0 0 1px var(--brand)' } : undefined} onClick={() => { saveLook(l); setLook(l); }}>{LOOK_WORDS[l]}</button>)}</div>}
    </nav>
    <main id="main" tabIndex={-1}>{children}</main>
  </div>;
}
