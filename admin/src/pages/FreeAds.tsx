/* Free ads and the rules around every ad (owner 26 Dec): what a free ad may do, who may make which ad, gifts, where a link may go, ready taglines and which ad comes first.
   Each card saves to its own address (ads_free, ads_who, ads_links, ads_taglines, ads_order; ads_outside only reads). Every save asks for a reason and never overwrites a change made by somebody else meanwhile. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { OutsideDrafts } from './OutsideParts';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';

type Past = { v: number; by: string; at: number; reason: string };
type Page = { version: number; on: boolean; history: Past[] };
const day = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const whole = (s: string) => Number(s.replace(/\D/g, '') || 0);
const PLACE: Record<string, string> = { feed: 'Home feed', explore: 'Explore', search: 'Search results', flicks: 'Between short videos', blinks: 'Between stories', video_pre: 'Before a video', video_post: 'After a video' };
const KIND: Record<string, string> = { flick: 'Short video', blink: 'Story', video: 'Video', click_to_chat: 'Opens a chat', lead_form: 'Form for enquiries', audio: 'Sound', group_invite: 'Invite to a group', banner_ad: 'Banner', job_ad: 'Job', product_ad: 'Product', service_ad: 'Service', collection_ad: 'Several products', carousel: 'Several pictures', image: 'Picture', text: 'Words only', event: 'Event' };
const place = (p: string) => PLACE[p] ?? p; const words = (s: string) => { const t = s.replace(/_/g, ' '); return t.charAt(0).toUpperCase() + t.slice(1); };
const turn = (xs: string[], x: string) => xs.includes(x) ? xs.filter(y => y !== x) : [...xs, x];
const Load = ({ q }: { q: { data: unknown; error: string | null } }) => q.data ? null : <p className="muted" role="status">{q.error ? 'This part could not be loaded.' : 'Loading…'}</p>;
/** Who changed it last, and the reasons before. */
const Past = ({ h }: { h: Past[] }) => h.length ? <details className="mt"><summary>Last changed by {h[0].by}, {day(h[0].at)}</summary><ul className="small">{h.slice(0, 10).map(x => <li key={x.v}>{day(x.at)}, {x.by}: {x.reason}</li>)}</ul></details> : <p className="small muted">Nobody has changed this yet.</p>;
const Num = ({ label, v, set, busy }: { label: string; v: number; set: (n: number) => void; busy: boolean }) => <label>{label}<input inputMode="numeric" value={String(v)} maxLength={8} disabled={busy} onChange={e => set(whole(e.target.value))} /></label>;
const Ticks = ({ title, all, now, set, busy, name }: { title: string; all: string[]; now: string[]; set: (xs: string[]) => void; busy: boolean; name: (x: string) => string }) => <fieldset className="mt" style={{ border: 0, padding: 0, margin: 0 }}><legend><b>{title}</b></legend>
  <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>{all.map(x => <label key={x} className="row" style={{ gap: 6 }}><input type="checkbox" checked={now.includes(x)} disabled={busy} onChange={() => set(turn(now, x))} /> {name(x)}</label>)}</div></fieldset>;

export type AdWordsV = { tagline?: string; offer?: string; brand?: string; hashtags?: string[]; terms?: string; alt?: string; captions?: { at: number; until: number; text: string }[]; langs?: Record<string, Record<string, string>> };
/** Every extra word of an ad, for the person who checks it: an approval covers all of them, in every language. */
export function AdWords({ w }: { w?: AdWordsV | null }) {
  if (!w) return null; const rows = ([['Tagline', w.tagline], ['Offer', w.offer], ['Brand on the ad', w.brand], ['Hashtags', w.hashtags?.map(t => `#${t}`).join(' ')], ['Terms of the offer', w.terms], ['Said about the picture', w.alt], ['Under the video', w.captions?.map(c => c.text).join(' / ')],
    ...Object.entries(w.langs ?? {}).map(([k, v]) => [`In ${new Intl.DisplayNames(['en'], { type: 'language' }).of(k) ?? k}`, Object.values(v).join(' / ')])] as [string, string | undefined][]).filter(([, t]) => t);
  return rows.length ? <ul className="small">{rows.map(([k, t]) => <li key={k}><b>{k}:</b> {t}</li>)}</ul> : null;
}

export function FreeAds() { return <><Rules /><Who /><Gifts /><Links /><Lines /><Order /><Parts /><Outside /><OutsideDrafts /></>; }

type RulesV = { perMonth: number; running: number; days: number; viewsADay: number; renewals: number; formats: string[]; places: string[]; states: string[]; review: boolean; checked: boolean };
type RulesPage = Page & { settings: RulesV; formats: string[]; places: string[]; states: { id: string; name: string }[]; numbers: Record<'running' | 'waiting' | 'ended' | 'drafts' | 'views' | 'taps', number> };
function Rules() {
  const { Card } = KIT; const q = useApi<RulesPage>('/admin/ads/free'); const [f, setF] = useState<RulesV | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); });
  const v = f ?? q.data?.settings, d = q.data, put = (x: Partial<RulesV>) => v && setF({ ...v, ...x }); const none = v ? [v.perMonth === 0 && 'how many a month', v.viewsADay === 0 && 'how often a day'].filter(Boolean) : [];
  return <Card title="Free ads"><p className="muted">Anybody you allow can make an ad without paying. It goes through the same checks as a paid ad. It never touches money: no wallet, no bill, no income.</p><SwitchHere k="adsFree" />{q.error ? <Off r={q} /> : !v || !d ? <Load q={q} /> : <>
    <p className="small">{d.numbers.running} running, {d.numbers.waiting} waiting for a check, {d.numbers.ended} ended. Shown {d.numbers.views} times, tapped {d.numbers.taps} times.</p>
    <div className="grid" style={{ gap: 8 }}><Num label="Free ads a month for each account (0 = no limit)" v={v.perMonth} set={n => put({ perMonth: n })} busy={busy} /><Num label="Running at the same time" v={v.running} set={n => put({ running: n })} busy={busy} /><Num label="Days it runs" v={v.days} set={n => put({ days: n })} busy={busy} />
      <Num label="Most views a day (0 = no limit)" v={v.viewsADay} set={n => put({ viewsADay: n })} busy={busy} /><Num label="How often it can be run once more" v={v.renewals} set={n => put({ renewals: n })} busy={busy} /></div>
    {none.length ? <p className="small" role="status">You set no limit on {none.join(' and ')}. People are told so.</p> : null}
    <Ticks title="Kinds of ad" all={d.formats} now={v.formats} set={formats => put({ formats })} busy={busy} name={x => KIND[x] ?? words(x)} /><Ticks title="Where it is shown (never in Hush)" all={d.places} now={v.places} set={places => put({ places })} busy={busy} name={place} />
    <details className="mt"><summary>Only in some states ({v.states.length || 'all of India'})</summary><Ticks title="Tick none for all of India" all={d.states.map(s => s.id)} now={v.states} set={states => put({ states })} busy={busy} name={x => d.states.find(s => s.id === x)?.name ?? x} /></details>
    <label className="row mt" style={{ gap: 8 }}><input type="checkbox" checked={v.review} disabled={busy} onChange={e => put({ review: e.target.checked })} /> A person of our team looks at each free ad first</label>
    <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={v.checked} disabled={busy} onChange={e => put({ checked: e.target.checked })} /> Only for accounts we have checked</label>
    {say}<button className="btn mt" disabled={busy || !f || !v.formats.length || !v.places.length || v.running < 1 || v.days < 1 || v.days > 90} onClick={() => void save('Change the rules of free ads. Ads that run already keep their own.', reason => api('/admin/ads/free', { method: 'PUT', body: { ...v, reason, version: d.version } }))}>Save</button><Past h={d.history} /></>}</Card>;
}

type LimitsV = Partial<Record<'perMonth' | 'running' | 'days' | 'viewsADay', number | null>>;
type Line = { id: string; name: string; line: string; free: string; paid: string; limits: LimitsV };
const SAY = [['', 'Not said'], ['yes', 'Yes'], ['no', 'No']] as const;
function Who() {
  const { Card } = KIT; const q = useApi<Page & { kinds: Line[]; limits: Record<string, { min: number; max: number }> }>('/admin/ads/who'); const [f, setF] = useState<Line[] | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); }); const rows = f ?? q.data?.kinds;
  const put = (id: string, x: Partial<Line>) => rows && setF(rows.map(r => r.id === id ? { ...r, ...x } : r)); const NAME = { perMonth: 'a month', running: 'at once', days: 'days', viewsADay: 'views a day' } as const;
  return <Card title="Who may make which ad"><p className="muted">A person can be several of these at once. One “No” decides. Otherwise one “Yes” is enough. Where nothing is said, free ads are closed and paid ads are open.</p><SwitchHere k="adsByAccount" />{q.error ? <Off r={q} /> : !rows || !q.data ? <Load q={q} /> : <>
    {q.data.on && !rows.some(r => r.free === 'yes') ? <p className="small" role="status">No line says “Yes” to free ads, so nobody can make one now.</p> : null}
    <div className="tablewrap"><table className="tbl"><thead><tr><th>Kind of account</th><th>Free ads</th><th>Paid ads</th><th>Own limits for free ads (empty: the general ones)</th></tr></thead><tbody>{rows.map(r => <tr key={r.id}><td>{r.name}<div className="small muted">{r.line}</div></td>
      {(['free', 'paid'] as const).map(k => <td key={k}><select aria-label={`${k === 'free' ? 'Free' : 'Paid'} ads for ${r.name}`} value={r[k]} disabled={busy} onChange={e => put(r.id, { [k]: e.target.value })}>{SAY.map(([a, b]) => <option key={a} value={a}>{b}</option>)}</select></td>)}
      <td><div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{(Object.keys(NAME) as (keyof typeof NAME)[]).map(k => <label key={k} className="small">{NAME[k]}<input inputMode="numeric" style={{ width: 76 }} disabled={busy || r.free !== 'yes'} value={r.limits[k] ?? ''} maxLength={8} onChange={e => put(r.id, { limits: { ...r.limits, [k]: e.target.value.replace(/\D/g, '') === '' ? null : whole(e.target.value) } })} /></label>)}</div></td></tr>)}</tbody></table></div>
    {say}<button className="btn mt" disabled={busy || !f} onClick={() => void save('Change who may make which ad.', reason => api('/admin/ads/who', { method: 'PUT', body: { kinds: Object.fromEntries(rows.map(r => [r.id, { free: r.free, paid: r.paid, limits: Object.fromEntries(Object.entries(r.limits).filter(([, n]) => n != null)) }])), reason, version: q.data!.version } }))}>Save</button><Past h={q.data.history} /></>}</Card>;
}

type GiftRow = { id: string; business: string; days: number; viewsADay: number; until: number; note: string; reason: string; by: string; by2: string; at: number; state: 'used' | 'over' | 'open'; status?: string; views?: number; taps?: number };
function Gifts() {
  const { Card, Pill } = KIT; const q = useApi<{ on: boolean; items: GiftRow[]; places: string[] }>('/admin/ads/gift'); const empty = { to: '', days: 7, viewsADay: 1000, places: ['feed'], useWithinDays: 60, note: '' }; const [f, setF] = useState(empty); const { busy, save, say } = useSave(() => q.reload());
  const STATE = { open: 'not used yet', used: 'used', over: 'time is over' } as const;
  return <Card title="Give somebody one free ad"><p className="muted">They make the ad themselves and it is checked like any other. A second person must say yes to each gift.</p><SwitchHere k="adsGift" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    {q.data.items.length ? <table className="tbl"><tbody>{q.data.items.map(g => <tr key={g.id}><td>{g.business}<div className="small muted">{g.days} days, {g.viewsADay ? `${g.viewsADay} views a day` : 'no limit on views'}. {g.reason}</div></td><td><Pill tone={g.state === 'open' ? 'mint' : 'gray'}>{STATE[g.state]}</Pill>{g.views != null ? <div className="small muted">{g.views} views, {g.taps} taps</div> : null}</td><td className="small">{g.by} and {g.by2}, {day(g.at)}</td></tr>)}</tbody></table> : <p className="muted">No gifts yet.</p>}
    {q.data.on ? <><div className="grid mt" style={{ gap: 8 }}><label>Who gets it (@name of the account)<input value={f.to} maxLength={60} disabled={busy} onChange={e => setF({ ...f, to: e.target.value })} /></label><Num label="Days it runs" v={f.days} set={days => setF({ ...f, days })} busy={busy} /><Num label="Most views a day (0 = no limit)" v={f.viewsADay} set={viewsADay => setF({ ...f, viewsADay })} busy={busy} />
      <Num label="Days they have to use it" v={f.useWithinDays} set={useWithinDays => setF({ ...f, useWithinDays })} busy={busy} /><label>A line for them (optional)<input value={f.note} maxLength={200} disabled={busy} onChange={e => setF({ ...f, note: e.target.value })} /></label></div>
      <Ticks title="Where it is shown" all={q.data.places} now={f.places} set={places => setF({ ...f, places })} busy={busy} name={place} />
      {say}<button className="btn mt" disabled={busy || f.to.trim().length < 2 || !f.places.length || f.days < 1 || f.days > 90 || f.useWithinDays < 1 || f.useWithinDays > 365} onClick={() => void save(`Give one free ad to ${f.to.trim()}: ${f.days} days.`, reason => api('/admin/ads/gift', { method: 'POST', body: { ...f, to: f.to.trim(), note: f.note.trim(), reason: reason.length < 10 ? `${reason} (admin panel)` : reason } }), () => setF(empty))}>Ask for this gift</button></> : null}</>}</Card>;
}

function Links() {
  const { Card } = KIT; const q = useApi<Page & { all: { id: string; name: string; open: boolean }[] }>('/admin/ads/links'); const [f, setF] = useState<string[] | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); }); const now = f ?? q.data?.all.filter(x => x.open).map(x => x.id) ?? [];
  return <Card title="Where the button of an ad may go"><p className="muted">Every link is checked: a safe address, not on the blocked list, and not hidden behind a short link. While this is off, an ad can only open a website, as before.</p><SwitchHere k="adsLinkKinds" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    <Ticks title="Allowed" all={q.data.all.map(x => x.id)} now={now} set={setF} busy={busy} name={x => q.data!.all.find(y => y.id === x)?.name ?? x} />
    {say}<button className="btn mt" disabled={busy || !f} onClick={() => void save('Change where the button of an ad may go.', reason => api('/admin/ads/links', { method: 'PUT', body: { kinds: now, reason, version: q.data!.version } }))}>Save</button><Past h={q.data.history} /></>}</Card>;
}

function Lines() {
  const { Card } = KIT; const q = useApi<Page & { groups: { id: string; name: string; lines: string[] }[] }>('/admin/ads/taglines'); const [f, setF] = useState<Record<string, string> | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); });
  const now = f ?? Object.fromEntries((q.data?.groups ?? []).map(g => [g.id, g.lines.join('\n')])), long = Object.values(now).flatMap(t => t.split('\n')).find(l => l.trim().length > 80);
  return <Card title="Ready taglines"><p className="muted">People pick a line and change it as they like. Write one line in each row, at most 80 letters. A line that reads like a notice from us, or has a blocked word, is refused.</p><SwitchHere k="adsTaglineIdeas" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    <div className="grid" style={{ gap: 8 }}>{q.data.groups.map(g => <label key={g.id}>{g.name}<textarea rows={6} value={now[g.id] ?? ''} disabled={busy} onChange={e => setF({ ...now, [g.id]: e.target.value })} /></label>)}</div>{long ? <p className="small" role="alert">Too long: {long.trim().slice(0, 60)}…</p> : null}
    {say}<button className="btn mt" disabled={busy || !f || !!long} onClick={() => void save('Change the ready taglines.', reason => api('/admin/ads/taglines', { method: 'PUT', body: { groups: Object.fromEntries(Object.entries(now).map(([k, t]) => [k, t.split('\n').map(l => l.trim()).filter(Boolean)])), reason, version: q.data!.version } }))}>Save</button><Past h={q.data.history} /></>}</Card>;
}

type OrderV = { order: string[]; freeFirst: boolean; own: { on: boolean; title: string; body: string; cta: string; url: string; picture: string } };
function Order() {
  const { Card } = KIT; const q = useApi<Page & { settings: OrderV; groups: { id: string; name: string }[] }>('/admin/ads/order'); const [f, setF] = useState<OrderV | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); }); const v = f ?? q.data?.settings;
  const name = (id: string) => q.data?.groups.find(g => g.id === id)?.name ?? id; const up = (i: number) => { if (!v || i < 1) return; const o = [...v.order]; [o[i - 1], o[i]] = [o[i], o[i - 1]]; setF({ ...v, order: o }); };
  const early = v ? v.order.indexOf('free') < v.order.indexOf('paid') : false, own = (x: Partial<OrderV['own']>) => v && setF({ ...v, own: { ...v.own, ...x } }), empty = v?.own.on && (!v.own.title.trim() || !v.own.url.trim());
  return <Card title="Which ad comes first"><p className="muted">When several ads fit the same place, the first group with a fitting ad is shown. Notices from us always stand above every ad. While this is off: paid ads, then free ads, then our small own ads.</p><SwitchHere k="adsOrder" />{q.error ? <Off r={q} /> : !v || !q.data ? <Load q={q} /> : <>
    <ol>{v.order.map((id, i) => <li key={id} style={{ marginBottom: 6 }}>{name(id)} {i ? <button type="button" className="btn sm ghost" aria-label={`Move up: ${name(id)}`} disabled={busy} onClick={() => up(i)}>Move up</button> : null}</li>)}</ol>
    <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={v.freeFirst} disabled={busy} onChange={e => setF({ ...v, freeFirst: e.target.checked })} /> Free ads may come before paid ones</label>{early && !v.freeFirst ? <p className="small" role="alert">Free ads stand before paid ones. Tick the line above if you want that, or move paid ads up.</p> : null}
    <label className="row mt" style={{ gap: 8 }}><input type="checkbox" checked={v.own.on} disabled={busy} onChange={e => own({ on: e.target.checked })} /> Show a picture of our own when nothing fits</label>
    {v.own.on ? <div className="grid" style={{ gap: 8 }}><label>Headline<input value={v.own.title} maxLength={80} disabled={busy} onChange={e => own({ title: e.target.value })} /></label><label>Text<input value={v.own.body} maxLength={200} disabled={busy} onChange={e => own({ body: e.target.value })} /></label><label>Button<input value={v.own.cta} maxLength={20} disabled={busy} onChange={e => own({ cta: e.target.value })} /></label>
      <label>Link (https)<input value={v.own.url} maxLength={300} disabled={busy} onChange={e => own({ url: e.target.value })} /></label><label>Picture (address inside our app, /media/…)<input value={v.own.picture} maxLength={200} disabled={busy} onChange={e => own({ picture: e.target.value })} /></label></div> : null}
    {say}<button className="btn mt" disabled={busy || !f || (early && !v.freeFirst) || !!empty} onClick={() => void save('Change which ad comes first.', reason => api('/admin/ads/order', { method: 'PUT', body: { ...v, reason, version: q.data!.version } }))}>Save</button><Past h={q.data.history} /></>}</Card>;
}

/** The small parts of the ad form: a switch each, nothing to set. */
function Parts() {
  const { Card } = KIT;
  return <Card title="More for every ad"><p className="muted">Tagline, offer, brand name and hashtags. Words for people who can’t see the picture, lines under a video, and the same ad in more languages. Seven more buttons. Dates for one version, so a festival picture comes and goes by itself. More days for an ad from our team, in Ads Desk. A question to our team about one ad.</p><SwitchHere k={['adsTagline', 'adsAccess', 'adsMoreButtons', 'adsVersionDates', 'adsMoreDays', 'adsHelpAsk']} />
    <p><a className="btn sm ghost" href="#/campaigns">Ads waiting for a check</a> <a className="btn sm ghost" href="#/adspricing">Prices and packages</a> <a className="btn sm ghost" href="#/switchdesk">Who gets each feature</a></p></Card>;
}

type Service = { id: string; name: string; state: 'off' | 'needs_key' | 'saved' | 'answered' | 'refused'; says: string; at: number | null; words: string | null; errors: { at: number; words: string }[] };
/** Google Analytics, Google Ads and Meta: a place for the keys, what they answered, what went wrong. The check is the only call, with a made-up event (ads_outside.py). */
function Outside() {
  const { Card, Pill } = KIT; const q = useApi<{ on: boolean; services: Service[] }>('/admin/ads/outside'); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState('');
  const check = async (s: Service) => { setBusy(s.id); setMsg(''); try { const r = await api<{ ok: boolean; message: string }>(`/admin/integrations/${s.id}/test`, { method: 'POST' }); setMsg(`${s.name}: ${r.message}`); q.reload(); } catch (e) { setMsg(`Not checked. ${(e as Error).message}`); } finally { setBusy(''); } };
  return <Card title="Outside ad services"><p className="muted">Nobody needs these: LoopVib counts its own ads itself. Here is only a place for the keys and a check of each one. Nothing about people is sent. Sending comes later, with real keys and only for people who say yes.</p><SwitchHere k="adsOutside" />{q.error ? <Off r={q} /> : <Load q={q} />}
    {q.data ? <table className="tbl"><tbody>{q.data.services.map(s => <tr key={s.id}><td><b>{s.name}</b>{s.words ? <div className="small muted">{s.words}{s.at ? ` (${day(s.at)})` : ''}</div> : null}
      {s.errors.length ? <details className="small"><summary>What went wrong ({s.errors.length})</summary><ul>{s.errors.map((e, i) => <li key={i}>{day(e.at)}: {e.words}</li>)}</ul></details> : null}</td>
      <td><Pill tone={s.state === 'answered' ? 'green' : s.state === 'refused' ? 'red' : 'gray'}>{s.says}</Pill></td>
      <td className="r">{s.state === 'off' ? null : s.state === 'needs_key' ? <a className="btn sm ghost" href="#/plugs">Add the key</a> : <button className="btn sm ghost" disabled={!!busy} onClick={() => void check(s)}>{busy === s.id ? 'Checking' : 'Check now'}</button>}</td></tr>)}</tbody></table> : null}
    {msg ? <p role="status" className="small">{msg}</p> : null}</Card>;
}
