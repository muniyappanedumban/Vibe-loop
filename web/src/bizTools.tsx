// Three business tools whose server part had no page (register of 14 Dec): automatic top-up (adAutoTopup, test mode only), events to the
// business's own system (bizWebhooks) and the public page (publicSite.business). Each draws nothing while its switch is off or this role may not use it.
import { useState } from 'react';
import { api, ApiError, API_URL, download, fromIstInput, rupees, toIstInput, uploadMedia, when } from './api';
import { ask } from './ask';
import { CopyButton, Field, FormError, useAction, useLoad } from './ui';
import { eventName, hookProblem, pageLink, readAuto, resultText, webProblem, webState, type Auto, type Hook, type Page, type Web, type WebPage } from './bizToolsModel';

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

/** The report as a PDF (features.adsReportPdf, OFF): the button is there only while the switch is on; the server asks for the switch again. */
export function ReportPdf({ id }: { id: string }) {
  const q = useLoad(() => quiet(api<{ features?: Record<string, boolean> }>('/app-config')), []); const a = useAction(); if (q.data?.features?.adsReportPdf !== true) return null;
  return <><button className="btn" disabled={a.busy} onClick={() => a.run(() => download(`/business/campaigns/${id}/report.pdf`, `campaign-${id}-report.pdf`))}>Full report PDF</button><FormError err={a.err} /></>;
}

type ListApp = { app: string; owner: boolean; on: boolean; hasKey: boolean; hint: string | null; sent: number; log: { at: number; say: string }[]; state: string; waits: string[]; note: string };
/** New leads into the business's own customer list (features.leadListLink, OFF; server lead_list.py). Only the owner changes it; the key is never shown again. */
export function CustomerListApp() {
  const q = useLoad(() => quiet(api<ListApp>('/business/list-app')), []); const a = useAction(); const [key, setKey] = useState(''), [yes, setYes] = useState(false), [note, setNote] = useState(''); const c = q.data; if (!c) return null;
  const save = (on: boolean) => a.run(async () => { setNote(''); await api('/business/list-app', { method: 'PUT', body: { on, agree: yes, ...(key.trim() ? { key: key.trim() } : {}) } }); setKey(''); setNote(on ? 'On. The next new lead goes there.' : 'Saved. It is off.'); q.reload(); });
  const drop = () => a.run(async () => { setNote(''); if (!await ask('Remove the key? New leads no longer go to your list.', 'Remove it')) return; await api('/business/list-app', { method: 'DELETE' }); setNote('Removed.'); q.reload(); });
  return (
    <section className="card" data-mscreen="CustomerListApp" aria-labelledby="listapp-title">
      <h2 id="listapp-title">New leads into your {c.app} list <span className={`pill pill--${c.state === 'Works' ? 'ok' : 'muted'}`}>{c.state}</span></h2>
      <p className="muted small">{c.note}</p>{c.waits.map(w => <p key={w} className="small">Needed: {w}</p>)}
      {c.owner ? <form onSubmit={e => { e.preventDefault(); save(c.on); }}>
        <Field label={c.hasKey ? `New key (the one in use ends in ${c.hint ?? '…'})` : 'Key of your own account there'}><input type="password" value={key} onChange={e => setKey(e.target.value)} maxLength={300} autoComplete="off" /></Field>
        {!c.on && <label className="small"><input type="checkbox" checked={yes} onChange={e => setYes(e.target.checked)} /> I answer for these details in our own list, and delete them when a person asks</label>}
        <FormError err={a.err} />{note && !a.err && <p className="small" role="status">{note}</p>}
        <div className="row"><button className="btn" disabled={a.busy || key.trim().length < 8}>Save the key</button><button type="button" className={c.on ? 'btn' : 'btn btn--primary'} disabled={a.busy || (!c.on && (!yes || (!c.hasKey && key.trim().length < 8)))} onClick={() => save(!c.on)}>{c.on ? 'Turn off' : 'Turn on'}</button>
          {c.hasKey && <button type="button" className="btn" disabled={a.busy} onClick={drop}>Remove the key</button>}</div>
      </form> : <p className="small">Only the owner of the business can change this.</p>}
      {c.log.length > 0 && <details><summary>Last leads ({c.sent} sent in all)</summary><ul>{c.log.map((x, i) => <li key={i} className="small">{when(x.at * 1000)}: {x.say}</li>)}</ul><button type="button" className="btn btn--link" onClick={q.reload}>Refresh</button></details>}
    </section>
  );
}

export function PublicPage() {
  const q = useLoad(() => quiet(api<Page>('/org/public-page')), []); const web = useLoad(() => quiet(api<Web>('/org/web-page')), []);
  const a = useAction(); const [about, setAbout] = useState<string | null>(null); const [note, setNote] = useState('');
  const c = q.data; if (!c || (!c.open && !c.on) || web.loading) return null;
  if (web.data) return <WebsitePage key={`${web.data.state}:${web.data.live?.at}`} w={web.data} on={c.on} done={() => { q.reload(); web.reload(); }} />;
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

/** The same public page with its own address, words, picture and parts (bizWebPage, OFF; backend/app/biz_webpage.py). LoopVib's team checks every version before people see it. */
/** RAJI's first draft for one box, from a few words of the owner (rajiSiteWords). It fills the box; saving and the check stay as they are. */
function RajiWords({ what, put }: { what: 'desc' | 'about' | 'part'; put: (t: string) => void }) {
  const [open, setOpen] = useState(false); const [points, setPoints] = useState(''); const [note, setNote] = useState(''); const a = useAction();
  const go = () => a.run(async () => { const r = await api<{ text: string; note: string }>('/org/web-page/words', { method: 'POST', body: { what, points: points.trim() } }); put(r.text); setNote(r.note); setOpen(false); });
  return <div style={{ marginBottom: 16 }}>{open ? <><Field label="What should it say?" hint="A few words, for example: filter coffee since 1980, open from 7"><input value={points} onChange={e => setPoints(e.target.value)} maxLength={600} /></Field>
    <div className="row"><button type="button" className="btn" disabled={a.busy || points.trim().length < 8} onClick={go}>{a.busy ? 'Writing…' : 'Write it'}</button><button type="button" className="btn btn--link" onClick={() => setOpen(false)}>Cancel</button></div></>
    : <button type="button" className="btn btn--link" onClick={() => { setNote(''); setOpen(true); }}>Let RAJI write this</button>}<FormError err={a.err} />{note && <p className="muted small" role="status">{note}</p>}</div>;
}

function WebsitePage({ w, on, done }: { w: Web; on: boolean; done: () => void }) {
  const [p, setP] = useState<WebPage>({ ...w.draft, parts: w.draft.parts ?? [] }); const [at, setAt] = useState(''); const a = useAction(), up = useAction();
  const set = (x: Partial<WebPage>) => setP(o => ({ ...o, ...x })); const wait = w.state === 'waiting'; const s = webState(w); const link = pageLink(API_URL, w.path); const total = w.visits.reduce((n, d) => n + d.n, 0), most = Math.max(1, ...w.visits.map(d => d.n));
  const put = () => api('/org/web-page', { method: 'PUT', body: p }); const changed = JSON.stringify(p) !== JSON.stringify({ ...w.draft, parts: w.draft.parts ?? [] });
  const save = () => a.run(async () => { const no = webProblem(p); if (no) throw new Error(no); await put(); done(); });
  const send = () => a.run(async () => { const no = webProblem(p); if (no) throw new Error(no); const when = at ? fromIstInput(at) : undefined;
    if (!await ask('Send this page to be checked? After a yes, everybody can open it without signing in' + (p.contact ? ', and sees your contact line' : '') + '.', 'Send')) return;
    await put(); await api('/org/web-page/send', { method: 'POST', body: { publishAt: when } }); done(); });
  const show = () => a.run(async () => { if (!on && !await ask('Show this page to everybody? People can open it without signing in' + (w.live?.search ? ', and search engines can list it.' : '.'), 'Show it')) return;
    const old = await api<Page>('/org/public-page'); await api('/org/public-page', { method: 'PUT', body: { on: !on, about: old.about } }); done(); });
  const pick = (f?: File) => { if (f) void up.run(async () => { const u = await uploadMedia(f); if (u.kind !== 'image') throw new Error('Choose a photo'); set({ image: u.url.split('?')[0] }); }); };
  return (
    <section className="card" data-mscreen="WebsitePage" aria-labelledby="site-title">
      <h2 id="site-title">Your website page <span className={`pill pill--${on && w.live ? 'ok' : 'muted'}`}>{on && w.live ? 'Shown' : 'Hidden'}</span> <span className={`pill pill--${s.tone}`}>{s.word}</span></h2>
      <p className="muted small">A page that anyone can open without an account. Our team checks each version first. Until then, people see the version before. It never shows a person, and shows a phone number or e-mail only if you add one here.</p>
      {w.reason && w.state === 'refused' && <p className="state" role="status"><b>Please change:</b> {w.reason}</p>}
      {w.next && <p className="state" role="status">Checked. It becomes public on {when(w.next.at)}.</p>}
      <fieldset disabled={wait || a.busy} style={{ border: 0, padding: 0, margin: 0 }}>
        <div className="grid2">
          <Field label="Title" hint={`${p.title.length} of 70 · empty: your business name`}><input value={p.title} onChange={e => set({ title: e.target.value })} maxLength={70} placeholder={w.name} /></Field>
          <Field label="Own address word" hint={`The address ends in /b/${p.word || 'your-word'}`}><input value={p.word} onChange={e => set({ word: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '-') })} maxLength={40} autoCapitalize="none" /></Field>
        </div>
        <Field label="About your business" hint={`${p.about.length} of 600`}><textarea value={p.about} onChange={e => set({ about: e.target.value })} maxLength={600} rows={4} /></Field>
        {w.raji && <RajiWords what="about" put={t => set({ about: t })} />}
        {p.parts.map((x, i) => <div key={i} className="card"><Field label={`Part ${i + 1}: title`}><input value={x.title} onChange={e => set({ parts: p.parts.map((y, j) => j === i ? { ...y, title: e.target.value } : y) })} maxLength={70} placeholder="Products, services, offers, opening hours …" /></Field>
          <Field label="Words" hint={`${x.text.length} of 600`}><textarea value={x.text} onChange={e => set({ parts: p.parts.map((y, j) => j === i ? { ...y, text: e.target.value } : y) })} maxLength={600} rows={3} /></Field>
          {w.raji && <RajiWords what="part" put={t => setP(o => ({ ...o, parts: o.parts.map((y, j) => j === i ? { ...y, text: t } : y) }))} />}
          <button type="button" className="btn btn--link" onClick={() => set({ parts: p.parts.filter((_, j) => j !== i) })}>Remove this part</button></div>)}
        {p.parts.length < 8 && <div className="row" style={{ marginBottom: 16 }}><button type="button" className="btn" onClick={() => set({ parts: [...p.parts, { title: '', text: '' }] })}>Add a part</button></div>}
        <Field label="Words under the title in search results (optional)" hint={`${p.desc.length} of 160`}><input value={p.desc} onChange={e => set({ desc: e.target.value })} maxLength={160} /></Field>
        {w.raji && <RajiWords what="desc" put={t => set({ desc: t })} />}
        <Field label="Contact line (optional)" hint="One phone number or one e-mail address. Everybody can see it."><input value={p.contact} onChange={e => set({ contact: e.target.value })} maxLength={80} autoComplete="off" /></Field>
        <div className="row" style={{ marginBottom: 16 }}><label className="btn">{up.busy ? 'Uploading…' : p.image ? 'Change the picture' : 'Add a picture'}<input type="file" accept="image/*" className="sr" disabled={up.busy} onChange={e => { pick(e.target.files?.[0]); e.target.value = ''; }} /></label>
          {p.image && <><span className="small">A picture is added.</span><button type="button" className="btn btn--link" onClick={() => set({ image: null, imageText: '' })}>Remove it</button></>}</div><FormError err={up.err} />
        {p.image && <Field label="What the picture shows" hint="Read out to people who can't see it"><input value={p.imageText} onChange={e => set({ imageText: e.target.value })} maxLength={120} /></Field>}
        <label className="check"><input type="checkbox" checked={p.search} onChange={e => set({ search: e.target.checked })} /> Search engines may list this page</label>
        {!wait && <Field label="Public from (India time, optional)" hint="Empty: as soon as it is checked"><input type="datetime-local" value={at} min={toIstInput(Date.now())} onChange={e => setAt(e.target.value)} /></Field>}
      </fieldset>
      <FormError err={a.err} />
      <div className="row">{wait ? <button className="btn" disabled={a.busy} onClick={() => a.run(async () => { await api('/org/web-page/send', { method: 'DELETE' }); done(); })}>Take it back to change it</button>
        : <><button type="button" className="btn" disabled={a.busy || !changed} onClick={save}>Save the draft</button><button type="button" className="btn btn--primary" disabled={a.busy} onClick={send}>Send to be checked</button>
          {w.next && <button type="button" className="btn" disabled={a.busy} onClick={() => a.run(async () => { await api('/org/web-page/send', { method: 'DELETE' }); done(); })}>Don’t publish it</button>}</>}
        {(on || w.live) && <button type="button" className="btn" disabled={a.busy} onClick={show}>{on ? 'Hide the page' : 'Show the page'}</button>}
        {on && w.live && <><a className="btn" href={link} target="_blank" rel="noopener noreferrer">Open the page</a><CopyButton text={link} label="Copy link" /></>}</div>
      {on && !!w.ads?.length && <details><summary>Pages of your running ads: {w.ads.length}</summary><p className="muted small">Marked as an ad. Each page goes away when the campaign stops.</p>
        {w.ads.map(x => <div className="row" key={x.path}><a href={pageLink(API_URL, x.path)} target="_blank" rel="noopener noreferrer">{x.name}</a><CopyButton text={pageLink(API_URL, x.path)} label="Copy link" /></div>)}</details>}
      {w.live && <details><summary>Visits: {total} in 28 days</summary><p className="muted small">A number for each day. We don’t know who came.</p>
        <div className="table-wrap"><table><thead><tr><th scope="col">Day</th><th scope="col">Visits</th></tr></thead><tbody>{w.visits.filter(d => d.n).reverse().map(d => <tr key={d.day}><td className="nowrap">{d.day}</td><td><span style={{ display: 'inline-block', height: 8, width: `${Math.round(d.n / most * 120)}px`, background: 'var(--brand)', borderRadius: 4, marginRight: 8 }} />{d.n}</td></tr>)}
          {!total && <tr><td colSpan={2}>No visits yet.</td></tr>}</tbody></table></div></details>}
      {w.old.length > 0 && !wait && <details><summary>Older versions</summary>{w.old.map(o => <div key={o.n} className="row"><span>{o.title} <span className="muted small">until {when(o.until)}</span></span>
        <button type="button" className="btn btn--link" disabled={a.busy} onClick={() => a.run(async () => { if (changed && !await ask('Put this version in place of the words you have not saved?', 'Use it')) return; await api(`/org/web-page/again/${o.n}`, { method: 'POST' }); done(); })}>Use again</button></div>)}</details>}
    </section>
  );
}
