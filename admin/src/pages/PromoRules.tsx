/* Admin promotions (owner 15 Dec): look and frames, places, product, who, when and how often, inside Edit; and the seen report.
   Promotion Centre, Promotions. Saved with the same PUT as the rest of the promotion. */
import { KIT } from '../App';
import { useState } from 'react';
import { api, useApi, uploadFile, downloadCsv } from '../api';
import type { PromoFull } from '../promoEdit';
import { NEW_LOOKS, NAMES, GOALS, frameAt, shopAt, toggle, wordsAt, type Extra, type Seg, type ShopPlace } from '../promoRules';
import { ask } from '../Ask';
import { codeWord } from '../plainWords';

type Opts = { newPlaces?: string[]; productList?: { id: string; name: string }[]; places?: Record<string, boolean>; products?: Record<string, boolean>; looks?: Record<string, boolean>; shopPlaces?: ShopPlace[] };
const OLD_PLACES = ['home', 'explore', 'feed', 'flicks', 'blinks', 'web'], DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const LANGS: [string, string][] = [['en', 'English'], ['ta', 'Tamil'], ['hi', 'Hindi'], ['te', 'Telugu'], ['kn', 'Kannada'], ['ml', 'Malayalam'], ['mr', 'Marathi'], ['bn', 'Bengali'], ['gu', 'Gujarati'], ['pa', 'Punjabi']];
const n = (k: string) => NAMES[k] ?? k;

export function PromoRules({ p, x, set, busy, run }: { p: PromoFull; x: Extra; set: (x: Extra) => void; busy: boolean; run: (fn: () => Promise<unknown>, ok: string) => Promise<void> }) {
  const o = useApi<Opts>('/admin/promotions/settings').data ?? {}; const seg = x.segment, st = x.style, frames = st.frames ?? [];
  const sg = (b: Partial<Seg>) => set({ ...x, segment: { ...seg, ...b } }); const num = (v: string, max: number) => Math.max(0, Math.min(max, Math.floor(+v) || 0));
  const off = (m: Record<string, boolean> | undefined, k: string, isNew = true) => isNew && m?.[k] !== true ? ' (switched off)' : '';
  const box = (l: string, on: boolean, f: () => void) => <label key={l} className="small"><input type="checkbox" checked={on} onChange={f} /> {l}</label>;
  const field = (l: string, k: 'lifetimeCap' | 'everyHours' | 'totalCap' | 'newWithinDays' | 'olderThanDays', max: number) =>
    <label className="small">{l} <input type="number" min={0} max={max} value={seg[k] ?? 0} onChange={e => sg({ [k]: num(e.target.value, max) })} /></label>;
  const add = (file: File) => run(async () => { const u = await uploadFile(file); set({ ...x, style: { ...st, frames: [...frames, { url: u.url, kind: file.type.startsWith('video/') ? 'video' : 'image' }] } }); }, 'Added. Save to use it.');
  const cross = useApi<{ on: boolean; brands: { id: string; name: string; active: boolean }[] }>('/admin/brand-cross').data;
  const tpl = useApi<{ items: Template[] }>('/admin/promotions/rule-templates'); const [wl, setWl] = useState('ta'); const w = st.words?.[wl];
  const hasVideo = (p as { media?: { kind?: string } | null }).media?.kind === 'video' || ['video', 'shorts', 'drift'].includes(x.format);
  if (p.channel !== 'card') return null;
  const shopPlaces = (o.shopPlaces ?? []).filter(s => (s.surface === 'shopopen') === (p.format === 'fullscreen'));
  const shop = shopPlaces.length ? <div className="row wrap mt"><b className="small">In the shop, one place</b>{shopPlaces.map(s => box(s.name + (s.on ? '' : ' (switched off)'), st.slot === s.id, () => set(shopAt(x, s))))}
    {st.slot && p.format !== 'fullscreen' ? box('It moves', st.moving === true, () => set({ ...x, style: { ...st, moving: !st.moving } })) : null}</div> : null;
  if (p.format === 'fullscreen') return shop;
  return <details className="mt"><summary className="small">Look, places, who, when and how often</summary>
    <div className="row wrap mt"><label className="small">Look <select value={x.format} onChange={e => set({ ...x, format: e.target.value })}>
      {[...new Set([p.format, 'image', 'video', 'banner', 'card', 'text', ...NEW_LOOKS])].map(k => <option key={k} value={k}>{n(k) + off(o.looks, k, NEW_LOOKS.includes(k))}</option>)}</select></label>
      <label className="small">Product <select value={st.product ?? ''} onChange={e => set({ ...x, style: { ...st, product: e.target.value || undefined } })}><option value="">None</option>
        {(o.productList ?? []).map(a => <option key={a.id} value={a.id}>{a.name + off(o.products, a.id)}</option>)}</select></label>
      <label className="small">Cost <select value={st.billing?.mode ?? 'free'} onChange={e => set({ ...x, style: { ...st, billing: { dailyPaise: 0, totalPaise: 0, ...st.billing, mode: e.target.value } } })}><option value="free">Free, our own</option><option value="paid">Paid, for reports only</option></select></label>
      {st.billing?.mode === 'paid' ? <label className="small">Budget in all (₹) <input type="number" min={0} value={(st.billing.totalPaise ?? 0) / 100} onChange={e => set({ ...x, style: { ...st, billing: { mode: 'paid', dailyPaise: 0, ...st.billing, totalPaise: Math.round(Math.max(0, +e.target.value || 0) * 100) } } })} /></label> : null}
      {st.billing?.mode === 'paid' ? <label className="small">Our price for 1,000 views (₹, optional: it stops when the budget is reached) <input type="number" min={0} value={(st.billing.per1000Paise ?? 0) / 100} onChange={e => set({ ...x, style: { ...st, billing: { mode: 'paid', dailyPaise: 0, totalPaise: 0, ...st.billing, per1000Paise: Math.round(Math.max(0, +e.target.value || 0) * 100) } } })} /></label> : null}
      {cross?.on ? <label className="small">Shows another brand of ours <select value={st.forBrand ?? ''} onChange={e => set({ ...x, style: { ...st, forBrand: e.target.value || undefined } })}><option value="">No</option>{cross.brands.filter(b => b.active).map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></label> : null}</div>
    <div className="row wrap mt"><label className="small">Goal, for our reports <select value={st.goal ?? ''} onChange={e => set({ ...x, style: { ...st, goal: e.target.value || null } })}><option value="">None</option>{GOALS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <label className="small">Small print <input maxLength={200} value={st.note ?? ''} onChange={e => set({ ...x, style: { ...st, note: e.target.value } })} /></label>
      {box('Every year on the same days (needs a start and an end)', st.yearly === true, () => set({ ...x, style: { ...st, yearly: !st.yearly } }))}</div>
    {hasVideo ? <label className="small mt" style={{ display: 'block' }}>Subtitles for the video, one line each, for example: 0:03 Hello<br /><textarea rows={4} maxLength={6000} value={st.subs ?? ''} onChange={e => set({ ...x, style: { ...st, subs: e.target.value } })} /></label> : null}
    <div className="row wrap mt"><label className="small">Words in <select value={wl} onChange={e => setWl(e.target.value)}>{LANGS.slice(1).map(([k, l]) => <option key={k} value={k}>{l + (st.words?.[k] ? st.words[k].on ? ' (on)' : ' (not checked)' : '')}</option>)}</select></label>
      <input aria-label="Title in this language" placeholder="Title" maxLength={120} value={w?.title ?? ''} onChange={e => set(wordsAt(x, wl, { title: e.target.value }))} />
      <input aria-label="Text in this language" placeholder="Text" maxLength={1000} value={w?.text ?? ''} onChange={e => set(wordsAt(x, wl, { text: e.target.value }))} />
      <input aria-label="Button text in this language" placeholder="Button text" maxLength={30} value={w?.ctaLabel ?? ''} onChange={e => set(wordsAt(x, wl, { ctaLabel: e.target.value }))} />
      <input aria-label="Small print in this language" placeholder="Small print" maxLength={200} value={w?.note ?? ''} onChange={e => set(wordsAt(x, wl, { note: e.target.value }))} />
      {hasVideo ? <textarea aria-label="Subtitles in this language" placeholder="0:03 Subtitles" rows={2} maxLength={6000} value={w?.subs ?? ''} onChange={e => set(wordsAt(x, wl, { subs: e.target.value }))} /> : null}
      {w?.title.trim() ? box('Checked: show it', w.on === true, () => set(wordsAt(x, wl, { on: !w.on }))) : null}</div>
    {['story', 'carousel'].includes(x.format) ? <div className="mt"><b className="small">Frames (2 to 10)</b>{frames.map((f, i) => <div key={f.url + i} className="row wrap mt">
      <span className="small">{i + 1}. {codeWord(f.kind)}</span>
      <input aria-label={`Frame ${i + 1} title`} placeholder="Title" maxLength={80} value={f.title ?? ''} onChange={e => set(frameAt(x, i, { title: e.target.value }))} />
      <input aria-label={`Frame ${i + 1} button`} placeholder="Button text" maxLength={30} value={f.ctaLabel ?? ''} onChange={e => set(frameAt(x, i, { ctaLabel: e.target.value }))} />
      <input aria-label={`Frame ${i + 1} link`} placeholder="https:// or loopvib://open/" maxLength={300} value={f.ctaUrl ?? ''} onChange={e => set(frameAt(x, i, { ctaUrl: e.target.value || null }))} />
      <input aria-label={`Frame ${i + 1} description for screen readers`} placeholder="Describe the picture" maxLength={200} value={f.alt ?? ''} onChange={e => set(frameAt(x, i, { alt: e.target.value }))} />
      <button className="btn sm ghost" disabled={!i} onClick={() => set({ ...x, style: { ...st, frames: frames.map((y, j) => j === i - 1 ? f : j === i ? frames[i - 1] : y) } })}>Move up</button>
      <button className="btn sm ghost" onClick={() => set({ ...x, style: { ...st, frames: frames.filter((_, j) => j !== i) } })}>Remove</button></div>)}
      {frames.length < 10 ? <label className="small">Add a picture or video <input type="file" accept="image/*,video/*" disabled={busy} onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void add(f); }} /></label> : null}</div> : null}
    <div className="row wrap mt"><b className="small">Places</b>{[...OLD_PLACES, ...(o.newPlaces ?? [])].map(k => box(n(k) + (OLD_PLACES.includes(k) ? o.places?.[k] === false ? ' (switched off)' : '' : off(o.places, k)), x.surfaces.includes(k), () => { const { slot, moving, ...rest } = st; set(slot ? { ...x, surfaces: [k], style: rest } : { ...x, surfaces: toggle(x.surfaces, k) }); }))}</div>
    {shop}
    {x.surfaces.includes('landing') ? <div className="row wrap mt"><b className="small">Website pages</b>{([['home', 'Front page'], ['hush', 'Hush'], ['glow', 'Glow'], ['raji', 'RAJI'], ['features', 'Features'], ['products', 'Our other apps'], ['creators', 'Creators'], ['business', 'Business'], ['advertisers', 'Advertisers'], ['about', 'About'], ['local', 'Made in Dharmapuri (monthly local story)']] as const).map(([k, l]) => box(l, (st.pages?.length ? st.pages : ['home']).includes(k), () => set({ ...x, style: { ...st, pages: toggle(st.pages?.length ? st.pages : ['home'], k) } })))}</div> : null}
    <div className="row wrap mt"><b className="small">Phone</b>{([['android', 'Android'], ['ios', 'iPhone'], ['web', 'Web']] as const).map(([k, l]) => box(l, (seg.platforms ?? []).includes(k), () => sg({ platforms: toggle(seg.platforms ?? [], k) })))}
      <b className="small">Language</b>{LANGS.map(([k, l]) => box(l, (seg.langs ?? []).includes(k), () => sg({ langs: toggle(seg.langs ?? [], k) })))}</div>
    <div className="row wrap mt"><b className="small">Screen</b>{([['phone', 'Phone'], ['tablet', 'Tablet'], ['desktop', 'Computer']] as const).map(([k, l]) => box(l, (seg.devices ?? []).includes(k), () => sg({ devices: toggle(seg.devices ?? [], k) })))}
      <label className="small">App version from <input size={6} placeholder="any" value={seg.minVersion ?? ''} onChange={e => sg({ minVersion: e.target.value.trim() })} /></label><label className="small">to <input size={6} placeholder="any" value={seg.maxVersion ?? ''} onChange={e => sg({ maxVersion: e.target.value.trim() })} /></label>
      <b className="small">Account</b>{([['general', 'Personal'], ['professional', 'Professional'], ['organisation', 'Business']] as const).map(([k, l]) => box(l, (seg.accounts ?? []).includes(k), () => sg({ accounts: toggle(seg.accounts ?? [], k) })))}
      <label className="small">Plans, with commas <input placeholder="any, for example free, plus" defaultValue={(seg.plans ?? []).join(', ')} onBlur={e => sg({ plans: e.target.value.split(',').map(s => s.trim().toLowerCase()).filter(Boolean) })} /></label></div>
    <div className="row wrap mt"><label className="small">Gender, only as people told us <select value={seg.gender ?? 'all'} onChange={e => sg({ gender: e.target.value })}><option value="all">Everyone</option><option value="female">Female</option><option value="male">Male</option></select></label>
      <label className="small">Product on the phone <select value={seg.installed ?? 'all'} onChange={e => sg({ installed: e.target.value })}><option value="all">Any</option><option value="no">Not installed</option><option value="yes">Installed</option></select></label>
      {field('Joined within days (0 = any)', 'newWithinDays', 3650)}{field('Joined at least days ago (0 = any)', 'olderThanDays', 3650)}</div>
    <div className="row wrap mt"><b className="small">Days</b>{DAYS.map((l, d) => box(l, (seg.days ?? []).includes(d), () => sg({ days: toggle(seg.days ?? [], d) })))}
      <label className="small">From hour <input type="number" min={0} max={23} value={seg.hours?.[0] ?? 0} onChange={e => sg({ hours: [num(e.target.value, 23), seg.hours?.[1] ?? 24] })} /></label>
      <label className="small">to hour <input type="number" min={1} max={24} value={seg.hours?.[1] ?? 24} onChange={e => sg({ hours: [seg.hours?.[0] ?? 0, num(e.target.value, 24)] })} /></label></div>
    <div className="row wrap mt"><b className="small">How often each person sees it</b>
      <button className="btn sm ghost" onClick={() => sg({ lifetimeCap: 1, everyHours: 0 })}>Once only</button>
      {field('Times in all (0 = no limit)', 'lifetimeCap', 1000)}{field('Hours between two views (0 = none)', 'everyHours', 720)}
      <label className="small">Times a day <input type="number" min={1} max={20} value={x.perUserDaily} onChange={e => set({ ...x, perUserDaily: Math.max(1, num(e.target.value, 20)) })} /></label>
      {field('Views by everyone together (0 = no limit)', 'totalCap', 1_000_000_000)}</div>
    <div className="row wrap mt"><b className="small">Saved rules</b><label className="small">Use <select value="" onChange={e => { const t = tpl.data?.items.find(i => i.name === e.target.value); if (t) set({ ...x, segment: { ...t.segment }, perUserDaily: t.perUserDaily }); }}><option value="">Choose</option>{(tpl.data?.items ?? []).map(t => <option key={t.name} value={t.name}>{t.name}</option>)}</select></label>
      <button className="btn sm ghost" disabled={busy} onClick={async () => { const name = await ask('Name for these rules'); if (name?.trim()) await run(async () => { await api('/admin/promotions/rule-templates', { method: 'PUT', body: { name, segment: seg, perUserDaily: x.perUserDaily } }); tpl.reload(); }, 'Saved successfully.'); }}>Save these rules</button>
      <span className="small">A copy: promotions saved before never change.</span></div>
    <p className="note">No box ticked means everyone, or every day. Anything marked “switched off” is not shown until you switch it on in Settings. Press Save changes when you finish.</p>
  </details>;
}

type Template = { name: string; segment: Seg; perUserDaily: number };
type Seen = { byPlace?: { name: string; views: number; people: number }[]; byPlatform?: { name: string; views: number; people: number }[]; views: number; people: number; repeatPeople: number; notInterested: number; swiped?: number; swipes?: number; installedAfter?: number; visited?: number; businessAfter?: number; siteTaps?: number; siteViews?: number; siteSignups?: number; installed: number; notInstalled: number; perDay: { day: string; views: number; people: number; perPerson: number }[];
  byZone?: { name: string; views: number; people: number }[]; byState: { name: string; views: number; people: number }[]; byDistrict: { name: string; views: number; people: number }[]; history: { handle: string; views: number; firstAt: number; lastAt: number }[] };
const count = (k: number, one: string, many: string) => `${k} ${k === 1 ? one : many}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
export function PromoSeen({ id }: { id: string }) {
  const { Gate } = KIT; const r = useApi<Seen>(`/admin/promotions/${id}/seen`);
  return <Gate rs={[r]}>{() => { const d = r.data!; const area = (l: string, xs: Seen['byState']) => <div><b className="small">{l}</b><ul>{xs.map(a => <li key={a.name}>{a.name || 'Not known'}: {count(a.views, 'view', 'views')} · {count(a.people, 'person', 'people')}</li>)}</ul></div>;
    return <div className="mt"><b className="small">Who saw it</b> <button className="btn sm ghost" onClick={() => void downloadCsv(`/admin/promotions/${id}/seen.csv`, `promotion-${id}.csv`)}>Download counts</button>
      <p className="small">{count(d.views, 'view', 'views')} · {count(d.people, 'person', 'people')} · {d.repeatPeople} saw it again · {d.notInterested} not interested · {d.installed} had the product · {d.notInstalled} did not{d.swipes ? ` · ${count(d.swipes, 'swipe', 'swipes')} by ${count(d.swiped ?? 0, 'person', 'people')}` : ''}{d.installedAfter ? ` · ${d.installedAfter} installed it after a tap` : ''}{d.visited ? ` · ${d.visited} stayed after a tap` : ''}{d.businessAfter ? ` · ${d.businessAfter} opened a business account within 7 days` : ''}{d.siteTaps || d.siteViews ? ` · website: ${count(d.siteViews ?? 0, 'view', 'views')}, ${count(d.siteTaps ?? 0, 'tap', 'taps')}, ${count(d.siteSignups ?? 0, 'sign-up', 'sign-ups')}` : ''}</p>
      {d.views ? <div className="row wrap" style={{ alignItems: 'flex-start', gap: 24 }}>
        <div><b className="small">By day</b><ul>{d.perDay.map(a => <li key={a.day}>{a.day}: {count(a.views, 'view', 'views')} · {count(a.people, 'person', 'people')} · {a.perPerson} each</li>)}</ul></div>{d.byPlace ? area('By place', d.byPlace.map(a => ({ ...a, name: n(a.name) }))) : null}{d.byPlatform ? area('By device', d.byPlatform) : null}{d.byZone ? area('By zone', d.byZone) : null}{area('By state', d.byState)}{area('By district', d.byDistrict)}
        <div><b className="small">Latest 50 people</b><ul>{d.history.map(h => <li key={h.handle}>{h.handle}: {h.views} · first {when(h.firstAt)} · last {when(h.lastAt)}</li>)}</ul></div></div> : null}</div>; }}</Gate>;
}

type Sum = { days: number; byStatus: Record<string, number>; views: number; clicks: number; completed: number; notInterested: number } & Record<'byFormat' | 'byProduct' | 'byGoal' | 'byCost', { name: string; views: number }[]>;
/** Our own promotions in one card: measured views and taps, apart from paid business ads. */
export function PromoSummary() {
  const { Card, Gate } = KIT; const r = useApi<Sum>('/admin/promotions/summary'); const goal = Object.fromEntries(GOALS);
  return <Gate rs={[r]}>{() => { const d = r.data!; const part = (l: string, xs: { name: string; views: number }[], f: (k: string) => string) => <div><b className="small">{l}</b><ul>{xs.map(a => <li key={a.name}>{a.name ? f(a.name) : 'None'}: {count(a.views, 'view', 'views')}</li>)}</ul></div>;
    return <Card title={`Our own promotions, last ${d.days} days`}>
      <p className="small">{Object.entries(d.byStatus).map(([k, v]) => `${v} ${k.replace('_', ' ')}`).join(' · ') || 'None yet'}</p>
      <p className="small">{count(d.views, 'view', 'views')} · {count(d.clicks, 'tap', 'taps')} · {d.completed} watched to the end · {d.notInterested} not interested</p>
      {d.views ? <div className="row wrap" style={{ alignItems: 'flex-start', gap: 24 }}>{part('By look', d.byFormat, n)}{part('By product', d.byProduct, k => k)}{part('By goal', d.byGoal, k => goal[k] ?? k)}{part('By cost', d.byCost, k => k === 'paid' ? 'Paid, for reports' : 'Free')}</div> : null}</Card>; }}</Gate>;
}
