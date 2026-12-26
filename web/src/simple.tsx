// The parts of the simpler Ads Manager (features['adworks.simple'], OFF) and the rules card of a campaign (its own switches: next_ads.py).
import { useMemo, useState } from 'react';
import { api, mediaSrc, rupees } from './api';
import { costs, found, pickOne, rulesBody, rulesProblem, simpleOn, toForm, webPlaces, type Pick, type Rules, type RulesForm } from './simpleModel';
import { WordsOn } from './freeAds';
import type { Words } from './freeAdsModel';
import { Field, FormError, Loading, Stat, useAction, useLoad } from './ui';

export const useSimple = () => useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => simpleOn(c.features)).catch(() => false), []).data === true;

type P = { id: string; title: string; price: number; previewUrl?: string | null; active: boolean };
type Post = { id: string; caption?: string; text?: string; mediaUrl?: string | null; thumbUrl?: string | null; mediaKind?: string };
const LOAD: Record<'items' | 'posts', () => Promise<Pick[]>> = {
  items: () => api<P[]>('/store?creator=me').then(l => l.filter(p => p.active).map(p => ({ id: p.id, name: p.title, picture: p.previewUrl, note: rupees(p.price) }))),
  posts: () => api<{ items?: Post[]; posts?: Post[] }>('/users/me/posts').then(r => (r.items ?? r.posts ?? []).map(p => ({ id: p.id, name: (p.caption || p.text || 'Post without words').slice(0, 80), picture: p.thumbUrl ?? (p.mediaKind === 'video' ? null : p.mediaUrl) }))),
};
const NONE = { items: 'You have nothing on sale in your store yet. Add an item in the app first: Store, My items.', posts: 'You have no posts yet. Post something in Glow first.' };
/** Choose from your own things instead of copying an ID. When the list cannot be read the ID can still be typed. */
export function PickOwn({ what, label, now, most = 1, set }: { what: 'items' | 'posts'; label: string; now: string[]; most?: number; set: (ids: string[]) => void }) {
  const q = useLoad(LOAD[what], [what]); const [w, setW] = useState(''); const list = useMemo(() => found(q.data ?? [], w), [q.data, w]);
  if (q.loading) return <Loading rows={2} label="Loading your list" />;
  if (q.error) return <Field label={label} hint="Your list could not be read. Copy the ID from the app."><input value={now.join(', ')} onChange={e => set(e.target.value.split(/[\s,]+/).filter(Boolean).slice(0, most))} maxLength={300} /></Field>;
  return <fieldset className="field"><legend className="field__label">{label}</legend>
    {(q.data?.length ?? 0) > 8 ? <input type="search" value={w} onChange={e => setW(e.target.value)} placeholder="Search by name" aria-label="Search by name" /> : null}
    {list.length ? <div className="pickown">{list.slice(0, 60).map(x => <button key={x.id} type="button" className={`pickown__one${now.includes(x.id) ? ' on' : ''}`} aria-pressed={now.includes(x.id)} disabled={!now.includes(x.id) && most > 1 && now.length >= most} onClick={() => set(pickOne(now, x.id, most))}>
      {x.picture ? <img src={mediaSrc(x.picture)} alt="" loading="lazy" /> : <span className="pickown__blank" aria-hidden="true" />}<b>{x.name}</b>{x.note ? <span className="muted small">{x.note}</span> : null}</button>)}</div>
      : <p className="muted small">{w ? 'Nothing with this name.' : NONE[what]}</p>}
    {most > 1 ? <span className="field__hint" aria-live="polite">{now.length} of {most} chosen</span> : null}</fieldset>;
}

/** What people will see, beside the form, while the words are typed. */
export function LiveAd({ name, title, body, cta, picture, textStyle, words }: { name: string; title: string; body: string; cta?: string; picture?: string; textStyle?: string | null; words?: Words }) {
  return <aside className="livead" aria-label="How your ad looks"><p className="muted small">How your ad looks</p>
    <div className={`preview__frame${textStyle ? ` textad textad--${textStyle}` : ''}`}><p className="preview__label">Sponsored · {words?.brand || name}</p>
      {textStyle ? null : picture ? <img src={picture} alt="" /> : <div className="preview__blank">Your picture or video</div>}
      {title ? <b>{title}</b> : null}<p>{body || (title ? '' : 'Your words')}</p><WordsOn w={words} />{cta ? <span className="btn btn--primary btn--sm">{cta}</span> : null}</div>
    <p className="muted small">The size changes a little from phone to phone.</p></aside>;
}

export function CostStats({ t }: { t: { impressions: number; clicks: number; spend: number } }) {
  const c = costs(t); return <><Stat label="Cost of one click" value={c.click === null ? '—' : rupees(c.click)} /><Stat label="Cost of 1,000 views" value={c.thousand === null ? '—' : rupees(c.thousand)} /></>;
}

type Own = Record<string, unknown> & { on: Record<string, boolean>; resting?: string | null; webOpen?: Record<string, boolean>; webFits?: boolean };
/** Rules that act by themselves. Each line is there only while LoopVib has its switch on; with none on, the card is not drawn. */
export function RulesCard({ id, free = false }: { id: string; free?: boolean }) {
  const q = useLoad(() => api<Own>(`/business/campaigns/${id}/next`).catch(() => null), [id]);
  const saved = q.data && free ? { ...q.data, on: { ...q.data.on, budgetGuard: false }, webOpen: {} } : q.data;      // a free ad has no budget to guard, and is shown in the app only
  return saved && (['budgetGuard', 'pincodeAds', 'districtAds', 'salaryWeek', 'festivalBooster'].some(k => saved.on[k]) || webPlaces(saved.webOpen).length) ? <RulesForm1 key={JSON.stringify(saved)} id={id} saved={saved} done={q.setData} /> : null;
}
type Counted = { slots: { slot: string; impressions: number; clicks: number }[] };
/** The same ad on LoopVib's public website. Nobody is signed in there, so an ad for some people only is not shown. */
function OnWebsite({ id, saved, now, set }: { id: string; saved: Own; now: string[]; set: (v: string[]) => void }) {
  const q = useLoad(() => api<Counted>(`/business/campaigns/${id}/web`).catch(() => null), [id]); const n = (q.data?.slots ?? []).reduce((a, s) => ({ v: a.v + s.impressions, t: a.t + s.clicks }), { v: 0, t: 0 });
  return <fieldset className="field"><legend className="field__label">Also on the LoopVib website</legend>
    <div className="row">{webPlaces(saved.webOpen).map(([k, name]) => <label key={k} className="check"><input type="checkbox" checked={now.includes(k)} onChange={e => set(e.target.checked ? [...now, k] : now.filter(x => x !== k))} /> {name}</label>)}</div>
    <span className="field__hint">Marked Sponsored, with your business name. Views and taps there are counted and cost nothing.{n.v ? ` So far ${n.v.toLocaleString('en-IN')} ${n.v === 1 ? 'view' : 'views'}, ${n.t.toLocaleString('en-IN')} ${n.t === 1 ? 'tap' : 'taps'}.` : ''}</span>
    {saved.webFits === false ? <p className="notice" role="status">This ad is for some people or places only. The website does not know who is reading, so the ad is not shown there. To show it, aim it at everybody.</p> : null}</fieldset>;
}
function RulesForm1({ id, saved, done }: { id: string; saved: Own; done: (v: Own) => void }) {
  const [f, setF] = useState<RulesForm>(() => toForm(saved as Rules)); const a = useAction(); const on = saved.on, bad = rulesProblem(f); const [said, setSaid] = useState(false);
  const put = (v: Partial<RulesForm>) => { setF({ ...f, ...v }); setSaid(false); };
  return <form className="card" onSubmit={e => { e.preventDefault(); if (!bad) a.run(async () => { done(await api<Own>(`/business/campaigns/${id}/next`, { method: 'PUT', body: rulesBody(saved, f) })); setSaid(true); }); }}>
    <h2>Rules that act by themselves</h2><p className="muted small">The ad rests when a rule says so. No rule ever spends more than your budget.</p>{saved.resting ? <p className="notice" role="status">{saved.resting === 'costGuard' ? 'The ad is resting: one click costs more than you allowed. Change the words or the picture, or allow more.' : 'The ad is resting until midnight: today’s part of the budget is used.'}</p> : null}
    <div className="grid2">
      {on.budgetGuard ? <><Field label="Most of the budget in one day (%)" hint="Empty: no such rule"><input inputMode="numeric" value={f.guardPct} maxLength={3} onChange={e => put({ guardPct: e.target.value.replace(/\D/g, '') })} /></Field>
        <Field label="Stop when one click costs more than (₹)" hint="Looked at once five such clicks could have been paid"><input inputMode="decimal" value={f.stopCpc} maxLength={8} onChange={e => put({ stopCpc: e.target.value.replace(/[^\d.]/g, '') })} /></Field></> : null}
      {on.pincodeAds ? <Field label="Only these PIN codes" hint="Separate with commas. Empty: everywhere you chose"><textarea rows={2} value={f.pincodes} onChange={e => put({ pincodes: e.target.value })} /></Field> : null}
      {on.districtAds ? <Field label="Only these districts" hint="Separate with commas"><textarea rows={2} value={f.districts} onChange={e => put({ districts: e.target.value })} /></Field> : null}
    </div>
    {on.salaryWeek ? <label className="check"><input type="checkbox" checked={f.salaryWeek} onChange={e => put({ salaryWeek: e.target.checked })} /> Show it more in the first week of the month</label> : null}
    {on.festivalBooster ? <label className="check"><input type="checkbox" checked={f.festivalBoost} onChange={e => put({ festivalBoost: e.target.checked })} /> Show it more on festival days</label> : null}
    {webPlaces(saved.webOpen).length ? <OnWebsite id={id} saved={saved} now={f.webSlots} set={webSlots => put({ webSlots })} /> : null}
    <FormError err={bad ?? a.err} /><div className="row"><button className="btn btn--primary" disabled={a.busy || !!bad}>{a.busy ? 'Saving…' : 'Save rules'}</button>{said ? <span role="status" className="small">Saved</span> : null}</div>
  </form>;
}
