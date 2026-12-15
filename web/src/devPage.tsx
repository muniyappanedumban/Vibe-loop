// LoopVib for Business: the developer website (owner "OK all" 15 Dec, preview board "Business API + missing features", sections 1-6).
// One page at #/developers while bizApi is ON. It reuses what exists, with no second copies: the Business API card (keys, templates,
// use, guide), "Send events to your own system" (webhooks), Billing, Team and the business inbox. Server routes: vibeloop4's biz_api.py.
import { useEffect, useState, type ReactNode } from 'react';
import { api, ApiError, API_URL, rupees, when, type Advertiser } from './api';
import { OrgPage } from './extra';
import { BusinessApi } from './bizApi';
import { BusinessEvents } from './bizTools';
import { planLine, type Panel } from './bizApiModel';
import { Logo } from './brand';
import { Icon } from './icons';
import { accessProblem, accessTicket, apiMoves, callName, callResult, devLooks, devSections, LOOK_WORDS, openRequest, pickLook, saveLook, savedLook, tryProblem, type Call, type DevLook, type DevPart } from './devModel';
import { applySkyline } from './skyline';
import { Empty, ErrorBox, Field, FormError, Loading, Stat, useAction, useLoad } from './ui';

export function Developers({ adv, f, part }: { adv: Advertiser; f?: Record<string, unknown> | null; part: DevPart }) {
  const q = useLoad(() => api<Panel>('/business/api').catch(e => { if (e instanceof ApiError && [403, 404].includes(e.status)) return null; throw e; }), []);
  const c = q.data;
  if (part === 'team') return <OrgPage />;      // the one team page: roles, seats and invites are the same in both places
  if (part === 'inbox') return <Inbox />;
  return (
    <section className="page" data-mscreen="Developers" aria-labelledby="dev-title">
      <h1 id="dev-title">{devSections(f).find(([p]) => p === part)?.[1]}</h1>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : q.loading && !c && (part === 'logs' || part === 'try') ? <Loading /> : null}
      {part === '' && <><p className="muted">Connect your shop, booking or billing system to LoopVib. Prices are set by LoopVib; nothing is charged while no price is set.</p>
        <div className="stats">
          <Stat label="Messages, last 30 days" value={c ? c.usage.month.toLocaleString('en-IN') : '—'} note="Test keys not counted" />
          <Stat label="Wallet" value={rupees(adv.wallet)} note="Prepaid, shared with your ads" />
          <Stat label="Plan" value={c ? planLine(c.plan) : '—'} />
          <Stat label="Live keys" value={c ? 'Allowed' : 'After approval'} note={c ? undefined : 'Keys open when LoopVib allows your business.'} />
        </div></>}
      {!c && !q.loading && !q.error && (part === '' || part === 'keys' || part === 'try' || part === 'logs') && <AskAccess business={adv.businessName} />}
      {part === 'keys' && <BusinessApi />}
      {c && part === '' && <section className="card"><h2>Start here</h2><ol><li><a href="#/developers/keys">Make a key</a> and copy it. It is shown once.</li>{devSections(f).some(([p]) => p === 'try') && <li><a href="#/developers/try">Try it</a> with a test key.</li>}<li><a href="#/developers/logs">Check the logs</a> to see each call and its answer.</li></ol></section>}
      {c && part === 'try' && <TryIt />}
      {part === 'webhooks' && <BusinessEvents />}
      {c && part === 'logs' && <Logs />}
      {part === 'billing' && <Bill adv={adv} c={c} />}
    </section>
  );
}

function Logs() {
  const q = useLoad(() => api<{ items: Call[]; days: number; most: number }>('/business/api/logs'), []);
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (!q.data) return <Loading />;
  const { items, days, most } = q.data;
  return <section className="card"><div className="row"><h2 className="grow">API calls</h2><button type="button" className="btn" onClick={q.reload}>Refresh</button></div>
    <p className="small muted">The newest {most} calls of the last {days} days. Messages and customers are never written here. Answers from your own system are under <a href="#/developers/webhooks">Webhooks</a>.</p>
    {items.length ? <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>{items.map((x, i) => { const r = callResult(x); return <li key={`${x.at}-${i}`} className="row" style={{ padding: '10px 0', borderTop: '1px solid var(--line)' }}>
      <span className="grow" style={{ flexBasis: 200 }}><b>{callName(x.call)}</b><br /><span className="small muted">{when(x.at)} · {x.key} …{x.last4}{x.test ? ' · test key' : ''}</span></span><span className={`pill pill--${r.ok ? 'ok' : 'warn'}`} style={{ whiteSpace: 'normal' }}>{r.text}</span></li>; })}</ul>
      : <Empty title="No calls yet">Each call you make with a key is listed here.</Empty>}
  </section>;
}

function Bill({ adv, c }: { adv: Advertiser; c: Panel | null }) {
  const moves = apiMoves(adv.walletHistory);
  return <><div className="stats"><Stat label="Wallet" value={rupees(adv.wallet)} note="Prepaid, shared with your ads" /><Stat label="Plan" value={c ? planLine(c.plan) : '—'} note="Prices are set by LoopVib" /><Stat label="Messages, last 30 days" value={c ? c.usage.month.toLocaleString('en-IN') : '—'} note="Test keys not counted" /></div>
    <div className="row"><a className="btn btn--primary" href="#/billing">Add money</a><a className="btn" href="#/invoices">Bills and invoices</a></div>
    <section className="card"><h2>Charged for API messages</h2>
      {moves.length ? <div className="table-wrap"><table><thead><tr><th scope="col">When (IST)</th><th scope="col">Amount</th></tr></thead><tbody>{moves.map((e, i) => <tr key={i}><td className="nowrap">{when(e.at)}</td><td>{rupees(e.amount)}</td></tr>)}</tbody></table></div>
        : <Empty title="Nothing charged">Charges for API messages are listed here. Test keys are never charged.</Empty>}</section></>;
}

type Who = { id: string; name: string; handle: string };
type Msg = { id: string; from: 'business' | 'customer'; team: boolean; text: string; file: string | null; at: number };
type Box = { business: string; role: string; canAssign: boolean; me: string; team: (Who & { role: string })[]; items: { id: string; customer: Who | null; assignee: Who | null; last: Msg | null; waiting: boolean }[] };
/** The shared inbox the app already has (GET /biz-inbox): only chats the customer agreed to share with the team. */
function Inbox() {
  const [filter, setFilter] = useState<'all' | 'mine' | 'free'>('all'); const [open, setOpen] = useState<string | null>(null);
  const q = useLoad(() => api<Box>(`/biz-inbox?filter=${filter}`).catch(e => { if (e instanceof ApiError && e.status === 404) return null; throw e; }), [filter]);
  const b = q.data;
  return <section className="page" data-mscreen="DevInbox"><h1>Customer inbox</h1>
    {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : q.loading && !b ? <Loading /> : !b ? <Empty title="The team inbox is turned off">LoopVib has not turned it on for your business yet.</Empty> : <>
      <p className="muted">Chats that customers agreed to share with your team. {b.business} is the name they see.</p>
      <div className="row" role="group" aria-label="Show">{([['all', 'All'], ['mine', 'Mine'], ['free', 'Nobody yet']] as const).map(([k, l]) => <button key={k} type="button" className={filter === k ? 'btn btn--primary' : 'btn'} aria-pressed={filter === k} onClick={() => { setFilter(k); setOpen(null); }}>{l}</button>)}</div>
      {!b.items.length && <Empty title="No chats here">In Hush, open a customer's chat and ask to share it with your team.</Empty>}
      {b.items.map(x => <section key={x.id} className="card"><div className="row"><div className="grow"><b>{x.customer?.name ?? 'Customer'}</b> {x.waiting && <span className="pill pill--warn">Waiting</span>}<br /><span className="small muted">{x.last ? x.last.text || x.last.file : 'No messages yet'} · {x.assignee ? x.assignee.name : 'Nobody yet'}</span></div>
        <button type="button" className="btn" aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? null : x.id)}>{open === x.id ? 'Close' : 'Open'}</button></div>
        {open === x.id && <Thread id={x.id} box={b} assignee={x.assignee?.id ?? ''} done={q.reload} />}</section>)}</>}
  </section>;
}
function Thread({ id, box, assignee, done }: { id: string; box: Box; assignee: string; done: () => void }) {
  const at = `/biz-inbox/${encodeURIComponent(id)}`; const q = useLoad(() => api<{ messages: Msg[]; more: boolean }>(at), [at]); const a = useAction(); const [text, setText] = useState('');
  const give = (to: string) => a.run(async () => { await api(`${at}/assign`, { method: 'POST', body: { userId: to || null } }); done(); });
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (!q.data) return <Loading />;
  return <div style={{ marginTop: 12 }}>
    {q.data.more && <p className="small muted">Earlier messages are in Hush.</p>}
    <ul style={{ listStyle: 'none', padding: 0, margin: 0, maxHeight: 360, overflowY: 'auto' }} tabIndex={0} aria-label="Messages">{q.data.messages.map(m => <li key={m.id} style={{ margin: '8px 0', textAlign: m.from === 'business' ? 'right' : 'left' }}><span className="small muted">{m.from === 'business' ? (m.team ? 'Your team' : box.business) : 'Customer'} · {when(m.at)}</span><br /><span style={{ overflowWrap: 'anywhere', whiteSpace: 'pre-wrap' }}>{m.text || m.file}</span></li>)}</ul>
    <form onSubmit={e => { e.preventDefault(); a.run(async () => { if (!text.trim()) throw new Error('Write a message.'); await api(`${at}/reply`, { method: 'POST', body: { text: text.trim() } }); setText(''); q.reload(); done(); }); }}>
      <Field label="Reply"><textarea rows={2} maxLength={4000} value={text} onChange={e => setText(e.target.value)} /></Field>
      <FormError err={a.err} /><div className="row"><button className="btn btn--primary" disabled={a.busy}>Send</button>
        {box.canAssign ? null
          : assignee === box.me ? <button type="button" className="btn" disabled={a.busy} onClick={() => give('')}>Give it back</button> : !assignee && <button type="button" className="btn" disabled={a.busy} onClick={() => give(box.me)}>I will answer</button>}</div>
      {box.canAssign && <Field label="Who answers"><select disabled={a.busy} value={assignee} onChange={e => give(e.target.value)}><option value="">Nobody yet</option>{box.team.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}</select></Field>}
    </form></div>;
}

/** Playground: one real request with a key the developer pastes. Use a test key: it reaches only your own team and is never billed. */
function TryIt() {
  const a = useAction(); const [key, setKey] = useState(''); const [to, setTo] = useState(''); const [text, setText] = useState('Your order is ready.'); const [out, setOut] = useState('');
  const send = () => a.run(async () => {
    const p = tryProblem(key, to, text); if (p) throw new Error(p);
    const r = await fetch(`${API_URL}/business-api/messages`, { method: 'POST', headers: { Authorization: `Bearer ${key.trim()}`, 'Content-Type': 'application/json', 'Idempotency-Key': `try-${Date.now()}` }, body: JSON.stringify({ to: to.trim(), text: text.trim() }) });
    setOut(`${r.status} ${JSON.stringify(await r.json().catch(() => null))}`);
  });
  return <section className="card"><h2>Try a request</h2>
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
export function DevShell({ cfg, f, business, part, signOut, children }: { cfg: Cfg; part: DevPart; f?: Record<string, unknown> | null; business?: string; signOut: () => void; children: ReactNode }) {
  const [menu, setMenu] = useState(false); const looks = devLooks(cfg);
  const [look, setLook] = useState<DevLook | null>(null);
  useEffect(() => { setLook(pickLook(cfg, savedLook())); }, [cfg]);
  useEffect(() => { applySkyline(cfg); return () => applySkyline(cfg); }, [look, cfg]);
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
      {devSections(f).map(([id, label]) => <a key={id} href={`#/developers${id && '/' + id}`} aria-current={part === id ? 'page' : undefined} onClick={() => setMenu(false)}>{label}</a>)}
      <a href="#/campaigns" className="small">Open Ads Manager</a>
      {looks.length > 1 && <div role="group" aria-label="Look" className="row" style={{ flexWrap: 'wrap', padding: 12, gap: 6 }}>{looks.map(l => <button key={l} type="button" className="btn" aria-pressed={look === l} style={look === l ? { borderColor: 'var(--brand)', boxShadow: 'inset 0 0 0 1px var(--brand)' } : undefined} onClick={() => { saveLook(l); setLook(l); }}>{LOOK_WORDS[l]}</button>)}</div>}
    </nav>
    <main id="main" tabIndex={-1}>{children}</main>
  </div>;
}
