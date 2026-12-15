/* Admin promotions (owner 15 Dec): look and frames, places, product, who, when and how often, inside Edit; and the seen report.
   Promotion Centre, Promotions. Saved with the same PUT as the rest of the promotion. */
import { KIT } from '../App';
import { useApi, uploadFile } from '../api';
import type { PromoFull } from '../promoEdit';
import { NEW_LOOKS, NAMES, frameAt, toggle, type Extra, type Seg } from '../promoRules';

type Opts = { newPlaces?: string[]; productList?: { id: string; name: string }[]; places?: Record<string, boolean>; products?: Record<string, boolean>; looks?: Record<string, boolean> };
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
  if (p.channel !== 'card' || p.format === 'fullscreen') return null;
  return <details className="mt"><summary className="small">Look, places, who, when and how often</summary>
    <div className="row wrap mt"><label className="small">Look <select value={x.format} onChange={e => set({ ...x, format: e.target.value })}>
      {[...new Set([p.format, 'image', 'video', 'banner', 'card', 'text', ...NEW_LOOKS])].map(k => <option key={k} value={k}>{n(k) + off(o.looks, k, NEW_LOOKS.includes(k))}</option>)}</select></label>
      <label className="small">Product <select value={st.product ?? ''} onChange={e => set({ ...x, style: { ...st, product: e.target.value || undefined } })}><option value="">None</option>
        {(o.productList ?? []).map(a => <option key={a.id} value={a.id}>{a.name + off(o.products, a.id)}</option>)}</select></label>
      <label className="small">Cost <select value={st.billing?.mode ?? 'free'} onChange={e => set({ ...x, style: { ...st, billing: { dailyPaise: 0, totalPaise: 0, ...st.billing, mode: e.target.value } } })}><option value="free">Free, our own</option><option value="paid">Paid, for reports only</option></select></label>
      {st.billing?.mode === 'paid' ? <label className="small">Budget in all (₹) <input type="number" min={0} value={(st.billing.totalPaise ?? 0) / 100} onChange={e => set({ ...x, style: { ...st, billing: { mode: 'paid', dailyPaise: 0, ...st.billing, totalPaise: Math.round(Math.max(0, +e.target.value || 0) * 100) } } })} /></label> : null}</div>
    {['story', 'carousel'].includes(x.format) ? <div className="mt"><b className="small">Frames (2 to 10)</b>{frames.map((f, i) => <div key={f.url + i} className="row wrap mt">
      <span className="small">{i + 1}. {f.kind}</span>
      <input aria-label={`Frame ${i + 1} title`} placeholder="Title" maxLength={80} value={f.title ?? ''} onChange={e => set(frameAt(x, i, { title: e.target.value }))} />
      <input aria-label={`Frame ${i + 1} button`} placeholder="Button text" maxLength={30} value={f.ctaLabel ?? ''} onChange={e => set(frameAt(x, i, { ctaLabel: e.target.value }))} />
      <input aria-label={`Frame ${i + 1} link`} placeholder="https:// or loopvib://open/" maxLength={300} value={f.ctaUrl ?? ''} onChange={e => set(frameAt(x, i, { ctaUrl: e.target.value || null }))} />
      <input aria-label={`Frame ${i + 1} description for screen readers`} placeholder="Describe the picture" maxLength={200} value={f.alt ?? ''} onChange={e => set(frameAt(x, i, { alt: e.target.value }))} />
      <button className="btn sm ghost" disabled={!i} onClick={() => set({ ...x, style: { ...st, frames: frames.map((y, j) => j === i - 1 ? f : j === i ? frames[i - 1] : y) } })}>Move up</button>
      <button className="btn sm ghost" onClick={() => set({ ...x, style: { ...st, frames: frames.filter((_, j) => j !== i) } })}>Remove</button></div>)}
      {frames.length < 10 ? <label className="small">Add a picture or video <input type="file" accept="image/*,video/*" disabled={busy} onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void add(f); }} /></label> : null}</div> : null}
    <div className="row wrap mt"><b className="small">Places</b>{[...OLD_PLACES, ...(o.newPlaces ?? [])].map(k => box(n(k) + (OLD_PLACES.includes(k) ? o.places?.[k] === false ? ' (switched off)' : '' : off(o.places, k)), x.surfaces.includes(k), () => set({ ...x, surfaces: toggle(x.surfaces, k) })))}</div>
    <div className="row wrap mt"><b className="small">Phone</b>{([['android', 'Android'], ['ios', 'iPhone'], ['web', 'Web']] as const).map(([k, l]) => box(l, (seg.platforms ?? []).includes(k), () => sg({ platforms: toggle(seg.platforms ?? [], k) })))}
      <b className="small">Language</b>{LANGS.map(([k, l]) => box(l, (seg.langs ?? []).includes(k), () => sg({ langs: toggle(seg.langs ?? [], k) })))}</div>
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
    <p className="note">No box ticked means everyone, or every day. Anything marked “switched off” is not shown until you switch it on in Settings. Press Save changes when you finish.</p>
  </details>;
}

type Seen = { views: number; people: number; repeatPeople: number; notInterested: number; installed: number; notInstalled: number; perDay: { day: string; views: number; people: number; perPerson: number }[];
  byZone?: { name: string; views: number; people: number }[]; byState: { name: string; views: number; people: number }[]; byDistrict: { name: string; views: number; people: number }[]; history: { handle: string; views: number; firstAt: number; lastAt: number }[] };
const count = (k: number, one: string, many: string) => `${k} ${k === 1 ? one : many}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
export function PromoSeen({ id }: { id: string }) {
  const { Gate } = KIT; const r = useApi<Seen>(`/admin/promotions/${id}/seen`);
  return <Gate rs={[r]}>{() => { const d = r.data!; const area = (l: string, xs: Seen['byState']) => <div><b className="small">{l}</b><ul>{xs.map(a => <li key={a.name}>{a.name || 'Not known'}: {count(a.views, 'view', 'views')} · {count(a.people, 'person', 'people')}</li>)}</ul></div>;
    return <div className="mt"><b className="small">Who saw it</b>
      <p className="small">{count(d.views, 'view', 'views')} · {count(d.people, 'person', 'people')} · {d.repeatPeople} saw it again · {d.notInterested} not interested · {d.installed} had the product · {d.notInstalled} did not</p>
      {d.views ? <div className="row wrap" style={{ alignItems: 'flex-start', gap: 24 }}>
        <div><b className="small">By day</b><ul>{d.perDay.map(a => <li key={a.day}>{a.day}: {count(a.views, 'view', 'views')} · {count(a.people, 'person', 'people')} · {a.perPerson} each</li>)}</ul></div>{d.byZone ? area('By zone', d.byZone) : null}{area('By state', d.byState)}{area('By district', d.byDistrict)}
        <div><b className="small">Latest 50 people</b><ul>{d.history.map(h => <li key={h.handle}>{h.handle}: {h.views} · first {when(h.firstAt)} · last {when(h.lastAt)}</li>)}</ul></div></div> : null}</div>; }}</Gate>;
}
