/* How this ad is doing (the same parts as in the app, ads/nextPhase.tsx): score, steps, times seen, places, cost for each result, visits to the shop, tracked link.
   Each part has its own switch in the admin, all OFF; a part that is off, or not for this business, isn't there. */
import { useState } from 'react';
import { api, PLACE_LABEL, placeNames, rupees } from './api';
import { CopyButton, FormError, Stat, notThere, useAction, useLoad } from './ui';
import { ask } from './ask';
import { dropped, paiseOf, partsOn, people, placeLine, scoreWord, wentOn, type Funnel, type Health, type PartKey, type Places, type Seen, type Target, type Visits } from './adDoingModel';

type All = Partial<{ health: Health; funnel: Funnel; seen: Seen; places: Places; target: Target; visits: Visits; link: unknown }>;

export function AdDoing({ id, open }: { id: string; open: boolean }) {
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []); const on = partsOn(cfg.data?.features);
  return on.length ? <Parts id={id} open={open} on={on} /> : null;
}

function Parts({ id, open, on }: { id: string; open: boolean; on: ReturnType<typeof partsOn> }) {
  const p = `/business/campaigns/${encodeURIComponent(id)}`, a = useAction(); const [rupee, setRupee] = useState(''), [url, setUrl] = useState(''), [link, setLink] = useState(''), [said, setSaid] = useState('');
  const q = useLoad(async () => Object.fromEntries(await Promise.all(on.map(async ([k, , path]): Promise<[PartKey, unknown]> => [k, await api(`${p}/${path}`).catch(notThere)]))) as All, [id]);
  const d = q.data; if (q.error) return <FormError err={q.error.message} />;
  if (!d || !Object.values(d).some(Boolean)) return null;
  const drop = d.places ? dropped(d.places) : [];
  return <section className="card" data-mscreen="AdDoing" aria-labelledby="doing-h"><h2 id="doing-h">How this ad is doing</h2>
    {d.health ? <><div className="stats"><Stat label="Score" value={`${d.health.score} of 100`} note={scoreWord(d.health.score)} /></div>{d.health.fixes.length ? <ul className="small">{d.health.fixes.map(f => <li key={f.key}>{f.text}</li>)}</ul> : null}</> : null}
    {d.funnel ? <><h3>From seeing to buying</h3><div className="stats">{d.funnel.steps.map((s, i, l) => <Stat key={s.step} label={s.step} value={people(s.people)} note={wentOn(l, i)} />)}</div><p className="muted small">{d.funnel.note}</p></> : null}
    {d.seen ? <><h3>How often people saw it</h3>{d.seen.byTimesSeen.some(r => r.tapRate != null) ? <ul className="small">{d.seen.byTimesSeen.filter(r => r.tapRate != null).map(r => <li key={r.seen}>{r.seen === '1' ? 'Once' : `${r.seen} times`}: {r.tapRate}% tapped</li>)}</ul> : <p className="muted small">Not enough people yet.</p>}{d.seen.advice ? <p className="small">{d.seen.advice}</p> : null}</> : null}
    {d.places ? <><h3>Where it works</h3><ul className="small">{d.places.places.map(x => <li key={x.placement}>{PLACE_LABEL[x.placement] ?? placeNames([x.placement])}: {placeLine(x)}</li>)}</ul>
      {drop.length && open ? <button type="button" className="btn" disabled={a.busy} onClick={async () => { if (await ask(`Stop showing this ad in: ${placeNames(drop)}? It stays in: ${placeNames(d.places!.keep)}.`, 'Stop there')) a.run(async () => { await api(`${p}/auto-places/apply`, { method: 'POST' }); setSaid('Saved. It shows only where it works.'); q.reload(); }); }}>Keep only the places that work</button> : <p className="muted small">{d.places.note}</p>}</> : null}
    {d.target ? <><h3>Cost for each result</h3><p className="small">{d.target.costPerResult == null ? 'Not enough results yet to say' : `${rupees(d.target.costPerResult)} for each ${d.target.resultIs === 'clicks' ? 'tap' : 'result'}`}{d.target.target ? ` · your target is ${rupees(d.target.target)}` : ''}</p>
      {open ? <form className="row" onSubmit={e => { e.preventDefault(); const n = paiseOf(rupee); if (n) a.run(async () => { await api(`${p}/optimise/set`, { method: 'POST', body: { targetPaise: n, apply: true } }); setRupee(''); setSaid('Target saved.'); q.reload(); }); }}>
        <input aria-label="Target cost for each result, in rupees" placeholder="Target in rupees" inputMode="decimal" value={rupee} onChange={e => setRupee(e.target.value)} /><button className="btn" disabled={a.busy || !paiseOf(rupee)}>Save target</button></form> : null}<p className="muted small">With a target, the ad is shown a little more or a little less often to get there. Your price and your budget stay as they are.</p></> : null}
    {d.visits ? <><h3>Orders in your shop</h3><p className="small">{d.visits.stores ? <>People who tapped: {people(d.visits.clicked)}. Ordered from you within {d.visits.days} days: {people(d.visits.ordered)}.</> : 'You have no shop on LoopVib yet.'}</p></> : null}
    {d.link ? <><h3>A link you can follow</h3><form className="row" onSubmit={e => { e.preventDefault(); a.run(async () => setLink((await api<{ url: string }>(`${p}/utm?url=${encodeURIComponent(url.trim())}`)).url)); }}>
      <input type="url" aria-label="Your website address" placeholder="https://your-website.in" maxLength={500} value={url} onChange={e => { setUrl(e.target.value); setLink(''); }} /><button className="btn" disabled={a.busy || url.trim().length < 8}>Make link</button></form>
      {link ? <p className="small" style={{ overflowWrap: 'anywhere' }}>{link} <CopyButton text={link} label="Copy link" /></p> : <p className="muted small">Use it in this ad: your own website then knows who came from here.</p>}</> : null}
    <FormError err={a.err} />{said ? <p className="small" role="status">{said}</p> : null}
  </section>;
}
