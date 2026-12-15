// LoopVib for Business: the developer website (owner "OK all" 15 Dec, preview board "Business API + missing features", sections 1-6).
// One page at #/developers while bizApi is ON. It reuses what exists, with no second copies: the Business API card (keys, templates,
// use, guide), "Send events to your own system" (webhooks), Billing, Team and the business inbox. Server routes: vibeloop4's biz_api.py.
import { useState } from 'react';
import { api, ApiError, API_URL, rupees, WEB_APP_URL, type Advertiser } from './api';
import { BusinessApi } from './bizApi';
import { BusinessEvents } from './bizTools';
import { planLine, type Panel } from './bizApiModel';
import { devSections, tryProblem } from './devModel';
import { Empty, Field, FormError, Stat, useAction, useLoad } from './ui';

export function Developers({ adv, f }: { adv: Advertiser; f?: Record<string, unknown> | null }) {
  const q = useLoad(() => api<Panel>('/business/api').catch(e => { if (e instanceof ApiError && [403, 404].includes(e.status)) return null; throw e; }), []);
  const c = q.data;
  const live = adv.status === 'approved';
  return (
    <section className="page" data-mscreen="Developers" aria-labelledby="dev-title">
      <h1 id="dev-title">Developers</h1>
      <p className="muted">Connect your shop, booking or billing system to LoopVib. Prices are set by LoopVib; nothing is charged while no price is set.</p>
      <nav aria-label="On this page" className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        {devSections(f).map(([id, label]) => <a key={id} className="btn btn--link" href={`#/developers#${id}`} onClick={e => { e.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' }); }}>{label}</a>)}
      </nav>
      <div id="dev-overview" className="stats">
        <Stat label="Messages, last 30 days" value={c ? c.usage.month.toLocaleString('en-IN') : '—'} note="Test keys not counted" />
        <Stat label="Wallet" value={rupees(adv.wallet)} note="Prepaid, shared with your ads" />
        <Stat label="Plan" value={c ? planLine(c.plan) : '—'} />
        <Stat label="Live keys" value={live ? 'Allowed' : 'After approval'} note={live ? undefined : 'Test keys work now; live keys open when LoopVib approves your business.'} />
      </div>
      {!c && !q.loading && <Empty title="The Business API is not open for your business yet">LoopVib turns it on per business. Ask in Support if you need it.</Empty>}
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
