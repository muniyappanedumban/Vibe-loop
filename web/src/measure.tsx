/* Website tracking setup (GET /business/measure, POST /business/measure/keys) and the Ad Library (GET /ads/library). Off by default: measureModel. */
import { useState } from 'react';
import { api, API_URL, day, mediaSrc } from './api';
import { CopyButton, Empty, Field, FormError, Gate, useAction, useLoad } from './ui';
import { shownTo, siteCode, type LibraryAd, type Setup } from './measureModel';

export function Measure() {
  const q = useLoad(() => api<Setup>('/business/measure'), []);
  const [key, setKey] = useState<string | null>(null); const [sure, setSure] = useState(false); const { busy, err, run } = useAction();
  const make = () => run(async () => { const r = await api<{ apiKey: string }>('/business/measure/keys', { method: 'POST' }); setKey(r.apiKey); setSure(false); q.reload(); });
  return <section className="page narrow"><h1>Website tracking</h1>
    <p className="muted">See which sales and sign-ups on your own website came from your ads.</p>
    {key ? <div className="card"><h2>Your secret key</h2><p>Copy it now. It isn’t shown again.</p><p><code className="mono">{key}</code> <CopyButton text={key} label="Copy key" /></p></div> : null}
    <Gate q={q}>{s => <>
      {s.pixelId ? <div className="card"><h2>Code for your website</h2>
        <p>Put this on every page, then call <code>vibeloopEvent('purchase', 'your order number', 49900)</code> when someone buys. The amount is in paise. Ask your visitors for consent first where the law needs it.</p>
        <pre className="small" style={{ overflowX: 'auto' }}><code>{siteCode(API_URL, s.pixelId)}</code></pre><CopyButton text={siteCode(API_URL, s.pixelId)} label="Copy code" />
        <p className="muted small">Events you can send: {s.events.join(', ')}. A sale counts for an ad clicked in the last {s.attribution.clickDays} days, or seen in the last {s.attribution.viewDays === 1 ? 'day' : `${s.attribution.viewDays} days`}.</p></div> : null}
      <div className="card"><h2>Secret key for your server</h2>
        <p className="muted">{s.hasKey ? 'You have a key. A new key stops the old one at once.' : 'Create a key to get your tracking code and to send events from your own server.'}</p>
        {sure ? <p><button className="btn btn--danger" disabled={busy} onClick={make}>Yes, replace the key</button> <button className="btn" onClick={() => setSure(false)}>Keep the old key</button></p>
          : <button className="btn btn--primary" disabled={busy} onClick={() => s.hasKey ? setSure(true) : make()}>{s.hasKey ? 'Replace the key' : 'Create a key'}</button>}
        <FormError err={err} /></div></>}</Gate>
  </section>;
}

export function AdLibrary() {
  const [text, setText] = useState(''); const [find, setFind] = useState('');
  const q = useLoad(() => api<{ ads: LibraryAd[]; note: string }>(`/ads/library?q=${encodeURIComponent(find)}`), [find]);
  return <section className="page"><h1>Ad Library</h1>
    <p className="muted">Ads shown on VibeLoop in the last 90 days, and who paid for them.</p>
    <form className="row" onSubmit={e => { e.preventDefault(); setFind(text.trim()); }}><Field label="Business or campaign"><input value={text} maxLength={80} onChange={e => setText(e.target.value)} /></Field><button className="btn btn--primary">Search</button></form>
    <Gate q={q}>{d => d.ads.length ? <><div className="stack">{d.ads.map(a => <article key={a.campaignId} className="card">
      <h2>{a.sponsor}{a.verified ? <span className="pill pill--ok">Verified</span> : null}</h2>
      {a.creatives.map(c => <div key={c.id}>{c.media?.[0]?.url && c.media[0].kind !== 'video' ? <img src={mediaSrc(c.media[0].url)} alt="" loading="lazy" style={{ maxWidth: 240 }} /> : null}<p><b>{c.title}</b> {c.body}</p></div>)}
      <p className="small">{a.running ? 'Running now' : 'Not running'}{a.startAt ? `, from ${day(a.startAt)}` : ''}{a.endAt ? ` to ${day(a.endAt)}` : ''}. Spent {a.spendRange}, shown {a.impressionsRange} times. Shown to: {shownTo(a.targeting)}.</p></article>)}</div>
      <p className="muted small">{d.note}</p></> : <Empty title="No ads found">{find ? 'Try another name.' : 'No ads ran in the last 90 days.'}</Empty>}</Gate>
  </section>;
}
