// Free ads, gifts, the extra words of an ad, its link and a question about it (owner 26 Dec). The rules are the server's (ads_free.py and its neighbours); logic: freeAdsModel.ts.
import { useState } from 'react';
import { api, fromIstInput, rupees, toIstInput, when, type Campaign, type Creative, type Report } from './api';
import { datesLine, datesProblem } from './creativeModel';
import { ASK, LANGUAGES, SAY_TONE, chooseWay, mayRenew, views, wayOf, ways, type Allowed, type Words, type WordsForm } from './freeAdsModel';
import { RajiLines } from './rajiLines';
import { Field, FormError, Status, statusOf, useAction, useLoad } from './ui';

/** null: an older server, or it could not be asked. Then every form is as it was. */
export const useAllowed = () => useLoad(() => api<Allowed>('/ads/allowed').catch(() => null), []);

/** The state in one plain word with its reason; the older words while a server doesn't send them. */
export function SayStatus({ c, why = false }: { c: Pick<Campaign, 'status' | 'startAt' | 'say'>; why?: boolean }) {
  if (!c.say) return <Status s={statusOf(c)} />;
  return <><span className={`pill pill--${SAY_TONE[c.say.key] ?? 'muted'}`}>{c.say.label}</span>{why && c.say.reason ? <div className="muted small">{c.say.reason}</div> : null}</>;
}

/** Paid, free or a gift, as big buttons. Nothing when only paid ads are open: then there is nothing to ask. */
export function WayPick({ a, now, pick }: { a: Allowed | null | undefined; now: string; pick: (id: string) => void }) {
  const list = ways(a); if (!list.length) return null;
  return <fieldset className="field" data-pay-pick><legend className="field__label">How do you want to run it?</legend>
    <div className="ways">{list.map(w => <label key={w.id} className={`way${now === w.id ? ' on' : ''}${w.ok ? '' : ' off'}`}><input type="radio" name="way" checked={now === w.id} disabled={!w.ok} onChange={() => pick(w.id)} />
      <span><b>{w.name}</b><span className="small">{w.line}</span>{w.why ? <span className="muted small">{w.why}</span> : null}</span></label>)}
      {!list.some(w => w.id === now) ? <p className="muted small">{now.startsWith('gift:') ? 'This ad uses a gift from LoopVib.' : 'This ad keeps the way it was made.'}</p> : null}</div></fieldset>;
}
export function PayPick<D extends { pricing: string; giftId: string; budget: string; dailyCap: string; placements: string[] }>({ a, d, start, end, set }: { a: Allowed | null | undefined; d: D; start: number; end: number; set: (d: D, end: number) => void }) {
  return a ? <WayPick a={a} now={wayOf(d)} pick={id => { const r = chooseWay(d, id, a, start, end); set(r.d, r.end); }} /> : null;
}

export function FreeFacts({ r }: { r: { days: number; viewsADay: number | null; review: boolean } | null }) {
  return <p className="notice" role="status">This ad costs nothing and has no budget.{r ? ` It runs at most ${r.days} day${r.days === 1 ? '' : 's'}, ${views(r.viewsADay)}.` : ''}{!r || r.review ? ' We look at it before it is shown.' : ''}</p>;
}

type Groups = { groups: { id: string; name: string; lines: string[] }[] };
function ReadyLines({ pick }: { pick: (line: string) => void }) {
  const q = useLoad(() => api<Groups>('/ads/taglines').catch(() => null), []); if (!q.data?.groups.length) return null;
  return <Field label="Ready lines" hint="Pick one and change it as you like."><select value="" onChange={e => { if (e.target.value) pick(e.target.value); }}><option value="">Choose a line…</option>
    {q.data.groups.map(g => <optgroup key={g.id} label={g.name}>{g.lines.map(l => <option key={l} value={l}>{l}</option>)}</optgroup>)}</select></Field>;
}

/** Tagline, offer, brand and hashtags; what the picture shows, lines under a video, and the same words in more languages. All optional. */
export function AdWords({ a, w, set, video, picture = true, about = '' }: { a: Allowed | null | undefined; w: WordsForm; set: (w: WordsForm) => void; video: boolean; picture?: boolean; about?: string }) {      // about: what the ad already says, for RAJI's ideas
  if (!a || (!a.tagline && !a.access)) return null;
  const put = (v: Partial<WordsForm>) => set({ ...w, ...v }), one = (i: number, v: Partial<WordsForm['langs'][number]>) => put({ langs: w.langs.map((l, k) => k === i ? { ...l, ...v } : l) });
  const free = LANGUAGES.filter(([c]) => !w.langs.some(l => l.code === c));
  return <fieldset className="field" data-ad-words><legend className="field__label">More words (all optional)</legend>
    {a.tagline ? <><div className="grid2">
      <Field label="Tagline" hint={`${w.tagline.length} of 80`}><input value={w.tagline} maxLength={80} onChange={e => put({ tagline: e.target.value })} /></Field>
      {a.taglines ? <ReadyLines pick={tagline => put({ tagline })} /> : null}
      <Field label="Offer" hint="Like: 20% off until Sunday"><input value={w.offer} maxLength={60} onChange={e => put({ offer: e.target.value })} /></Field>
      <Field label="Brand name on the ad" hint="Empty: the name of your business"><input value={w.brand} maxLength={60} onChange={e => put({ brand: e.target.value })} /></Field>
      <Field label="Hashtags" hint="At most 5, one word each"><input value={w.hashtags} maxLength={170} onChange={e => put({ hashtags: e.target.value })} /></Field></div>
      <RajiLines about={w.tagline || about} kind="tagline" pick={tagline => put({ tagline })} />
      <Field label="Terms of the offer" hint="Like: only in our shop, one for each person. People read it under “Why this ad”"><textarea rows={2} value={w.terms} maxLength={300} onChange={e => put({ terms: e.target.value })} /></Field></> : null}
    {a.access ? <>
      {picture ? <Field label="What the picture shows" hint="Read aloud to people who can’t see it"><input value={w.alt} maxLength={200} onChange={e => put({ alt: e.target.value })} /></Field> : null}
      {video ? <Field label="Words under the video" hint="One line for each part: the time, then the words. Like 0:00-0:03 Fresh tea all day"><textarea rows={3} value={w.captions} maxLength={8000} onChange={e => put({ captions: e.target.value })} /></Field> : null}
      {w.langs.map((l, i) => { const name = LANGUAGES.find(([c]) => c === l.code)?.[1] ?? l.code; return <div key={l.code} className="card wordlang"><div className="row"><b>In {name}</b><span className="grow" /><button type="button" className="btn btn--link" onClick={() => put({ langs: w.langs.filter((_, k) => k !== i) })}>Remove<span className="sr"> {name}</span></button></div>
        <div className="grid2"><Field label={`Headline in ${name}`}><input value={l.title} maxLength={80} onChange={e => one(i, { title: e.target.value })} /></Field>{a.tagline ? <><Field label={`Tagline in ${name}`}><input value={l.tagline} maxLength={80} onChange={e => one(i, { tagline: e.target.value })} /></Field>
          <Field label={`Offer in ${name}`}><input value={l.offer} maxLength={60} onChange={e => one(i, { offer: e.target.value })} /></Field></> : null}</div>
        <Field label={`Text in ${name}`}><textarea rows={2} value={l.body} maxLength={500} onChange={e => one(i, { body: e.target.value })} /></Field></div>; })}
      {free.length ? <Field label="Add another language" hint="People who use the app in it read these words"><select value="" onChange={e => { const code = e.target.value; if (code) put({ langs: [...w.langs, { code, title: '', body: '', tagline: '', offer: '' }] }); }}><option value="">Choose…</option>{free.map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></Field> : null}
    </> : null}</fieldset>;
}

/** The extra words as people see them on the ad. */
export function WordsOn({ w }: { w: Words | null | undefined }) {
  if (!w || (!w.tagline && !w.offer && !w.hashtags?.length && !w.terms)) return null;
  return <>{w.tagline ? <p className="ad-tagline">{w.tagline}</p> : null}{w.offer ? <span className="ad-offer">{w.offer}</span> : null}{w.hashtags?.length ? <p className="muted small">{w.hashtags.map(t => `#${t}`).join(' ')}</p> : null}{w.terms ? <p className="muted small">Terms: {w.terms}</p> : null}</>;
}

type Seen = { ok: boolean; why: string; kind?: string; name?: string; host?: string; title?: string | null; description?: string | null; read: boolean };
/** The link of an ad: choose one of your own pages, or look at where a link goes before the ad is sent. */
export function LinkHelp({ a, url, pick }: { a: Allowed | null | undefined; url: string; pick: (url: string) => void }) {
  const on = a?.linkCheck === true, act = useAction(); const [seen, setSeen] = useState<{ url: string; r: Seen } | null>(null);
  const mine = useLoad(() => on ? api<{ pages: { name: string; url: string }[] }>('/business/ads/my-pages').then(r => r.pages).catch(() => []) : Promise.resolve([]), [on]);
  if (!on) return null; const now = seen?.url === url.trim() ? seen.r : null;
  return <div className="linkhelp" data-link-help>
    <p className="muted small">A link can go to: {(a?.links ?? []).map(k => a?.linkNames?.[k] ?? k).join(', ')}.</p>
    <div className="row">{mine.data?.length ? <select aria-label="Choose one of your pages in LoopVib" value="" onChange={e => { if (e.target.value) pick(e.target.value); }}><option value="">One of my pages in LoopVib…</option>{mine.data.map(p => <option key={p.url} value={p.url}>{p.name}</option>)}</select> : null}
      <button type="button" className="btn" disabled={act.busy || url.trim().length < 9} onClick={() => act.run(async () => { const u = url.trim(); setSeen({ url: u, r: await api<Seen>('/business/ads/link-check', { method: 'POST', body: { url: u } }) }); })}>{act.busy ? 'Looking…' : 'Check this link'}</button></div>
    {now ? <p className={now.ok ? 'notice' : 'form-err'} role="status">{now.ok ? <><b>{now.name ?? 'Link'}</b>{now.host ? ` · ${now.host}` : ''}{now.title ? <><br />{now.title}</> : null}{now.description ? <><br /><span className="small">{now.description}</span></> : null}{!now.read && now.kind !== 'inside' ? <><br /><span className="small">The link is fine, but the page showed us no title.</span></> : null}</> : now.why}</p> : null}
    <FormError err={act.err} /></div>;
}

/** A finished free ad, once more for the same number of days. */
export function RunAgain({ c, done }: { c: Report; done: () => void }) {
  const a = useAction(); if (!mayRenew(c)) return null;
  return <div className="notice"><p>This free ad has ended. You can run it once more{c.free?.days ? ` for ${c.free.days} day${c.free.days === 1 ? '' : 's'}` : ''}.</p><button type="button" className="btn btn--primary" disabled={a.busy} onClick={() => a.run(async () => { await api(`/business/campaigns/${c.id}/renew`, { method: 'POST' }); done(); })}>{a.busy ? 'Starting…' : 'Run it once more'}</button><FormError err={a.err} /></div>;
}

/** A question about this one ad: an ordinary help ticket that already names it. */
export function AskAd({ a, c }: { a: Allowed | null | undefined; c: Report }) {
  const act = useAction(); const [what, setWhat] = useState('numbers'); const [text, setText] = useState(''); const [code, setCode] = useState<string | null>(null);
  if (!a?.help) return null;
  return <details className="card" data-ask-ad><summary>Ask us about this ad</summary>
    {code ? <p className="notice" role="status">We have your question: {code}. The answer comes in <a href="#/support">Help and support</a>.</p> : <form onSubmit={e => { e.preventDefault(); act.run(async () => { const t = await api<{ ticket: string }>(`/business/campaigns/${c.id}/ask`, { method: 'POST', body: { what, text: text.trim() } }); setCode(t.ticket); }); }}>
      <Field label="What is it about?"><select value={what} onChange={e => setWhat(e.target.value)}>{ASK.filter(([, , free]) => free || c.pricing !== 'free').map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></Field>
      <Field label="Tell us what happened" hint={text.trim().length < 10 ? 'At least 10 letters' : undefined}><textarea rows={3} value={text} maxLength={1500} onChange={e => setText(e.target.value)} required minLength={10} /></Field>
      <FormError err={act.err} /><button className="btn btn--primary" disabled={act.busy || text.trim().length < 10}>{act.busy ? 'Sending…' : 'Send'}</button></form>}</details>;
}

/** The price column of a list: a free ad has none. */
export const Cost = ({ c }: { c: Campaign }) => <>{c.pricing === 'free' ? 'Free' : rupees(c.budget)}</>;

/** When one version is shown: the festival picture from Friday to Sunday, the usual one before and after. The ad itself goes on. */
export function VersionDates({ cr, c, open, done }: { cr: Creative; c: Campaign; open: boolean; done: () => void }) {
  const a = useAction(), put = (ms?: number | null) => ms ? toIstInput(ms) : ''; const [d, setD] = useState({ from: put(cr.showFrom), until: put(cr.showUntil) });
  const has = !!(cr.showFrom || cr.showUntil), ms = { from: d.from ? fromIstInput(d.from) : null, until: d.until ? fromIstInput(d.until) : null }, bad = datesProblem(ms, c);
  const line = datesLine(cr.showFrom ? when(cr.showFrom) : null, cr.showUntil ? when(cr.showUntil) : null);
  const save = (b: { from: number | null; until: number | null }) => a.run(async () => { await api(`/business/creatives/${cr.id}/dates`, { method: 'PUT', body: b }); setD({ from: put(b.from), until: put(b.until) }); done(); });
  if (!open) return has ? <p className="muted small">{line}</p> : null;
  return <details className="small" data-version-dates><summary>{line}</summary><form onSubmit={e => { e.preventDefault(); if (!bad) save(ms); }}>
    <Field label="First moment (IST)" hint="Empty: from the start of the ad"><input type="datetime-local" value={d.from} onChange={e => setD({ ...d, from: e.target.value })} /></Field>
    <Field label="Last moment (IST)" hint="Empty: until the end of the ad"><input type="datetime-local" value={d.until} onChange={e => setD({ ...d, until: e.target.value })} /></Field>
    {bad && <p className="muted small" role="status">{bad}</p>}<FormError err={a.err} />
    <div className="row"><button className="btn" disabled={a.busy || !!bad || (!d.from && !d.until)}>{a.busy ? 'Saving…' : 'Save the dates'}</button>{has && <button type="button" className="btn btn--link" disabled={a.busy} onClick={() => save({ from: null, until: null })}>Take the dates away</button>}</div>
  </form></details>;
}
