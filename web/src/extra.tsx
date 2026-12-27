/* ADS-WEB-2 (vlq #300, vibeloop1) — the parts of the owner's §5 screen list that #409 didn't have yet:
   account switching + organisation workspace, organic composer, ZoneLock + extra targeting editors, installs,
   cross-campaign analytics with exports, full-screen preview (mobile + desktop), and the separate Hush business landing.
   Every server call that belongs to a not-yet-merged PR treats 404/405 as "not available on this server" and hides
   the feature instead of showing a dead button. Hush never carries ads: the Hush landing only links to Hush's own
   non-ad business tools in the web app. */
import { DailyTrend } from './pages';
import { useKept } from './kept';
import { Departments, MemberDepartment } from './departments';
import { MemberRole } from './portal';
import { delivered, hiddenNote } from './dashboard';
import { Icon } from './icons';
import { clampKm, inIndia, placeTargets, radiusOn } from './placeTargets';
import { AreaMap } from './areaMap';
import { loadOptions, PeoplePick, TimesPick } from './shop';
import { audienceText, type Audience } from './audience';
import { anyone, nextKm, noTimes, peopleOf, peopleOut, type People, shows, timesOf, timesOut, type Times } from './shopModel';
import type { MapBg } from './mapMath';
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { api, ApiError, download, getRefresh, getToken, mediaSrc, num, rupees, saveBlob, setToken, toCsv, WEB_APP_URL, type Campaign, type Report } from './api';
import { Empty, ErrorBox, Field, FormError, Gate, Loading, Stat, StatesMissing, Status, statusOf, useAction, useLoad } from './ui';

export const missing = (e: unknown) => e instanceof ApiError && (e.status === 404 || e.status === 405);
const optional = <T,>(p: Promise<T>) => p.catch(e => { if (missing(e)) return null; throw e; });

// ---------- 1. accounts on this browser tab + organisation workspace ----------
// Same rule as the token itself: sessionStorage only, closing the tab signs every account out.
const ACC = 'vibeloop.adworks.accounts';
type Acc = { token: string; refresh?: string | null; handle: string; name: string };
export const savedAccounts = (): Acc[] => { try { return JSON.parse(sessionStorage.getItem(ACC) ?? '[]'); } catch { return []; } };
const saveAccounts = (a: Acc[]) => { try { sessionStorage.setItem(ACC, JSON.stringify(a.slice(0, 5))); } catch { /* blocked */ } };

/** Remember the account that is signed in now (called once the workspace knows who it is). */
export function rememberCurrent(handle: string, name: string) {
  const t = getToken(); if (!t) return;
  saveAccounts([{ token: t, refresh: getRefresh(), handle, name }, ...savedAccounts().filter(a => a.handle !== handle)]);
}
// A silent refresh rotates the pair: the saved copy follows, so switching back doesn't offer a used refresh token.
addEventListener('vl-token-rotated', e => { const { was, now, refresh } = (e as CustomEvent<{ was: string; now: string; refresh: string | null }>).detail;
  saveAccounts(savedAccounts().map(a => a.token === was ? { ...a, token: now, refresh } : a)); });
export function forgetCurrent() { const t = getToken(); saveAccounts(savedAccounts().filter(a => a.token !== t)); }

export function AccountSwitcher({ current }: { current: string }) {
  const [open, setOpen] = useState(false);
  const others = savedAccounts().filter(a => a.handle !== current);
  return (
    <div data-mscreen="AccountSwitcher" className="switcher">
      <button className="btn btn--link" aria-expanded={open} onClick={() => setOpen(!open)}>Switch business <Icon name="chevronDown" size={14} /></button>
      {open && <div className="card switcher__menu" role="menu">
        {others.map(a => <button key={a.handle} role="menuitem" className="btn btn--block" onClick={() => setToken(a.token, a.refresh ?? null)}>{a.name} <span className="muted">{a.handle}</span></button>)}
        {!others.length && <p className="muted small">Only this account is signed in on this tab.</p>}
        <button role="menuitem" className="btn btn--link" onClick={() => setToken(null)}>+ Sign in to another business account</button>
      </div>}
    </div>
  );
}

type Org = { orgId: string; name: string; businessStatus: string; myRole: string; seats: number; seatsUsed: number; departments?: string[];
  members: { userId: string; handle: string | null; name: string | null; role: string; department: string | null }[];
  invites: { handle?: string; role?: string }[]; verification: Record<string, unknown> };

export function OrgPage() {
  const q = useLoad(() => optional(api<Org>('/org')), []);
  const [handle, setHandle] = useState(''); const [role, setRole] = useState('member'); const a = useAction();
  if (q.loading) return <Loading />;
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (!q.data) return <section data-mscreen="OrgPage" className="page"><h1>Team</h1><Empty title="No team workspace">Your business works as a single owner account.</Empty></section>;
  const o = q.data; const canManage = ['owner', 'admin'].includes(o.myRole);
  const invite = (e: FormEvent) => { e.preventDefault(); a.run(async () => { await api('/org/members', { method: 'POST', body: { handle: handle.trim(), role } }); setHandle(''); q.reload(); }); };
  return (
    <section data-mscreen="OrgPage" className="page">
      <h1>Team · {o.name}</h1>
      <div className="stats"><Stat label="Your role" value={o.myRole} /><Stat label="Seats" value={`${o.seatsUsed} / ${o.seats}`} /><Stat label="Business" value={<Status s={o.businessStatus} />} /></div>
      <div className="card"><h2>Members</h2>
        <div className="table-wrap"><table className="table"><thead><tr><th>Name</th><th>Role</th><th>Department</th></tr></thead>
          <tbody>{o.members.map(m => <tr key={m.userId}><td>{m.name ?? '—'} <span className="muted">{m.handle}</span></td><td><MemberRole mine={o.myRole} m={m} done={q.reload} /></td><td><MemberDepartment mine={o.myRole} m={m} list={o.departments ?? []} done={q.reload} /></td></tr>)}</tbody></table></div>
        {o.invites.length ? <p className="muted small">{o.invites.length === 1 ? '1 invitation is' : `${o.invites.length} invitations are`} waiting for an answer.</p> : null}
      </div>
      {canManage && <Departments list={o.departments ?? []} done={q.reload} />}
      {canManage && <form className="card" onSubmit={invite}><h2>Invite someone</h2>
        <div className="grid2"><Field label="Their @handle"><input value={handle} onChange={e => setHandle(e.target.value)} required minLength={2} /></Field>
          <Field label="Role"><select value={role} onChange={e => setRole(e.target.value)}><option value="admin">Admin</option><option value="member">Member</option><option value="viewer">Viewer</option></select></Field></div>
        <FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy || o.seatsUsed >= o.seats}>{o.seatsUsed >= o.seats ? 'No free seats' : 'Send invite'}</button>
        <p className="muted small">They accept in the LoopVib app. Each person signs in with their own account; nobody shares a password.</p>
      </form>}
    </section>
  );
}

// ---------- 2. organic composer: an ordinary Glow post from the business, which a campaign can then promote ----------
export function Compose() {
  const [text, setText] = useState(''); const a = useAction(); const [done, setDone] = useState<{ id: string } | null>(null);
  const [kept, sent] = useKept('post', { text }, d => setText(d.text));
  const post = (e: FormEvent) => { e.preventDefault(); a.run(async () => { setDone(await api<{ id: string }>('/posts', { method: 'POST', body: { kind: 'thought', text: text.trim(), audience: 'public' } })); sent(); setText(''); }); };
  return (
    <section data-mscreen="Compose" className="page narrow">
      <h1>Post to Glow</h1>
      <p className="muted">An ordinary, free post on your business profile. It isn't an ad and isn't labelled Sponsored. You can promote it later as a sponsored post.</p>
      <form className="card" onSubmit={post}>{kept}
        <Field label="Your post *" hint="Up to 2,200 characters. Photos and videos: post them from the Glow app."><textarea rows={6} value={text} onChange={e => setText(e.target.value)} required maxLength={2200} /></Field>
        <FormError err={a.err} />
        <button className="btn btn--primary" disabled={a.busy || !text.trim()}>{a.busy ? 'Posting…' : 'Post now'}</button>
      </form>
      {done && <div className="notice" role="status">Posted. Post ID <code>{done.id}</code>. <a href={`#/campaigns/new?post=${done.id}`}>Promote this post</a> · <a href={`${WEB_APP_URL}?space=glow`}>See it in Glow</a></div>}
    </section>
  );
}

// ---------- 3. ZoneLock + extra targeting (fields the server validates in #309 / #384) ----------
export type ExtraTargeting = { states: string; pins: string; excludeStates: string; excludePins: string; strict: boolean;
  langs: string; cities: string; appMin: string; appMax: string; days: string[]; from: string; to: string;
  radius: { lat: number; lng: number; km: number; minKm?: number; label: string } | null;
  polygon: { points: [number, number][]; label: string } | null; times: Times; people: People;
  /** ads_reach (each OFF): a customer list, similar people or retargeting, and places the ad must avoid */ reach?: Record<string, unknown> | null; avoid?: string[]; avoidTopics?: string };
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
export const emptyExtra = (t?: Record<string, unknown>): ExtraTargeting => {
  const z = (t?.zone ?? {}) as Record<string, unknown>; const h = (t?.hours ?? {}) as Record<string, unknown>; const v = (t?.appVersion ?? {}) as Record<string, string>;
  const j = (x: unknown) => Array.isArray(x) ? x.join(', ') : '';
  return { states: j(z.states), pins: j(z.pins), excludeStates: j(z.excludeStates), excludePins: j(z.excludePins), strict: z.strict !== false,
    langs: j(t?.langs), cities: j(t?.cities), appMin: v.min ?? '', appMax: v.max ?? '', days: (h.days as string[]) ?? [], from: String(h.from ?? ''), to: String(h.to ?? ''),
    radius: (t?.radius as ExtraTargeting['radius']) ?? null, polygon: (t?.polygon as ExtraTargeting['polygon']) ?? null, times: timesOf(t?.slots), people: peopleOf(t),
    reach: (t?.reach as Record<string, unknown>) ?? null, avoid: ((t?.safety as { places?: string[] })?.places) ?? [], avoidTopics: (((t?.safety as { topics?: string[] })?.topics) ?? []).join(', ') };
};
/** Only the keys the advertiser actually filled in, so an empty editor never narrows a campaign. */
export function extraToTargeting(x: ExtraTargeting): Record<string, unknown> {
  const l = (s: string) => s.split(',').map(t => t.trim()).filter(Boolean); const out: Record<string, unknown> = {};
  const zone = { states: l(x.states).map(s => s.toUpperCase()), pins: l(x.pins), excludeStates: l(x.excludeStates).map(s => s.toUpperCase()), excludePins: l(x.excludePins), strict: x.strict };
  if (zone.states.length || zone.pins.length || zone.excludeStates.length || zone.excludePins.length) out.zone = zone;
  if (l(x.langs).length) out.langs = l(x.langs).map(s => s.toLowerCase());
  if (l(x.cities).length) out.cities = l(x.cities);
  if (x.appMin || x.appMax) out.appVersion = { ...(x.appMin ? { min: x.appMin } : {}), ...(x.appMax ? { max: x.appMax } : {}) };
  if (x.radius) out.radius = x.radius;
  if (x.polygon) out.polygon = x.polygon;
  Object.assign(out, peopleOut(x.people ?? anyone));
  const times = timesOut(x.times ?? noTimes); if (times) out.slots = times;      // ?? : a form kept in this browser before times existed
  if (x.reach) out.reach = x.reach;
  const topics = (x.avoidTopics ?? '').split(',').map(v => v.trim()).filter(Boolean);
  if (x.avoid?.length || topics.length) out.safety = { places: x.avoid ?? [], topics };
  if (x.from && x.to && !times) out.hours = { ...(x.days.length ? { days: x.days } : {}), from: x.from, to: x.to };
  return out;
}
export function TargetingExtra({ x, set, radius }: { x: ExtraTargeting; set: (x: ExtraTargeting) => void; radius?: { enabled?: boolean; minKm?: number; maxKm?: number; map?: MapBg | null } }) {
  const on = radiusOn(radius); const shop = useLoad(loadOptions, []), times = shows(shop.data, 'slots');
  const f = <K extends keyof ExtraTargeting>(k: K, v: ExtraTargeting[K]) => set({ ...x, [k]: v });
  return (
    <details data-mscreen="TargetingExtra" className="card card--flat">
      <summary><b>Location, language, app version and hours</b> <span className="muted small">(optional — leave empty to skip)</span></summary>
      <LocationPanel x={x} set={set} radiusOn={on} km={[radius?.minKm ?? 1, radius?.maxKm ?? 100]} />
      <ReachPanel x={x} set={set} />
      {on && !x.polygon && !x.people?.areas.length && <RadiusPicker r={x.radius} set={r => f('radius', r)} minKm={radius?.minKm ?? 1} maxKm={radius?.maxKm ?? 100} bg={radius?.map} />}
      {on && !x.radius && !x.people?.areas.length && <PolygonPicker g={x.polygon} set={g => f('polygon', g)} bg={radius?.map} />}
      {!on && (x.radius || x.polygon) ? <p className="notice" role="status">This campaign uses an area around a place, which LoopVib has turned off. Saving needs it removed. <button type="button" className="btn btn--link" onClick={() => set({ ...x, radius: null, polygon: null })}>Remove the area</button></p> : null}
      <label className="check"><input type="checkbox" checked={x.strict} onChange={e => f('strict', e.target.checked)} /> Strict: never show the ad to people whose location isn't known</label>
      <div className="grid2">
        <Field label="Languages" hint={shows(shop.data, 'readLang') ? 'Codes like ta, hi, en: the app language, or one they said they read' : 'App language. Codes like ta, hi, en'}><input value={x.langs} onChange={e => f('langs', e.target.value)} /></Field>
        <Field label="Cities" hint="The city people chose themselves"><input value={x.cities} onChange={e => f('cities', e.target.value)} /></Field>
        <Field label="App version from"><input value={x.appMin} onChange={e => f('appMin', e.target.value)} placeholder="e.g. 2.4" /></Field>
        <Field label="App version up to"><input value={x.appMax} onChange={e => f('appMax', e.target.value)} /></Field>
      </div>
      {shop.data ? <PeoplePick o={shop.data} p={x.people ?? anyone} set={p => f('people', p)} bg={radius?.map} place={!!(x.radius || x.polygon)} /> : null}
      {times ? <TimesPick o={shop.data!} t={x.times ?? noTimes} set={t => set({ ...x, times: t, ...(timesOut(t) ? { from: '', to: '', days: [] } : {}) })} /> : timesOut(x.times ?? noTimes) ? <p className="notice" role="status">This campaign has chosen times, which LoopVib has turned off. <button type="button" className="btn btn--link" onClick={() => f('times', noTimes)}>Remove the times</button></p> : null}
      {times && !(x.from && x.to) ? null : <fieldset className="field"><legend className="field__label">Delivery hours (India time)</legend>
        <div className="row">{DAYS.map(d => <label key={d} className="check"><input type="checkbox" checked={x.days.includes(d)} onChange={e => f('days', e.target.checked ? [...x.days, d] : x.days.filter(y => y !== d))} /> {d}</label>)}</div>
        <div className="grid2"><Field label="From"><input type="time" value={x.from} onChange={e => f('from', e.target.value)} /></Field><Field label="To"><input type="time" value={x.to} onChange={e => f('to', e.target.value)} /></Field></div>
      </fieldset>}
      <p className="muted small">People we know too little about never match a narrowed campaign.</p>
    </details>
  );
}

// ---------- 4. installs ----------
type Funnel = { impressions: number | null; storeVisits: number | null; installs: number | null; firstOpens: number | null; rejected?: Record<string, number>; label?: string };
export function Installs() {
  const q = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  return (
    <section data-mscreen="Installs" className="page">
      <h1>App installs</h1>
      <p className="muted">Store visits are counted by LoopVib. Installs and first opens are counted only when your app reports them back; reinstalls and implausibly fast installs are rejected. Targets are estimates, never guaranteed.</p>
      <Gate q={q}>{list => { const apps = list.filter(c => c.objective === 'app_installs');
        return apps.length ? <div className="stack">{apps.map(c => <InstallRow key={c.id} c={c} />)}</div>
          : <Empty title="No app-install campaigns yet"><a className="btn btn--primary" href="#/campaigns/new?objective=app_installs">Create one</a></Empty>; }}</Gate>
    </section>
  );
}
function InstallRow({ c }: { c: Campaign }) {
  const r = useLoad(() => api<Report & { appInstalls?: Funnel }>(`/business/campaigns/${c.id}/report`), [c.id]);
  return (
    <div className="card"><div className="row"><h2 className="grow"><a href={`#/campaigns/${c.id}`}>{c.name}</a></h2><Status s={statusOf(c)} /></div>
      <Gate q={r}>{d => { const f = d.appInstalls;      // null in it: hidden, too few people (a dash, never 0)
        return <div className="stats"><Stat label="Impressions" value={num(f ? f.impressions : d.impressions)} /><Stat label="Store visits" value={num(f?.storeVisits)} />
          <Stat label="Installs" value={num(f?.installs)} /><Stat label="First opens" value={num(f?.firstOpens)} /><Stat label="Spent" value={rupees(d.spent)} /></div>; }}</Gate>
    </div>
  );
}

// ---------- 5. analytics across all campaigns ----------
export function Analytics() {
  const q = useLoad(() => api<Campaign[]>('/business/campaigns'), []); const [err, setErr] = useState<string | null>(null);
  return (
    <section data-mscreen="Analytics" className="page">
      <h1>Reports</h1>
      <Gate q={q}>{list => {
        const live = list.filter(c => c.status !== 'draft');
        const t = live.reduce((a, c) => ({ spent: a.spent + c.spent, budget: a.budget + c.budget }), { spent: 0, budget: 0 }), seen = delivered(live);
        const rows = live.map(c => ({ id: c.id, name: c.name, status: c.status, objective: c.objective, impressions: c.impressions, clicks: c.clicks,
          ctr: c.ctr == null ? '' : (c.ctr * 100).toFixed(2) + '%', spent_inr: (c.spent / 100).toFixed(2), budget_inr: (c.budget / 100).toFixed(2), placements: c.placements.join(' ') }));
        return <>
          <div className="stats"><Stat label="Impressions" value={num(seen.impressions)} note={hiddenNote(seen.hidden) || undefined} /><Stat label="Clicks" value={num(seen.clicks)} /><Stat label="Click rate" value={seen.ctr ?? '—'} />
            <Stat label="Spent" value={rupees(t.spent)} note={`of ${rupees(t.budget)} budgeted`} /></div>
          <DailyTrend cs={live} full />
          <div className="row"><button className="btn" disabled={!rows.length} onClick={() => saveBlob(new Blob([toCsv(rows)], { type: 'text/csv' }), 'campaigns.csv')}>Export all campaigns (CSV)</button></div>
          <FormError err={err} />
          {rows.length ? <div className="table-wrap"><table><thead><tr><th>Campaign</th><th>Status</th><th>Impressions</th><th>Clicks</th><th>Click rate</th><th>Spent</th><th></th></tr></thead>
            <tbody>{live.map((c, i) => <tr key={c.id}><td><a href={`#/campaigns/${c.id}`}>{c.name}</a></td><td><Status s={statusOf(c)} /></td><td>{num(c.impressions)}</td><td>{num(c.clicks)}</td><td>{rows[i].ctr || '—'}</td><td>{rupees(c.spent)}</td>
              <td><button className="btn btn--link" onClick={() => download(`/business/campaigns/${c.id}/report.csv`, `${c.name}.csv`).catch(e => setErr(e.message))}>Full report</button></td></tr>)}</tbody></table></div>
            : <Empty title="No running or finished campaigns yet">Numbers appear once a campaign has been submitted.</Empty>}
          <p className="muted small">Numbers count valid, deduplicated delivery only. Reach is an estimate.</p>
        </>; }}</Gate>
    </section>
  );
}

// ---------- 6. full-screen preview: how the ad looks in each Glow placement, phone and desktop ----------
export function Preview({ id }: { id: string }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);   // the campaign is read through its report (no single-campaign GET)
  const [wide, setWide] = useState(false);
  return (
    <section data-mscreen="Preview" className="page">
      <div className="row"><h1 className="grow">Preview</h1><button className="btn" onClick={() => setWide(!wide)}>{wide ? 'Phone view' : 'Desktop view'}</button><a className="btn btn--link" href={`#/campaigns/${id}`}>Back</a></div>
      <Gate q={q}>{c => { const cr = c.creative as Record<string, unknown>; const img = mediaSrc(((cr.media as { url?: string }[] | undefined)?.[0]?.url) ?? (cr.image as string | undefined));
        const card = (where: string): ReactNode => (
          <figure key={where} className={`preview preview--${where} ${wide ? 'preview--wide' : ''}`} aria-label={`${where} preview`}>
            <figcaption className="muted small">{where}</figcaption>
            <div className="preview__frame">
              <p className="preview__label">Sponsored · {String(cr.brand ?? c.name)}</p>
              {img ? <img src={img} alt="" /> : <div className="preview__blank">Your image or video</div>}
              <p>{String(cr.title ?? cr.body ?? c.name)}</p>
              {cr.cta ? <span className="btn btn--primary btn--sm">{String(cr.cta)}</span> : null}
            </div>
          </figure>);
        return <div className="previews">{(c.placements.length ? c.placements : ['feed']).map(card)}</div>; }}</Gate>
      <p className="muted small">Every ad shows the Sponsored label with "Why am I seeing this?", and people can hide or report it. Ads never appear in Hush.</p>
    </section>
  );
}

// ---------- 7. Hush business landing (owner decision 28 Nov: Hush ads allowed, every placement admin-controlled) ----------
// The same workspace serves both sides. Hush ad placements show only when LoopVib has switched them on, and never inside
// a conversation, call, Vault, payment, security or support screen; Hush ads never use message content or contacts.
export function HushLanding() {
  const app = (s: string) => `${WEB_APP_URL}?space=hush&s=${s}`;
  const pol = useLoad(() => optional(api<{ placements?: string[] }>('/business/account').then(a => (a as { policy?: { placements?: string[] } }).policy ?? {})), []);
  const hushOn = (pol.data?.placements ?? []).some(p => p.startsWith('hush'));
  return (
    <main className="auth auth--hush" id="main">
      <div data-mscreen="HushLanding" className="card auth__card">
        <p className="brand">Hush <b>for business</b></p>
        <h1>Reach people on Hush, respectfully</h1>
        <p>Hush is LoopVib's private side.{hushOn && <> Sponsored posts can appear in a few Hush places, such as the chat list, between Moods and in Channels, <b>only where LoopVib has switched them on</b>.</>} Ads never appear inside a conversation or a call, and they never use what people write, who they talk to, or their contacts.</p>
        <ul className="list">
          {hushOn && <li><a href="#/campaigns/new">Create a campaign</a> and choose Hush placements in the placement step.</li>}
          <li><a href={app('Channels')}>Broadcast channels</a>: people subscribe to your updates and can leave any time.</li>
          <li><a href={app('Chats')}>Message requests</a>: customers start the chat; you reply from your business account.</li>
        </ul>
        <p className="muted small">Every ad is labelled Sponsored with your business name, and people can hide or report it. Ads go to adults only. <a href="#/">Open Ads Manager</a></p>
      </div>
    </main>
  );
}

/** Vibe Reach §10 text zone helper (no map key): pick a state from the India list, or look up a PIN to confirm its
 *  district + state before adding it. Uses the existing /geo API; adds to the same include/exclude fields above. */
/** Owner 28 Nov: "set location and radius". A centre point (search or this device) + km. People only see it when their
 *  app shares a coarse (~1 km) location for that request; the point is never stored for them. Admin sets the km range or turns it off. */
const counted = new Map<string, string>();      // a size looked at before isn't counted again (the server allows ten counts in ten minutes)
export function RadiusPicker({ r, set, minKm, maxKm, bg, simple = false, start = 10 }: { simple?: boolean; start?: number; bg?: MapBg | null; r: ExtraTargeting['radius']; set: (r: ExtraTargeting['radius']) => void; minKm: number; maxKm: number }) {
  const [q, setQ] = useState(''); const [hits, setHits] = useState<{ name: string; address: string; lat: number; lng: number }[]>([]); const [err, setErr] = useState('');
  const search = () => { setErr(''); api<{ items: { name: string; address: string; lat: number; lng: number }[] }>(`/places/search?q=${encodeURIComponent(q.trim())}`)
    .then(d => { setHits(d.items.slice(0, 6)); if (!d.items.length) setErr('No places found'); }).catch(e => setErr((e as Error).message)); };
  const [unit, setUnit] = useState<'km' | 'mi'>('km'); const show = (km: number) => unit === 'km' ? `${km} km` : `${Math.round(km / 1.609)} mi`;
  const shop = useLoad(loadOptions, []), sized = shows(shop.data, 'circle');      // adsCircle, OFF: minus and plus, pulling the edge, live count
  const resize = (km: number) => { if (r && km !== r.km) set({ ...r, km, minKm: Math.min(r.minKm ?? 0, Math.max(0, km - 1)) }); };
  /** A point clicked on the map gets a name from VibeMap, never its numbers. */
  const at = useRef(''), now = useRef(r); now.current = r; const pickPoint = (lat: number, lng: number) => { const base = { lat, lng, km: clampKm(r?.km ?? start, minKm, maxKm), minKm: r?.minKm }; at.current = `${lat},${lng}`; set({ ...base, label: 'Place on the map' });
    api<{ name: string }>(`/travel/at?lat=${lat}&lng=${lng}`).catch(() => api<{ name: string }>(`/places/reverse?lat=${lat}&lng=${lng}`)).then(x => { if (x.name && at.current === `${lat},${lng}`) set({ ...(now.current ?? base), label: x.name.slice(0, 80) }); }).catch(() => {}); };
  const [people, setPeople] = useState<string | null>(null); const spot = r && sized ? JSON.stringify({ lat: r.lat, lng: r.lng, km: r.km, minKm: r.minKm ?? 0 }) : '';
  useEffect(() => { if (!spot) return; const seen = counted.get(spot); if (seen) return setPeople(seen); let live = true; setPeople(null); const id = setTimeout(() => api<{ audience?: Audience }>('/business/campaigns/estimate', { method: 'POST', body: { targeting: { countries: ['IN'], radius: JSON.parse(spot) } } }).then(x => { const t = audienceText(x.audience) ?? ''; if (t) counted.set(spot, t); if (live) setPeople(t); }, () => { if (live) setPeople(''); }), 1500); return () => { live = false; clearTimeout(id); }; }, [spot]);
  const here = () => navigator.geolocation?.getCurrentPosition(p => set({ lat: +p.coords.latitude.toFixed(4), lng: +p.coords.longitude.toFixed(4), km: clampKm(r?.km ?? start, minKm, maxKm), label: 'Around my location' }), () => setErr('Location permission was refused'));
  return (
    <fieldset data-mscreen="RadiusPicker" className="field"><legend className="field__label">{simple ? 'Your place' : 'Area around a place (radius)'}</legend>
      {r ? <p className="small">Within <b>{r.km} km</b> of <b>{r.label || 'the place you chose'}</b> <button type="button" className="btn btn--link" onClick={() => set(null)}>Remove</button></p> : <p className="muted small">{simple ? 'Tap the map, or search for your shop, street or town.' : 'Optional. Leave empty to use states / PIN codes only.'}</p>}
      <div className="row"><input placeholder="Search a place — shop, area, town" value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); if (q.trim().length >= 2) search(); } }} />
        <button type="button" className="btn" disabled={q.trim().length < 2} onClick={search}>Search</button>
        <button type="button" className="btn btn--link" onClick={here}>Use my location</button></div>
      {hits.length > 0 && <ul className="thumbs">{hits.map(h => <li key={`${h.lat},${h.lng}`}><span>{h.name}<span className="muted small"> {h.address}</span></span>
        <button type="button" className="btn btn--link" onClick={() => { set({ lat: +h.lat.toFixed(4), lng: +h.lng.toFixed(4), km: clampKm(r?.km ?? start, minKm, maxKm), label: h.name.slice(0, 80) }); setHits([]); }}>Use</button></li>)}</ul>}
      <AreaMap bg={bg} mode="radius" radius={r} corners={[]} onPick={pickPoint} pull={sized ? { minKm, maxKm, onKm: resize } : undefined} />
      {r && sized ? <><div className="circlesize" role="group" aria-label="Size of the circle"><button type="button" className="btn" aria-label="Smaller circle" disabled={r.km <= minKm} onClick={() => resize(nextKm(r.km, false, { minKm, maxKm }))}>−</button><strong aria-live="polite">{r.km} km</strong><button type="button" className="btn" aria-label="Wider circle" disabled={r.km >= maxKm} onClick={() => resize(nextKm(r.km, true, { minKm, maxKm }))}>+</button><span className="muted small">{minKm} to {maxKm} km</span></div>
        <p className="small" role="status">{people === null ? 'Counting people…' : people || 'The count will be back in a few minutes.'}</p></> : null}
      {r && !simple && <div className="row"><label className="check"><input type="radio" checked={unit === 'km'} onChange={() => setUnit('km')} /> km</label><label className="check"><input type="radio" checked={unit === 'mi'} onChange={() => setUnit('mi')} /> miles</label></div>}
      {r && <Field label={`Radius: ${show(r.km)}`}><div className="row"><input type="range" min={minKm} max={maxKm} step={1} value={r.km} onChange={e => set({ ...r, km: +e.target.value, minKm: Math.min(r.minKm ?? 0, +e.target.value - 1) })} />
        <input type="number" min={unit === 'km' ? minKm : Math.ceil(minKm / 1.609)} max={unit === 'km' ? maxKm : Math.floor(maxKm / 1.609)} step={1} style={{ width: 80 }} aria-label={`Radius in ${unit}`} value={unit === 'km' ? r.km : Math.round(r.km / 1.609)} onChange={e => { const km = Math.max(minKm, Math.min(maxKm, Math.round(unit === 'km' ? +e.target.value : +e.target.value * 1.609))); set({ ...r, km, minKm: Math.min(r.minKm ?? 0, km - 1) }); }} /></div></Field>}
      {r && !simple && <Field label={`Skip the centre: ${show(r.minKm ?? 0)}`} hint="A ring — e.g. 10–50 km reaches nearby towns but not the city itself. 0 = whole circle."><input type="range" min={0} max={Math.max(0, r.km - 1)} step={1} value={r.minKm ?? 0} onChange={e => set({ ...r, minKm: +e.target.value })} /></Field>}
      {err && <p className="muted small" role="status">{err}</p>}
    </fieldset>
  );
}

/** Enterprise Ads §07: a drawn area as corner points (3–50), India only. People are matched on their coarse ~1 km point. */
function PolygonPicker({ g, set, bg }: { bg?: MapBg | null; g: ExtraTargeting['polygon']; set: (g: ExtraTargeting['polygon']) => void }) {
  const [txt, setTxt] = useState(g ? g.points.map(p => p.join(', ')).join('\n') : ''); const [label, setLabel] = useState(g?.label ?? ''); const [err, setErr] = useState('');
  const apply = () => { const pts = txt.split('\n').map(l => l.split(',').map(v => parseFloat(v.trim()))).filter(p => p.length === 2 && p.every(Number.isFinite)) as [number, number][];
    if (pts.length < 3 || pts.length > 50) return setErr('Add 3–50 corner points, one "lat, lng" per line');
    if (!pts.every(([a, b]) => inIndia(a, b))) return setErr('Every corner must be in India (latitude first, then longitude)'); setErr(''); set({ points: pts, label }); };
  return (
    <details data-mscreen="PolygonPicker" className="field" open={!!g}><summary className="field__label">Or a map area (corner points)</summary>
      {g && <p className="small">Area <b>{g.label || 'unnamed'}</b> with {g.points.length} corners <button type="button" className="btn btn--link" onClick={() => { set(null); setTxt(''); }}>Remove</button></p>}
      <Field label="Name (optional)"><input value={label} onChange={e => setLabel(e.target.value)} maxLength={80} /></Field>
      <Field label="Corners — one “lat, lng” per line" hint="Copy points from any map app, in order around the area."><textarea rows={4} value={txt} onChange={e => setTxt(e.target.value)} placeholder={'11.05, 76.90\n11.05, 77.05\n10.95, 77.05\n10.95, 76.90'} /></Field>
      <AreaMap bg={bg} mode="polygon" radius={null} corners={txt.split('\n').map(l => l.split(',').map(v => parseFloat(v.trim()))).filter(p => p.length === 2 && p.every(Number.isFinite)) as [number, number][]}
        onPick={(lat, lng) => setTxt(t => (t.trim() ? t.trim() + '\n' : '') + `${lat}, ${lng}`)} />
      <button type="button" className="btn" onClick={apply}>Use this area</button>{err && <p className="muted small" role="status">{err}</p>}
    </details>
  );
}

/** One search box for states, PIN codes and places (owner 28 Nov): pick one or several, include or exclude, shown as chips.
 *  Codes still go to the same zone fields (states / pins / excludeStates / excludePins), so nothing changes on the server. */
function LocationPanel({ x, set, radiusOn: rOn, km: [kMin, kMax] }: { x: ExtraTargeting; set: (x: ExtraTargeting) => void; radiusOn: boolean; km: [number, number] }) {
  const st = useLoad(() => api<{ code: string; name: string }[]>('/geo/states'), []);
  const [q, setQ] = useState(''); const [pin, setPin] = useState<{ pin: string; district: string | null; state: { name: string } | null } | null>(null);
  const [places, setPlaces] = useState<{ name: string; address: string; lat: number; lng: number }[]>([]); const [multi, setMulti] = useState(true); const [busy, setBusy] = useState(false);
  const l = (v: string) => v.split(',').map(t => t.trim()).filter(Boolean);
  const name = (code: string) => st.data?.find(s => s.code === code)?.name ?? code;
  const add = (k: 'states' | 'pins' | 'excludeStates' | 'excludePins', v: string) => {
    const cur = multi ? l(x[k]) : []; if (cur.includes(v)) return;
    const base = multi ? x : { ...x, states: '', pins: '', excludeStates: k.startsWith('exclude') ? x.excludeStates : '', excludePins: k.startsWith('exclude') ? x.excludePins : '' };
    set({ ...base, [k]: [...cur, v].join(', ') }); search('');
  };
  const drop = (k: 'states' | 'pins' | 'excludeStates' | 'excludePins', v: string) => set({ ...x, [k]: l(x[k]).filter(y => y !== v).join(', ') });
  // One question a moment after the last letter; an older answer never replaces a newer one; nothing found and no answer are said.
  const turn = useRef(0), later = useRef(0); const [said, setSaid] = useState<'' | 'none' | 'failed'>(''); useEffect(() => () => { turn.current = -1; window.clearTimeout(later.current); }, []);
  const search = (v: string) => {
    setQ(v); setPin(null); setPlaces([]); setSaid(''); setBusy(false); window.clearTimeout(later.current); const n = ++turn.current, mine = () => n === turn.current, t = v.trim();
    const isPin = /^[1-9]\d{5}$/.test(t); if (!isPin && (t.length < 3 || /^\d+$/.test(t))) return; setBusy(true);
    later.current = window.setTimeout(() => { (isPin ? api<typeof pin>(`/geo/pin/${t}`).then(r => { if (mine()) setPin(r); })
      : api<{ items: typeof places }>(`/places/search?q=${encodeURIComponent(t)}`).then(d => { if (!mine()) return; setPlaces(d.items.slice(0, 5)); if (!d.items.length) setSaid('none'); }))
      .catch(e => { if (mine()) setSaid((e as { status?: number })?.status === 404 ? 'none' : 'failed'); }).finally(() => { if (mine()) setBusy(false); }); }, isPin ? 0 : 300);
  };
  const stHits = q.trim().length >= 2 ? (st.data ?? []).filter(s => s.name.toLowerCase().includes(q.trim().toLowerCase()) || s.code.toLowerCase() === q.trim().toLowerCase()).slice(0, 6) : [];
  const chips = (k: 'states' | 'pins' | 'excludeStates' | 'excludePins', label: (v: string) => string, cls: string) => l(x[k]).map(v =>
    <span key={k + v} className={`chip ${cls}`}>{label(v)}<button type="button" aria-label={`Remove ${label(v)}`} onClick={() => drop(k, v)}>×</button></span>);
  const any = l(x.states).length + l(x.pins).length + l(x.excludeStates).length + l(x.excludePins).length;
  return (
    <fieldset data-mscreen="LocationPanel" className="field loc">
      <legend className="field__label">Where <span className="muted small">(optional — leave empty for all of India)</span></legend>
      <div className="row"><label className="check"><input type="radio" checked={!multi} onChange={() => setMulti(false)} /> One place</label><label className="check"><input type="radio" checked={multi} onChange={() => setMulti(true)} /> Several places</label></div>
      <input className="loc__search" value={q} onChange={e => search(e.target.value)} placeholder="Search a state, city, area or 6-digit PIN code" aria-label="Search location" /><StatesMissing q={st} />
      {(stHits.length > 0 || pin || places.length > 0 || busy || said) && <ul className="loc__hits" role="listbox">
        {stHits.map(s => <li key={s.code}><span><b>{s.name}</b> <span className="muted small">state / UT</span></span><span><button type="button" className="btn btn--sm" onClick={() => add('states', s.code)}>Include</button><button type="button" className="btn btn--link" onClick={() => add('excludeStates', s.code)}>Exclude</button></span></li>)}
        {pin && <li><span><b>{pin.pin}</b> <span className="muted small">{pin.district ?? ''}{pin.state ? `, ${pin.state.name}` : ''}</span></span><span><button type="button" className="btn btn--sm" onClick={() => add('pins', pin.pin)}>Include</button><button type="button" className="btn btn--link" onClick={() => add('excludePins', pin.pin)}>Exclude</button></span></li>}
        {places.map(p => <li key={`${p.lat},${p.lng}`}><span><b>{p.name}</b> <span className="muted small">{p.address}</span></span>{rOn ? <button type="button" className="btn btn--sm" onClick={() => { set({ ...x, polygon: null, radius: { lat: +p.lat.toFixed(4), lng: +p.lng.toFixed(4), km: clampKm(x.radius?.km ?? 10, kMin, kMax), minKm: Math.min(x.radius?.minKm ?? 0, Math.max(0, clampKm(x.radius?.km ?? 10, kMin, kMax) - 1)), label: p.name.slice(0, 80) } }); search(''); }}>Around here</button>
          : (() => { const t = placeTargets(p.address || p.name, st.data ?? []); return <span>{t.state && <button type="button" className="btn btn--sm" onClick={() => add('states', t.state!.code)}>Add {t.state.name}</button>}{t.pin && <button type="button" className="btn btn--sm" onClick={() => add('pins', t.pin!)}>Add PIN {t.pin}</button>}{!t.state && !t.pin && <span className="muted small">no state or PIN in this result</span>}</span>; })()}</li>)}
        {busy && <li className="muted small">Searching…</li>}
        {said === 'none' && !stHits.length && <li className="muted small" role="status">Nothing found for “{q.trim()}”. Try another spelling, a bigger place or the PIN code.</li>}
        {said === 'failed' && <li className="small" role="alert">The search did not answer. <button type="button" className="btn btn--link" onClick={() => search(q)}>Try again</button></li>}
      </ul>}
      {any > 0 && <div className="chips">{chips('states', name, '')}{chips('pins', v => v, '')}{chips('excludeStates', v => `not ${name(v)}`, 'chip--no')}{chips('excludePins', v => `not ${v}`, 'chip--no')}</div>}
      <details className="muted small"><summary>Type codes instead</summary>
        <div className="grid2">
          <Field label="Only these states" hint="Codes like TN, KA"><input value={x.states} onChange={e => set({ ...x, states: e.target.value })} /></Field>
          <Field label="Only these PIN codes"><input value={x.pins} onChange={e => set({ ...x, pins: e.target.value })} inputMode="numeric" /></Field>
          <Field label="Never these states"><input value={x.excludeStates} onChange={e => set({ ...x, excludeStates: e.target.value })} /></Field>
          <Field label="Never these PIN codes"><input value={x.excludePins} onChange={e => set({ ...x, excludePins: e.target.value })} inputMode="numeric" /></Field>
        </div>
      </details>
    </fieldset>
  );
}


/** Owner 19 Dec, each switch OFF: shown only for the parts LoopVib switched on (from /app-config). */
const AVOID: [string, string][] = [['feed', 'Home feed'], ['explore', 'Explore'], ['flicks', 'Short videos'], ['blinks', 'Stories'], ['search', 'Search']];
function ReachPanel({ x, set }: { x: ExtraTargeting; set: (x: ExtraTargeting) => void }) {
  const f = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => c?.features ?? {}).catch(() => ({} as Record<string, unknown>)), []).data ?? {};
  const lists = useLoad(() => f.adsCustomerList || f.adsSimilar ? api<{ lists: { id: string; name: string }[] }>('/business/audience-lists').then(d => d.lists).catch(() => []) : Promise.resolve([]), [f.adsCustomerList, f.adsSimilar]).data ?? [];
  const r = (x.reach ?? {}) as { kind?: string; list?: string; who?: string[]; days?: number };
  const kinds = [['', 'Everyone the other choices allow'], ...(f.adsCustomerList ? [['list', 'My customer list']] : []), ...(f.adsSimilar ? [['similar', 'People similar to my customer list']] : []), ...(f.adsRetarget ? [['retarget', 'People who visited my shop or watched my videos']] : [])];
  if (kinds.length === 1 && !f.adsAvoidPlaces) return null;
  const put = (v: Record<string, unknown> | null) => set({ ...x, reach: v });
  return <fieldset className="card card--flat"><legend>Who sees it, and where never</legend>
    {kinds.length > 1 ? <label className="field"><span>Reach</span><select value={r.kind ?? ''} onChange={e => put(e.target.value ? (e.target.value === 'retarget' ? { kind: 'retarget', who: ['shop', 'video'], days: 30 } : { kind: e.target.value, list: lists[0]?.id ?? '' }) : null)}>
      {kinds.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label> : null}
    {(r.kind === 'list' || r.kind === 'similar') ? <label className="field"><span>Customer list</span><select value={r.list ?? ''} onChange={e => put({ ...r, list: e.target.value })}>{lists.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}</select></label> : null}
    {r.kind === 'retarget' ? <div className="row">{[['shop', 'Shop visitors'], ['video', 'Video watchers']].map(([k, l]) => <label key={k} className="small"><input type="checkbox" checked={(r.who ?? []).includes(k)} onChange={e => put({ ...r, who: e.target.checked ? [...(r.who ?? []), k] : (r.who ?? []).filter(y => y !== k) })} /> {l}</label>)}
      <label className="small">Last <input type="number" min={1} max={90} value={r.days ?? 30} style={{ width: 64 }} onChange={e => put({ ...r, days: Number(e.target.value) })} /> days</label></div> : null}
    {r.kind === 'retarget' || r.kind === 'similar' ? <p className="small muted">Only people who keep personalised ads on. Never in Hush.</p> : null}
    {f.adsAvoidPlaces ? <div className="row"><span className="small">Never show it in:</span>{AVOID.map(([p, l]) => <label key={p} className="small"><input type="checkbox" checked={(x.avoid ?? []).includes(p)} onChange={e => set({ ...x, avoid: e.target.checked ? [...(x.avoid ?? []), p] : (x.avoid ?? []).filter(y => y !== p) })} /> {l}</label>)}</div> : null}
    {f.adsAvoidPlaces ? <label className="field"><span>Never next to posts about (topics, commas)</span><input value={x.avoidTopics ?? ''} onChange={e => set({ ...x, avoidTopics: e.target.value })} placeholder="Food, Travel" /></label> : null}
  </fieldset>;
}
