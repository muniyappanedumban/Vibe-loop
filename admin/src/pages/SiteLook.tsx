/* C/79 Banner, extra menu and footer links, footer note and search details of each website. Empty = the website as it was built.
   GET /admin/site-look, PUT /admin/site-look/{site}. The menu, the legal links and the credit can't be removed here. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { storyRows, storyText } from '../storyRows';
import { noted, SAVED } from '../noted';
import drafts from '../siteDrafts.json';
import { linkProblem, linksReady, siteProblem, type SiteFields } from '../siteParts';
import { builtText, HomeParts, PagesInSearch, SiteQuestions } from './SiteParts';

type L = { text: string; link: string };
/** R160: landing pages staff may hide (backend/app/site_look.py Look.hidePages). */
const LANDING_PAGES: [string, string][] = [['features', 'Features'], ['products', 'Our other apps'], ['creators', 'Creators'], ['business', 'Business'], ['advertisers', 'Advertisers'], ['about', 'About']];
type Look = { banner: { text: string; link: string; until: number | null }; header: L[]; footer: L[]; note: string; title: string; description: string; hideFromSearch: boolean; stores?: { play: string; appStore: string }; hidePages?: string[]; texts?: Record<string, string>; features?: Record<string, { tagline: string; summary: string }>; hideFeatures?: string[]; stepFeatures?: string[]; themes?: Theme[]; theme?: 'system' | Theme } & SiteFields;
type Theme = 'light' | 'dark' | 'glass';
/** The landing website's looks (backend site_look.Look.themes / theme): as built, light and dark, chosen by the visitor's own device. */
const THEMES: [Theme, string][] = [['light', 'Light'], ['dark', 'Dark'], ['glass', 'Glass']];
const PATH = '/admin/site-look';
/** B30: the landing website's own words (backend site_look.COPY_KEYS). Empty = the text the website was built with. */
const BRAND: [string, string, string][] = [['brand.maker', 'Beside the logo', 'A product of DENDO'], ['brand.tagline', 'Tagline (footer)', 'Post loud. Talk quiet. Stay in the loop.']];
export const TEXTS: [string, string][] = [['home.heroTitle', 'Home: main title'], ['home.heroLead', 'Home: first paragraph'], ['home.ecoTitle', 'Home: "inside" title'], ['home.tourTitle', 'Features: screens title'],
  ['home.glowTitle', 'Home: Glow title'], ['home.glowLead', 'Home: Glow text'], ['home.hushTitle', 'Home: Hush title'], ['home.hushLead', 'Home: Hush text'], ['home.loopsTitle', 'Home: Videos title'],
  ['home.loopsLead', 'Home: Videos text'], ['home.hoodsTitle', 'Home: Local groups title'], ['home.hoodsLead', 'Home: Local groups text'], ['home.rajiTitle', 'Home: RAJI title'], ['home.rajiLead', 'Home: RAJI text'], ['home.myDayTitle', 'Home: My Day title'], ['home.myDayLead', 'Home: My Day text'], ['home.whoTitle', 'Home: makers and business title'],
  ['home.safetyTitle', 'Home: safety title'], ['home.howTitle', 'Home: how it works title'], ['home.valuesTitle', 'Home: promises title'], ['home.langTitle', 'Home: language title'],
  ['home.langLead', 'Home: language text'], ['features.title', 'Features page: title'], ['features.lead', 'Features page: text'], ['company.privacyTitle', 'Safety page: title'],
  ['company.aboutTitle', 'About page: title'], ['company.helpTitle', 'Help page: title'],
  ['home.partsTitle', 'Home: main parts title'], ['home.travelTitle', 'Home: Travel guide title'], ['home.travelLead', 'Home: Travel guide text'], ['home.adsTitle', 'Home: Ads Manager title'], ['home.adsLead', 'Home: Ads Manager text'],
  ['home.faqTitle', 'Home: questions title'], ['home.getTitle', 'Home: get the app title'], ['home.getLead', 'Home: get the app text'], ['home.joinTitle', 'Home: last line title'], ['home.joinLead', 'Home: last line text'],
  ['home.ringTitle', 'New look: day ring title'], ['home.ringLead', 'New look: day ring text'], ['home.printTitle', 'New look: name pattern title'], ['home.printLead', 'New look: name pattern text'], ['home.feelTitle', 'New look: feelings title'], ['home.feelLead', 'New look: feelings text'],
  ['features.studioPictureTitle', 'Studio page: picture title'], ['features.studioPictureLead', 'Studio page: picture text'], ['features.studioVideoTitle', 'Studio page: video title'], ['features.studioVideoLead', 'Studio page: video text'], ['features.studioVoiceTitle', 'Studio page: voice title'], ['features.studioVoiceLead', 'Studio page: voice text'], ['features.studioPersonTitle', 'Studio page: 3D person title'], ['features.studioPersonLead', 'Studio page: 3D person text']];
/** The parts the landing website tells about: landing/src/content/features.ts, the same list (a test compares them). true: it follows a switch of the app. */
export const PARTS: [string, string, boolean][] = [['glow', 'Glow', false], ['hush', 'Hush', false], ['blinks', 'Stories', false], ['loops', 'Videos', false], ['raji', 'RAJI', true], ['my-day', 'My Day', true], ['travel', 'Travel guide', true], ['hoods', 'Local groups', false], ['moods', 'Moods', false], ['vibe-studio', 'Create', false], ['festcraft', 'Festcraft', false], ['vault', 'Hideaway', false], ['echo', 'Voice replies', false], ['feed-dial', 'Feed settings', false], ['personas', 'Facets', false], ['wellbeing', 'Wellbeing', false], ['shop', 'Shop', true], ['home-services', 'Home services', true], ['lift', 'Lift', true], ['vibe-map', 'VibeMap', true], ['watch-together', 'Watch together', true], ['games', 'Games', true], ['shared-board', 'Shared board', true], ['colleges', 'Colleges', true], ['pets', 'Pet Corner', true], ['circuit-mode', 'Circuit Mode', true], ['scam-shield', 'Family Scam Shield', true], ['elder-mode', 'Elder Mode', true], ['passport', 'LoopVib Passport', true], ['bills', 'Transactions and bills', true], ['creator-campaigns', 'Creator campaigns', true], ['business-api', 'Business Messaging API', true], ['hangout', 'Hangout', true], ['jobs', 'Jobs', true], ['deliver', 'Deliver with us', true], ['post-planner', 'Post planner', true]];
const NAMES: Record<string, string> = { pages: 'Public profile, post and help pages', landing: 'Public website', webapp: 'User web app', adsPortal: 'Ads Manager website' };
const day = (t: number | null) => (t ? new Date(t + 19_800_000 - 1).toISOString().slice(0, 10) : '');      // the last day it is shown, India time

function Links({ name, rows, max, set }: { name: string; rows: L[]; max: number; set: (r: L[]) => void }) {
  return <div><b>{name}</b>{rows.map((r, i) => <span key={i} className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
    <input aria-label={`${name} ${i + 1}: words`} placeholder="Words" value={r.text} maxLength={30} onChange={e => set(rows.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))} />
    <input aria-label={`${name} ${i + 1}: link`} placeholder="/help or https://…" value={r.link} maxLength={300} onChange={e => set(rows.map((x, j) => (j === i ? { ...x, link: e.target.value } : x)))} />
    <button className="btn sm ghost" aria-label={`Remove ${name} ${i + 1}`} onClick={() => set(rows.filter((_, j) => j !== i))}>Remove</button></span>)}
    <button className="btn sm ghost" disabled={rows.length >= max} onClick={() => set([...rows, { text: '', link: '' }])}>Add a link</button></div>;
}

export function SiteLook() {
  const { Card } = KIT;
  const [all, setAll] = useState<Record<string, Look> | null>(null); const [site, setSite] = useState('pages'); const [v, setV] = useState<Look | null>(null);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setAll(await api<Record<string, Look>>(PATH)); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]); useEffect(() => { setV(all ? all[site] : null); }, [all, site]);
  if (!all || !v) return <Card title="Header, footer and search details"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const up = (x: Partial<Look>) => setV({ ...v, ...x }); const was = all[site]; const ready = { ...v, header: linksReady(v.header), footer: linksReady(v.footer) }; const changed = JSON.stringify(ready) !== JSON.stringify(was); const problem = linkProblem([...v.header, ...v.footer]) ?? (site === 'landing' ? siteProblem(v) : null);
  const save = async () => { setBusy(true); setMsg(null);
    try { const now = await api<Look>(`${PATH}/${site}`, { method: 'PUT', body: { ...ready, was, reason: await noted(`${NAMES[site] ?? site}: header, footer and search details`) } }); setAll({ ...all, [site]: now }); setMsg(`${SAVED} Visitors see it within a minute or so.`); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <><Card title="Header, footer and search details">
    <p className="muted small">Adds to a website; its own menu, the legal links and the credit always stay. Leave a field empty to keep what the website has.</p>
    <label className="small">Website <select value={site} disabled={busy} onChange={e => { setSite(e.target.value); setMsg(null); }}>{Object.keys(all).map(k => <option key={k} value={k}>{NAMES[k] ?? k}</option>)}</select></label>
    <div className="grid" style={{ gap: 12, marginTop: 12 }}>
      <div><b>Banner</b><span className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input aria-label="Banner words" placeholder="Words" value={v.banner.text} maxLength={160} style={{ width: 320 }} onChange={e => up({ banner: { ...v.banner, text: e.target.value } })} />
        <input aria-label="Banner link" placeholder="Link (optional)" value={v.banner.link} maxLength={300} onChange={e => up({ banner: { ...v.banner, link: e.target.value } })} />
        <label className="small">Last day <input type="date" value={day(v.banner.until)} onChange={e => up({ banner: { ...v.banner, until: e.target.value ? new Date(`${e.target.value}T00:00:00+05:30`).getTime() + 86_400_000 : null } })} /></label></span></div>
      {site === 'landing' || site === 'adsPortal' ? <div><b>Our brand</b> <span className="muted small">Empty keeps the grey words (the Ads Manager website has no tagline of its own). Write - to show nothing.</span><span className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
        {BRAND.map(([k, name, built]) => <label key={k} className="small">{name} <input placeholder={site === 'adsPortal' && k === 'brand.tagline' ? '' : built} value={v.texts?.[k] ?? ''} maxLength={80} style={{ width: 260 }} onChange={e => up({ texts: { ...(v.texts ?? {}), [k]: e.target.value } })} /></label>)}</span></div> : null}
      <Links name="Extra menu links" rows={v.header} max={4} set={header => up({ header })} />
      <Links name="Extra footer links" rows={v.footer} max={8} set={footer => up({ footer })} />
      <label className="small">Footer note <input value={v.note} maxLength={200} style={{ width: 320 }} onChange={e => up({ note: e.target.value })} /></label>
      <label className="small">Title in search results <input value={v.title} maxLength={70} style={{ width: 320 }} onChange={e => up({ title: e.target.value })} /></label>
      <label className="small">Description in search results <textarea value={v.description} maxLength={300} rows={2} onChange={e => up({ description: e.target.value })} /></label>
      <label className="small"><input type="checkbox" checked={v.hideFromSearch} onChange={e => up({ hideFromSearch: e.target.checked })} /> Ask search engines not to list this website</label>
      {site === 'landing' ? <div><b>Pages shown</b> <span className="muted small">Legal, safety, help, contact and sign-in pages always stay.</span><span className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
        {LANDING_PAGES.map(([k, name]) => <label key={k} className="small"><input type="checkbox" checked={!(v.hidePages ?? []).includes(k)} onChange={e => up({ hidePages: e.target.checked ? (v.hidePages ?? []).filter(x => x !== k) : [...(v.hidePages ?? []), k] })} /> {name}</label>)}</span></div> : null}
      {site === 'landing' ? <div><b>Looks for visitors</b> <span className="muted small">The looks a visitor may pick with the button in the website's top bar, and the look before they pick one. System follows the visitor's own phone or computer.</span><span className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
        {THEMES.map(([k, name]) => { const on = v.themes ?? ['light', 'dark']; return <label key={k} className="small"><input type="checkbox" checked={on.includes(k)} disabled={on.length === 1 && on.includes(k)} onChange={e => { const next = THEMES.map(([x]) => x).filter(x => (x === k ? e.target.checked : on.includes(x))); up({ themes: next, theme: v.theme && v.theme !== 'system' && !next.includes(v.theme) ? 'system' : v.theme }); }} /> {name}</label>; })}
        <label className="small">First look <select value={v.theme ?? 'system'} onChange={e => up({ theme: e.target.value as Look['theme'] })}><option value="system">System</option>{THEMES.filter(([k]) => (v.themes ?? ['light', 'dark']).includes(k)).map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label></span></div> : null}
      {site === 'landing' ? <div><b>App store links</b> <span className="muted small">Leave empty while the app is not in that store; the website then says it is not there yet.</span>
        <label className="small">Android app <input type="url" placeholder="https://play.google.com/store/apps/details?id=" value={v.stores?.play ?? ''} maxLength={300} style={{ width: 320 }} onChange={e => up({ stores: { play: e.target.value.trim(), appStore: v.stores?.appStore ?? '' } })} /></label>
        <label className="small">iPhone app <input type="url" placeholder="https://apps.apple.com/in/app/" value={v.stores?.appStore ?? ''} maxLength={300} style={{ width: 320 }} onChange={e => up({ stores: { play: v.stores?.play ?? '', appStore: e.target.value.trim() } })} /></label></div> : null}
      {site === 'landing' ? <><HomeParts v={v} up={up} /><SiteQuestions v={v} up={up} /><PagesInSearch v={v} up={up} /><LandingText v={v} up={up} /></> : null}
      {site === 'landing' ? <Stories v={v} up={up} /> : null}
      {site === 'landing' || site === 'adsPortal' ? <LangWords site={site} v={v} up={up} /> : null}
    </div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 10, marginTop: 12 }}>
      <button className="btn sm" disabled={busy || !changed || !!problem} onClick={save}>Save</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => { setMsg(null); load(); }}>Load again</button>
    </div>
    {problem && changed ? <p className="small" role="status">{problem}</p> : msg ? <p className="small" role="status">{msg}</p> : null}
  </Card><EnquiryBands /><CreatorDeals /><LookVersions site={site} name={NAMES[site] ?? site} current={ready} onLive={load} /></>;
}

/** Creator stories on the website (landingStories, OFF): texts.stories, one on a line, "Name | story" (site_look.py). */
function Stories({ v, up }: { v: Look; up: (x: Partial<Look>) => void }) {
  const rows = storyRows(v.texts?.stories), put = (r: [string, string][]) => up({ texts: { ...(v.texts ?? {}), stories: storyText(r) } });
  return <details><summary><b>Creator stories</b> <span className="muted small">Real people only, in their own words, and only with their yes. The page shows while its switch “Website: creator stories” is on and at least one story is here.</span></summary>
    <div className="grid" style={{ gap: 8, marginTop: 8 }}>{rows.map(([n, s], i) => <div key={i} className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
      <input aria-label={`Story ${i + 1}: name`} placeholder="Name" value={n} maxLength={60} onChange={e => put(rows.map((r, j) => (j === i ? [e.target.value, r[1]] : r)))} />
      <textarea aria-label={`Story ${i + 1}: their words`} placeholder="What they say" value={s} maxLength={600} rows={2} style={{ flex: '1 1 320px' }} onChange={e => put(rows.map((r, j) => (j === i ? [r[0], e.target.value] : r)))} />
      <button className="btn sm ghost" aria-label={`Remove story ${i + 1}`} onClick={() => put(rows.filter((_, j) => j !== i))}>Remove</button></div>)}
      <span><button className="btn sm ghost" disabled={rows.length >= 30} onClick={() => put([...rows, ['', '']])}>Add a story</button></span></div></details>;
}

/** UX 26 Dec (landingLanguages / webLanguages, OFF): languages a native speaker checked and their words. The websites get them only while the switch is on.
    Same codes and keys as backend/app/site_look.py LANGS, WEB_KEYS. A word left empty stays English. */
const LANGS: [string, string][] = [['hi', 'Hindi'], ['ta', 'Tamil'], ['te', 'Telugu'], ['kn', 'Kannada'], ['ml', 'Malayalam'], ['bn', 'Bengali'], ['mr', 'Marathi'], ['gu', 'Gujarati'], ['pa', 'Punjabi'], ['or', 'Odia']];
const WEB_WORDS: [string, string][] = [['web.nav.overview', 'Overview'], ['web.nav.campaigns', 'Campaigns'], ['web.nav.create', 'Create'], ['web.nav.library', 'Creatives'], ['web.nav.audiences', 'Audiences'], ['web.nav.leads', 'Leads'],
  ['web.nav.analytics', 'Reports'], ['web.nav.billing', 'Billing'], ['web.nav.team', 'Team'], ['web.nav.settings', 'Settings'], ['web.signOut', 'Sign out']];
/** 27 Dec (landingLanguages, OFF): the landing website's menu and footer words (landing/src/lib/siteLook.ts NAV_WORDS). Only in a reviewed language; English stays as built. */
const NAV_WORDS: [string, string][] = [['nav.home', 'Home'], ['nav.features', 'Features'], ['nav.creators', 'Creators'], ['nav.business', 'Business'], ['nav.safety', 'Safety'], ['nav.our_other_apps', 'Our other apps'], ['nav.about', 'About'], ['nav.advertisers', 'Advertisers'], ['nav.help', 'Help'], ['nav.contact', 'Contact'], ['nav.privacy', 'Privacy'], ['nav.search', 'Search'],
  ['nav.product', 'Product'], ['nav.download_the_app', 'Download the app'], ['nav.all_features', 'All features'], ['nav.glow', 'Glow'], ['nav.hush', 'Hush'], ['nav.videos', 'Videos'], ['nav.local_groups', 'Local groups'], ['nav.stories', 'Stories'], ['nav.raji', 'RAJI'], ['nav.my_day', 'My Day'], ['nav.for_you', 'For you'], ['nav.safety_and_privacy', 'Safety & privacy'],
  ['nav.wellbeing', 'Wellbeing'], ['nav.enterprise', 'Enterprise'], ['nav.nxa_ride', 'NXA Ride'], ['nav.nxa_ride_partner', 'NXA Ride Partner'], ['nav.all_our_apps', 'All our apps'], ['nav.company', 'Company'], ['nav.about_loopvib', 'About LoopVib'], ['nav.legal', 'Legal'], ['nav.terms', 'Terms'], ['nav.house_rules', 'House rules'], ['nav.grievance_officer', 'Grievance Officer'],
  ['nav.refunds_and_cancellation', 'Refunds & cancellation'], ['nav.shipping_and_delivery', 'Shipping & delivery'], ['nav.cookies', 'Cookies'], ['nav.delete_your_account', 'Delete your account'], ['nav.child_safety_standards', 'Child safety standards'], ['nav.why_loopvib', 'Why LoopVib'], ['nav.creator_stories', 'Creator stories'], ['nav.partner_with_us', 'Partner with us'],
  ['nav.press_kit', 'Press kit'], ['nav.accessibility', 'Accessibility'], ['nav.is_loopvib_working', 'Is LoopVib working?'], ['nav.get_loopvib_for_android', 'Get LoopVib for Android'], ['nav.get_loopvib_for_iphone', 'Get LoopVib for iPhone']];
/** 27 Dec: machine-made drafts for the websites' words, unread by a native speaker. They are only shown here in grey; "Take" copies one into its box. */
const DRAFTS: Record<string, Record<string, string> | undefined> = drafts;
function LangWords({ site, v, up }: { site: string; v: Look; up: (x: Partial<Look>) => void }) {
  const t = v.texts ?? {}; const list = (t['languages.reviewed'] ?? '').split(',').map(x => x.trim()).filter(Boolean);
  const set = (k: string, val: string) => up({ texts: { ...t, [k]: val } });
  const keys: [string, string][] = [...BRAND.map(([k, name]) => [k, name] as [string, string]), ...(site === 'landing' ? [...TEXTS, ...NAV_WORDS] : WEB_WORDS)];
  return <details><summary><b>Other languages</b> <span className="muted small">Only words a native speaker checked. Shown while the {site === 'landing' ? 'website' : 'Ads Manager'} language switch is on.</span></summary>
    <span className="row" style={{ flexWrap: 'wrap', gap: 10, marginTop: 8 }} role="group" aria-label="Checked languages">
      {LANGS.map(([c, name]) => <label key={c} className="small"><input type="checkbox" checked={list.includes(c)} onChange={e => set('languages.reviewed', (e.target.checked ? [...list, c] : list.filter(x => x !== c)).join(','))} /> {name}</label>)}</span>
    {list.filter(c => LANGS.some(l => l[0] === c)).map(c => { const missing = keys.filter(([k]) => !(t[`${c}:${k}`] ?? '').trim() && (!k.startsWith('brand.') || ((t[k] ?? '').trim() !== '' && (t[k] ?? '').trim() !== '-'))).length; return <details key={c} style={{ marginTop: 8 }}><summary>{LANGS.find(l => l[0] === c)?.[1]} words {missing ? <span className="muted small">· {missing} of {keys.length} missing: the website offers this language only when every word is there</span> : <span className="muted small">· complete, offered on the website</span>}</summary>
      {DRAFTS[c] ? <p className="small"><b>Drafts, not read yet.</b> Grey words are drafts nobody who speaks {LANGS.find(l => l[0] === c)?.[1]} has read. The website never shows them. “Take” puts one into its box, to correct there; it counts only after you save.</p> : null}
      <div className="grid" style={{ gap: 6, marginTop: 6 }}>{keys.map(([k, name]) => <div key={k} className="small"><label>{name} <input lang={c} placeholder={DRAFTS[c]?.[k] ?? ''} value={t[`${c}:${k}`] ?? ''} maxLength={k.startsWith('brand.') || k.startsWith('web.') || k.startsWith('nav.') ? 80 : 600} style={{ width: '100%' }} onChange={e => set(`${c}:${k}`, e.target.value)} /></label>{DRAFTS[c]?.[k] && !t[`${c}:${k}`] ? <button className="btn sm ghost" aria-label={`Take the draft of ${name}`} onClick={() => set(`${c}:${k}`, DRAFTS[c]?.[k] ?? '')}>Take</button> : null}</div>)}</div></details>; })}
  </details>;
}

/** B30: the landing website's text and feature words. Empty keeps the text the website was built with; plain text only. */
function LandingText({ v, up }: { v: Look; up: (x: Partial<Look>) => void }) {
  const t = v.texts ?? {}; const f = v.features ?? {}; const [slug, setSlug] = useState('');
  const setT = (k: string, val: string) => up({ texts: { ...t, [k]: val } });
  const setF = (k: string, x: Partial<{ tagline: string; summary: string }>) => up({ features: { ...f, [k]: { ...({ tagline: '', summary: '' }), ...(f[k] ?? {}), ...x } } });
  return <details><summary><b>Website text</b> <span className="muted small">Empty keeps the grey words, which the website was built with.</span></summary>
    <div className="grid" style={{ gap: 8, marginTop: 8 }}>
      {TEXTS.map(([k, name]) => <label key={k} className="small">{name} <textarea value={t[k] ?? ''} placeholder={builtText(k)} maxLength={600} rows={/lead$/i.test(k) ? 3 : 1} style={{ width: '100%' }} onChange={e => setT(k, e.target.value)} /></label>)}
      <b>Features</b> <span className="muted small">By the feature's web address name (for example glow, hush, hoods).</span>
      {Object.keys(f).map(k => <div key={k} className="row" style={{ flexWrap: 'wrap', gap: 8 }}><code>{k}</code>
        <input aria-label={`${k} tagline`} placeholder="Tagline" value={f[k].tagline} maxLength={140} onChange={e => setF(k, { tagline: e.target.value })} />
        <input aria-label={`${k} summary`} placeholder="Summary" value={f[k].summary} maxLength={600} style={{ width: 320 }} onChange={e => setF(k, { summary: e.target.value })} />
        <button className="btn sm ghost" onClick={() => { const n = { ...f }; delete n[k]; up({ features: n }); }}>Remove</button></div>)}
      <span className="row" style={{ gap: 8 }}><input aria-label="Feature name" placeholder="glow" value={slug} maxLength={41} onChange={e => setSlug(e.target.value.toLowerCase())} />
        <button className="btn sm ghost" disabled={!/^[a-z0-9][a-z0-9-]{1,40}$/.test(slug) || slug in f} onClick={() => { setF(slug, {}); setSlug(''); }}>Change a feature's words</button></span>
      <b>What the website says about each part</b> <span className="muted small">"By its switch": while the part is off in the app, the website says it is being switched on step by step; it never speaks of an OFF part as if it worked today.</span>
      {PARTS.map(([k, name, sw]) => <label key={k} className="small">{name} <select value={(v.hideFeatures ?? []).includes(k) ? 'hide' : (v.stepFeatures ?? []).includes(k) ? 'step' : 'on'}
        onChange={e => { const x = e.target.value; const without = (l?: string[]) => (l ?? []).filter(y => y !== k); up({ hideFeatures: x === 'hide' ? [...without(v.hideFeatures), k] : without(v.hideFeatures), stepFeatures: x === 'step' ? [...without(v.stepFeatures), k] : without(v.stepFeatures) }); }}>
        <option value="on">{sw ? 'By its switch' : 'Shown'}</option>{sw ? <option value="step">Being switched on step by step</option> : null}<option value="hide">Hidden</option></select></label>)}
    </div></details>;
}

/** B23 (hardcoded audit): the words of the budget bands in creators' brand-enquiry forms (same config permission as this page).
    The bands stay fixed so older enquiries keep their meaning; staff can reword them or leave some out of the form. */
function EnquiryBands() {
  const { Card } = KIT;
  type S = { bands: string[]; labels: Record<string, string>; shown: string[]; builtIn: Record<string, string> };
  const [s, setS] = useState<S | null>(null); const [words, setWords] = useState<Record<string, string>>({}); const [hidden, setHidden] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const take = (x: S) => { setS(x); setWords(Object.fromEntries(x.bands.map(b => [b, x.labels[b] === x.builtIn[b] ? '' : x.labels[b]]))); setHidden(x.bands.filter(b => !x.shown.includes(b))); };
  useEffect(() => { api<S>('/admin/brand-enquiries/settings').then(take).catch(e => setMsg((e as Error).message)); }, []);
  if (!s) return <Card title="Brand enquiry budgets"><p className="muted small" role="status">{msg ?? 'Loading…'}</p></Card>;
  const save = async () => { setMsg(null);
    try { take(await api<S>('/admin/brand-enquiries/settings', { method: 'PUT', body: { labels: words, hidden, reason: await noted('Brand enquiry budgets') } })); setMsg(SAVED); }
    catch (e) { setMsg((e as Error).message); } };
  return <Card title="Brand enquiry budgets">
    <p className="muted small">The budget choices in creators' brand-enquiry forms. Empty keeps the built-in words.</p>
    {s.bands.map(b => <span key={b} className="row" style={{ gap: 8 }}>
      <input aria-label={`${s.builtIn[b]}: words`} placeholder={s.builtIn[b]} value={words[b] ?? ''} maxLength={30} onChange={e => setWords({ ...words, [b]: e.target.value })} />
      <label className="small"><input type="checkbox" checked={!hidden.includes(b)} onChange={e => setHidden(e.target.checked ? hidden.filter(x => x !== b) : [...hidden, b])} /> Offered</label></span>)}
    <div style={{ marginTop: 8 }}><button className="btn sm" onClick={save}>Save</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

/** RAJI platform rows M5 and M10: how long a quotation stays open, the words under every agreement, and the smallest group in "Creators like you". */
function CreatorDeals() {
  const { Card } = KIT; const [d, setD] = useState<{ days: string; note: string; min: string; lowest: number } | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const load = () => Promise.all([api<{ days: number; note: string }>('/admin/brand-enquiries/deals'), api<{ min: number; lowest: number }>('/admin/similar-creators')]).then(([a, b]) => setD({ days: String(a.days), note: a.note, min: String(b.min), lowest: b.lowest })).catch(e => setMsg((e as Error).message));
  useEffect(() => { void load(); }, []);
  if (!d) return <Card title="Quotations and creator groups"><p className="muted small" role="status">{msg ?? 'Loading…'}</p></Card>;
  const ok = +d.days >= 1 && +d.days <= 365 && +d.min >= d.lowest;
  const save = async () => { setMsg(null); const r = await noted('Quotations and creator groups');
    try { await api('/admin/brand-enquiries/deals', { method: 'PUT', body: { days: +d.days, note: d.note, reason: r } }); await api('/admin/similar-creators', { method: 'PUT', body: { min: +d.min, reason: r } }); await load(); setMsg(SAVED); }
    catch (e) { setMsg((e as Error).message); } };
  return <Card title="Quotations and creator groups">
    <p className="muted small">A creator and a brand agree in plain words; the brand pays the creator directly. Ask a lawyer to read your own line before you add it.</p>
    <label className="lbl">A quotation stays open for this many days <input className="narrow" type="number" min={1} max={365} value={d.days} onChange={e => setD({ ...d, days: e.target.value })} /></label>
    <label className="lbl">Your own line under every new agreement (optional) <textarea rows={3} maxLength={600} value={d.note} style={{ width: '100%' }} onChange={e => setD({ ...d, note: e.target.value })} /></label>
    <label className="lbl">Show "Creators like you" only for groups of at least this many (never under {d.lowest}) <input className="narrow" type="number" min={d.lowest} value={d.min} onChange={e => setD({ ...d, min: e.target.value })} /></label>
    <div style={{ marginTop: 8 }}><button className="btn sm" disabled={!ok} onClick={() => void save()}>Save</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}

/* 27 Dec (features.lookVersions, OFF): versions of a website's look. GET/POST /admin/site-look/{site}/versions, …/ask (RAJI drafts), …/{n}/live (go live or go back).
   The live save stays the one store of the look; the list keeps drafts and earlier looks with who, when and why. */
type Ver = { n: number; by: string; at: number; note: string; state: 'live' | 'draft' | 'old'; from: 'staff' | 'raji'; wish?: string; drafted?: boolean };
function LookVersions({ site, name, current, onLive }: { site: string; name: string; current: Look; onLive: () => Promise<void> }) {
  const { Card } = KIT;
  const [v, setV] = useState<{ live: number; versions: Ver[] } | null | 'off'>(null); const [wish, setWish] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setV(await api<{ live: number; versions: Ver[] }>(`${PATH}/${site}/versions`)); } catch (e) { setV((e as Error).message.includes('turned off') ? 'off' : null); setMsg((e as Error).message); } }, [site]);
  useEffect(() => { load(); }, [load]);
  if (v === 'off') return null;
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(null); try { await f(); await load(); setMsg(done); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const when = (t: number) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }) : 'before versions were kept');
  return <Card title={`Versions of the look · ${name}`}>
    <p className="muted small">What visitors see is the live version. A draft changes nothing until somebody says "Go live"; any earlier version can go live again.</p>
    <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
      <button className="btn sm" disabled={busy} onClick={() => void run(() => api(`${PATH}/${site}/versions`, { method: 'POST', body: { look: current, note: 'Saved from the editor as a draft' } }), 'Draft kept.')}>Keep what I typed as a draft</button>
      <input aria-label="Ask RAJI for a change" placeholder="Ask RAJI, e.g. warmer words for the first screen" value={wish} maxLength={500} onChange={e => setWish(e.target.value)} style={{ minWidth: 280 }} />
      <button className="btn sm ghost" disabled={busy || wish.trim().length < 5} onClick={() => void run(async () => { const r = await api<Ver>(`${PATH}/${site}/versions/ask`, { method: 'POST', body: { wish: wish.trim() } }); setWish(''); if (!r.drafted) throw new Error('RAJI could not draft this now (no model answered). The draft holds the live look: edit it by hand.'); }, 'RAJI made a draft.')}>Ask RAJI</button>
    </div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {v && v.versions.length ? <table className="tbl"><thead><tr><th>Version</th><th>State</th><th>Who</th><th>When</th><th>Note</th><th></th></tr></thead><tbody>
      {v.versions.map(x => <tr key={x.n}><td>v{x.n}</td><td>{x.state === 'live' ? <b>live</b> : x.state}{x.from === 'raji' ? ' · RAJI' : ''}</td><td>{x.by || '—'}</td><td>{when(x.at)}</td><td>{x.note}{x.wish ? <><br /><span className="muted small">Wish: {x.wish}</span></> : null}</td>
        <td>{x.state !== 'live' ? <button className="btn sm" disabled={busy} onClick={() => void run(async () => { const why = await noted(`${name}: version ${x.n} goes live`); await api(`${PATH}/${site}/versions/${x.n}/live`, { method: 'POST', body: { reason: why } }); await onLive(); }, `Version ${x.n} is live. Visitors see it within a minute.`)}>{x.state === 'old' ? 'Go back to this' : 'Go live'}</button> : null}</td></tr>)}
    </tbody></table> : v ? <p className="muted small">No versions yet.</p> : null}
  </Card>;
}
