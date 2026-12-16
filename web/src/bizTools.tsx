// Three business tools whose server part had no page (register of 14 Dec): automatic top-up (adAutoTopup, test mode only), events to the
// business's own system (bizWebhooks) and the public page (publicSite.business). Each draws nothing while its switch is off or this role may not use it.
import { useState } from 'react';
import { api, ApiError, API_URL, rupees, when } from './api';
import { ask } from './ask';
import { CopyButton, Field, FormError, useAction, useLoad } from './ui';
import { eventName, hookProblem, pageLink, readAuto, resultText, type Auto, type Hook, type Page } from './bizToolsModel';

/** null when the switch is off, the server is older, or the role may not see it. Anything else is a real error. */
const quiet = <T,>(p: Promise<T>) => p.catch(e => { if (e instanceof ApiError && [403, 404, 405].includes(e.status)) return null; throw e; });
const rs = (p: number) => p ? String(p / 100) : '';

/** pay: top-ups are switched on for this person. While they are off it shows only to switch off what is on. */
export function AutoTopup({ min, pay }: { min: number; pay: boolean }) {
  const q = useLoad(() => quiet(api<Auto>('/business/wallet/auto-topup')), []);
  if (!q.data || !q.data.switch || (!pay && !q.data.enabled)) return null;
  return <AutoForm key={q.data.enabled ? 'on' : 'off'} c={q.data} min={min} done={q.reload} pay={pay} />;
}
function AutoForm({ c, min, done, pay }: { c: Auto; min: number; done: () => void; pay: boolean }) {
  const [below, setBelow] = useState(rs(c.thresholdPaise)); const [amount, setAmount] = useState(rs(c.amountPaise)); const [cap, setCap] = useState(rs(c.monthlyCapPaise));
  const a = useAction(); const [saved, setSaved] = useState('');
  const put = (enabled: boolean) => a.run(async () => {
    setSaved('');
    if (!enabled) { await api('/business/wallet/auto-topup', { method: 'PUT', body: { enabled: false, thresholdPaise: c.thresholdPaise, amountPaise: c.amountPaise, monthlyCapPaise: c.monthlyCapPaise } }); done(); return; }
    const v = readAuto(below, amount, cap, min); if (typeof v === 'string') throw new Error(v);
    if (!await ask(`Add ${rupees(v.amountPaise)} each time your ad wallet goes below ${rupees(v.thresholdPaise)}, at most ${rupees(v.monthlyCapPaise)} in one month?`, c.enabled ? 'Save' : 'Turn on')) return;
    await api('/business/wallet/auto-topup', { method: 'PUT', body: { enabled: true, mandateAccepted: true, ...v } }); setSaved('Saved.'); done();
  });
  return (
    <form className="card" data-mscreen="AutoTopup" onSubmit={e => { e.preventDefault(); put(true); }}>
      <h2>Automatic top-up {c.enabled ? <span className="pill pill--ok">On</span> : <span className="pill pill--muted">Off</span>}</h2>
      <p className="muted small">Adds money when your ad wallet gets low, so your ads don’t stop. Test mode: only test money is added and nothing is charged to you.</p>
      <div className="grid2">
        <Field label="When the wallet goes below (₹)"><input inputMode="decimal" value={below} onChange={e => setBelow(e.target.value)} required /></Field>
        <Field label="Add each time (₹)" hint={`At least ${rupees(min)}`}><input inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} required /></Field>
        <Field label="Most in one month (₹)" hint={c.enabled ? `${rupees(c.usedThisMonth)} added this month` : undefined}><input inputMode="decimal" value={cap} onChange={e => setCap(e.target.value)} required /></Field>
      </div>
      <FormError err={a.err} />{saved && !a.err && <p className="small" role="status">{saved}</p>}
      <div className="row">{pay && <button className="btn btn--primary" disabled={a.busy}>{a.busy ? 'Saving…' : c.enabled ? 'Save' : 'Turn on'}</button>}
        {c.enabled && <button type="button" className="btn" disabled={a.busy} onClick={() => put(false)}>Turn off</button>}</div>
    </form>
  );
}

export function BusinessEvents() {
  const q = useLoad(() => quiet(api<Hook>('/business/webhook')), []);
  const a = useAction(); const [url, setUrl] = useState<string | null>(null); const [key, setKey] = useState(''); const [note, setNote] = useState('');
  const c = q.data; if (!c) return null;
  const address = url ?? c.url;
  const save = (on: boolean) => a.run(async () => { setNote(''); const p = address.trim() || on ? hookProblem(address) : ''; if (p) throw new Error(p);
    await api('/business/webhook', { method: 'PUT', body: { url: address.trim(), on, events: c.events?.length ? c.events : ['lead.created'] } }); setUrl(null); setNote(on ? 'Events are on.' : 'Saved. Events are off.'); q.reload(); });
  const newKey = () => a.run(async () => { setNote(''); if (c.hasSecret && !await ask('Make a new key? The old key stops working at once.', 'Make a new key')) return;
    setKey((await api<{ secret: string }>('/business/webhook/secret', { method: 'POST' })).secret); q.reload(); });
  return (
    <section className="card" data-mscreen="BusinessEvents" aria-labelledby="events-title">
      <h2 id="events-title">Send events to your own system {c.on ? <span className="pill pill--ok">On</span> : <span className="pill pill--muted">Off</span>}</h2>
      <p className="muted small">For your website or software team. When a new lead arrives, we tell your system at this address. The message holds no names or answers; your system reads the lead in the Ads Manager.</p>
      <form onSubmit={e => { e.preventDefault(); save(c.on); }}>
        <Field label="Address of your system"><input type="url" value={address} onChange={e => setUrl(e.target.value)} placeholder="https://" maxLength={300} autoComplete="off" /></Field>
        <p className="small">{c.hasSecret ? `Your key ends in ${c.secretHint ?? '…'}. It proves that a message comes from us.` : 'Make a key first. It proves that a message comes from us.'}</p>
        {key && <div className="state" role="status"><p><b>Copy this key now. We show it only once.</b></p><p style={{ overflowWrap: 'anywhere' }}>{key}</p>
          <div className="row"><CopyButton text={key} label="Copy key" /><button type="button" className="btn" onClick={() => setKey('')}>I have saved it</button></div></div>}
        <FormError err={a.err} />{note && !a.err && <p className="small" role="status">{note}</p>}
        <div className="row"><button type="button" className="btn" disabled={a.busy} onClick={newKey}>{c.hasSecret ? 'Make a new key' : 'Make a key'}</button>
          <button className="btn" disabled={a.busy || address.trim() === c.url}>Save address</button>
          <button type="button" className={c.on ? 'btn' : 'btn btn--primary'} disabled={a.busy || (!c.on && (!c.hasSecret || !address.trim()))} onClick={() => save(!c.on)}>{c.on ? 'Turn off' : 'Turn on'}</button>
          {c.on && <button type="button" className="btn" disabled={a.busy} onClick={() => a.run(async () => { await api('/business/webhook/test', { method: 'POST' }); setNote('A test is on its way. Look at the list below in a minute.'); })}>Send a test</button>}</div>
      </form>
      {c.log.length > 0 && <details><summary>Last messages</summary>
        <div className="table-wrap"><table><thead><tr><th scope="col">When (IST)</th><th scope="col">Event</th><th scope="col">Result</th></tr></thead>
          <tbody>{c.log.map((x, i) => { const r = resultText(x.result); return <tr key={`${x.id}-${i}`}><td className="nowrap">{when(x.at * 1000)}</td><td>{eventName(x.event)}</td><td><span className={`pill pill--${r.ok ? 'ok' : 'warn'}`}>{r.text}</span></td></tr>; })}</tbody></table></div>
        <button type="button" className="btn btn--link" onClick={q.reload}>Refresh</button></details>}
    </section>
  );
}

export function PublicPage() {
  const q = useLoad(() => quiet(api<Page>('/org/public-page')), []);
  const a = useAction(); const [about, setAbout] = useState<string | null>(null); const [note, setNote] = useState('');
  const c = q.data; if (!c || (!c.open && !c.on)) return null;
  const words = about ?? c.about; const link = pageLink(API_URL, c.path);
  const save = (on: boolean) => a.run(async () => { setNote('');
    if (on && !c.on && !await ask('Show this page to everybody? People can open it without signing in, and search engines can list it.', 'Show it')) return;
    await api('/org/public-page', { method: 'PUT', body: { on, about: words } }); setAbout(null); setNote('Saved.'); q.reload(); });
  return (
    <form className="card" data-mscreen="PublicPage" onSubmit={e => { e.preventDefault(); save(c.on); }}>
      <h2>Your public page {c.on ? <span className="pill pill--ok">Shown</span> : <span className="pill pill--muted">Hidden</span>}</h2>
      <p className="muted small">A page that anyone can open without an account. It shows your business name, kind of business, state, the words below and your updates. It never shows a person, phone number, email or address.</p>
      <Field label="About your business" hint={`${words.length} of 600`}><textarea value={words} onChange={e => setAbout(e.target.value)} maxLength={600} rows={4} /></Field>
      <FormError err={a.err} />{note && !a.err && <p className="small" role="status">{note}</p>}
      <div className="row"><button className="btn" disabled={a.busy || words === c.about}>Save words</button>
        <button type="button" className={c.on ? 'btn' : 'btn btn--primary'} disabled={a.busy} onClick={() => save(!c.on)}>{c.on ? 'Hide the page' : 'Show the page'}</button>
        {c.on && <><a className="btn" href={link} target="_blank" rel="noopener noreferrer">Open the page</a><CopyButton text={link} label="Copy link" /></>}</div>
    </form>
  );
}
