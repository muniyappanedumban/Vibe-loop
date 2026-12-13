/* Website tracking setup (GET /business/measure, POST /business/measure/keys) and the Ad Library (GET /ads/library). Off by default: measureModel. */
import { useState } from 'react';
import { api, API_URL, day, mediaSrc, when } from './api';
import { CopyButton, Empty, Field, FormError, Gate, useAction, useLoad } from './ui';
import { goalLabel } from './goals';
import { shownTo, siteCode, testResult, type LibraryAd, type Setup } from './measureModel';

export function Measure() {
  const q = useLoad(() => api<Setup>('/business/measure'), []);
  const [key, setKey] = useState<string | null>(null); const [sure, setSure] = useState(false); const { busy, err, run } = useAction();
  const make = () => run(async () => { const r = await api<{ apiKey: string }>('/business/measure/keys', { method: 'POST' }); setKey(r.apiKey); setSure(false); q.reload(); });
  return <section className="page narrow"><h1>Website tracking</h1>
    <p className="muted">See about how many people bought or signed up on your own website after one of your ads. Each campaign’s report gives a number per month, in tens, from 50 people up. It never says who.</p>
    {key ? <div className="card"><h2>Your secret key</h2><p>Copy it now. It isn’t shown again.</p><p><code className="mono">{key}</code> <CopyButton text={key} label="Copy key" /></p></div> : null}
    <Gate q={q}>{s => <>
      {s.pixelId ? <div className="card"><h2>Code for your website</h2>
        <p>Add this to your pages only after the visitor has agreed to tracking: it remembers the ad they came from. Then call <code>vibeloopEvent('purchase', 'your order number', 49900)</code> when someone buys. The amount is in paise. Never put a name, email or phone number in the order number.</p>
        <pre className="small" style={{ overflowX: 'auto' }}><code>{siteCode(API_URL, s.pixelId)}</code></pre><CopyButton text={siteCode(API_URL, s.pixelId)} label="Copy code" />
        <p className="muted small">Events you can send: {s.events.join(', ')}. An event counts for an ad clicked in the last {s.attribution.clickDays} days, or seen in the last {s.attribution.viewDays === 1 ? 'day' : `${s.attribution.viewDays} days`}.{Object.entries(s.attribution.goals ?? {}).map(([g, w]) => ` ${goalLabel(g)}: ${w.clickDays} ${w.clickDays === 1 ? 'day' : 'days'} after a click${w.viewDays ? ', 1 day after seeing it' : ' only'}.`)}</p></div> : null}
      {s.tests && s.pixelId ? <div className="card"><h2>Test your events</h2>
        <p>Send an event with an ID that starts with <code>vltest_</code>, for example <code>vibeloopEvent('purchase', 'vltest_1', 100)</code>. Test events are never counted or charged.</p>
        {s.tests.length ? <div className="table-wrap"><table><thead><tr><th scope="col">When</th><th scope="col">Event</th><th scope="col">ID</th><th scope="col">Result</th></tr></thead>
          <tbody>{s.tests.map((t, i) => <tr key={i}><td>{when(t.at)}</td><td>{t.event}</td><td className="mono">{t.eventId}</td><td>{testResult(t)}</td></tr>)}</tbody></table></div> : <p className="muted">No test events yet.</p>}
        <button className="btn" onClick={q.reload}>Check again</button></div> : null}
      <div className="card"><h2>Secret key for your server</h2>
        <p className="muted">{s.hasKey ? 'You have a key. A new key stops the old one at once.' : 'Create a key to get your tracking code and to send events from your own server.'}</p>
        {sure ? <p><button className="btn btn--danger" disabled={busy} onClick={make}>Yes, replace the key</button> <button className="btn" onClick={() => setSure(false)}>Keep the old key</button></p>
          : <button className="btn btn--primary" disabled={busy} onClick={() => s.hasKey ? setSure(true) : make()}>{s.hasKey ? 'Replace the key' : 'Create a key'}</button>}
        <FormError err={err} /></div></>}</Gate>
  </section>;
}

type Page = { ads: LibraryAd[]; next?: string | null; note: string };
/** One page of ads; "Show more" puts the next one under it. A page can be empty while more follow (the server leaves out ads this person may not see). */
function LibraryPage({ find, before = '' }: { find: string; before?: string }) {
  const q = useLoad(() => api<Page>(`/ads/library?q=${encodeURIComponent(find)}${before ? `&before=${encodeURIComponent(before)}` : ''}`), [find, before]); const [more, setMore] = useState(false);
  return <Gate q={q}>{d => <>{d.ads.length ? <div className="stack">{d.ads.map(a => <article key={a.campaignId} className="card">
      <h2>{a.sponsor}{a.verified ? ' ' : null}{a.verified ? <span className="pill pill--ok">Verified</span> : null}</h2>
      {a.creatives.map(c => <div key={c.id}>{c.media?.[0]?.url && c.media[0].kind !== 'video' ? <img src={mediaSrc(c.media[0].url)} alt="" loading="lazy" style={{ maxWidth: 240 }} /> : null}<p><b>{c.title}</b> {c.body}</p></div>)}
      <p className="small">{a.running ? 'Running now' : 'Not running'}{a.startAt ? `, from ${day(a.startAt)}` : ''}{a.endAt ? ` to ${day(a.endAt)}` : ''}. Spent {a.spendRange}, shown {a.impressionsRange} times. Shown to: {shownTo(a.targeting)}.</p></article>)}</div>
      : !before && !d.next ? <Empty title="No ads found">{find ? 'Try another name.' : 'No ads ran in the last 90 days.'}</Empty> : null}
    {d.next ? more ? <LibraryPage find={find} before={d.next} /> : <p><button className="btn" onClick={() => setMore(true)}>Show more</button></p> : d.ads.length || before ? <p className="muted small">{d.note}</p> : null}</>}</Gate>;
}

export function AdLibrary() {
  const [text, setText] = useState(''); const [find, setFind] = useState('');
  return <section className="page"><h1>Ad Library</h1>
    <p className="muted">Ads shown on LoopVib in the last 90 days, and who paid for them.</p>
    <form className="row" onSubmit={e => { e.preventDefault(); setFind(text.trim()); }}><Field label="Business name"><input value={text} maxLength={80} onChange={e => setText(e.target.value)} /></Field><button className="btn btn--primary">Search</button></form>
    <LibraryPage key={find} find={find} />
  </section>;
}
