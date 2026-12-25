/** Campaign, its ad groups and its ads on one page (adGroups, OFF), what worked with ideas (adsDayReports, OFF) and choosing how an ad looks (adsFormatPage, OFF). */
import { useEffect, useState } from 'react';
import { api, mediaSrc, num, placeNames, rupees, type Advertiser, type Creative, type Report } from './api';
import { firstPicture } from './firstPicture';
import { RadiusPicker } from './extra';
import { dayName, groupLine, groupsProblem, loose, MAX_GROUPS, newGroup, openLooks, putAd, share, type Group, type Idea, type PartRow, type Parts } from './levelsModel';
import { formatLabel } from './adFormats';
import { WordsOn } from './freeAds';
import type { Words } from './freeAdsModel';
import { clampKm, radiusOn } from './placeTargets';
import { Open } from './shop';
import { AlertLogo, Empty, Field, FormError, Gate, Status, statusOf, useAction, useLoad } from './ui';

const list = (t: string) => [...new Set(t.split(/[,\s]+/).map(x => x.trim().toLowerCase()).filter(Boolean))];
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
type All = { c: Report; groups: Group[]; ads: Creative[] };

export function Levels({ id, adv }: { id: string; adv: Advertiser }) {
  const q = useLoad<All>(async () => { const [c, g, a] = await Promise.all([api<Report>(`/business/campaigns/${id}/report`), api<{ groups: Group[] }>(`/business/campaigns/${id}/groups`), api<Creative[] | { creatives: Creative[] }>(`/business/campaigns/${id}/creatives`)]);
    return { c, groups: g.groups, ads: Array.isArray(a) ? a : a.creatives ?? [] }; }, [id]);
  // 404: the campaign is gone, or ad groups are switched off. Asking again would answer the same, so the way on is the campaign.
  if (q.error?.status === 404) return <section className="page narrow"><h1>No ad groups here</h1><p className="muted">This part is switched off, or the campaign was removed.</p><p className="row"><a className="btn" href={`#/campaigns/${id}`}>Back to the campaign</a><a className="btn" href="#/campaigns">All campaigns</a></p></section>;
  return <Gate q={q}>{d => <Board key={id} d={d} adv={adv} />}</Gate>;
}

function Board({ d, adv }: { d: All; adv: Advertiser }) {
  const { c, ads } = d; const [gs, setGs] = useState<Group[]>(d.groups), [at, setAt] = useState<number | null>(d.groups.length ? 0 : null), [saved, setSaved] = useState(JSON.stringify(d.groups)); const a = useAction();
  const ended = ['completed', 'cancelled', 'rejected', 'archived'].includes(c.status), no = groupsProblem(gs, c.budget), dirty = JSON.stringify(gs) !== saved, g = at == null ? null : gs[at];
  useEffect(() => { if (!dirty) return; const h = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener('beforeunload', h); return () => removeEventListener('beforeunload', h); }, [dirty]);
  const set = (x: Partial<Group>) => setGs(l => l.map((y, i) => i === at ? { ...y, ...x } : y)), aim = (x: Partial<Group['targeting']>) => { const t = { ...g!.targeting, ...x }; for (const k of Object.keys(t) as (keyof typeof t)[]) if (t[k] === undefined || (Array.isArray(t[k]) && !(t[k] as string[]).length)) delete t[k]; set({ targeting: t }); };
  const save = () => a.run(async () => { const r = await api<{ groups: Group[] }>(`/business/campaigns/${c.id}/groups`, { method: 'PUT', body: { groups: gs } }); setGs(r.groups); setSaved(JSON.stringify(r.groups)); });
  const name = (x: Creative) => x.title || formatLabel(x.format), free = loose(gs, ads.map(x => x.id)), rad = adv.policy?.radius, min = rad?.minKm ?? 1, max = rad?.maxKm ?? 100;
  return <section className="page" data-mscreen="Levels">
    <p><a href={`#/campaigns/${c.id}`} className="back-link">Back to the campaign</a></p>
    <div className="page__head"><div><h1>{c.name} <Status s={statusOf(c)} /></h1><p className="muted small" role="status">{dirty ? 'Not saved yet' : 'Saved'}</p></div>
      <button type="button" className="btn btn--primary" disabled={a.busy || !dirty || !!no || ended} onClick={save}>{a.busy ? 'Saving…' : 'Save'}</button></div>
    {no ? <p className="notice" role="alert"><AlertLogo />{no}</p> : null}<FormError err={a.err} />
    <div className="levels">
      <nav className="card levels__tree" aria-label="Campaign, ad groups and ads">
        <h2>Campaign</h2><button type="button" className={`levels__item${at == null ? ' on' : ''}`} aria-current={at == null} onClick={() => setAt(null)}><b>{c.name}</b><span>{rupees(c.budget)} in all{c.dailyCap ? ` · ${rupees(c.dailyCap)} a day` : ''}</span></button>
        <h2>Ad groups</h2>{gs.map((x, i) => <button key={i} type="button" className={`levels__item${at === i ? ' on' : ''}`} aria-current={at === i} onClick={() => setAt(i)}><b>{x.name || 'No name yet'}</b><span>{groupLine(x)}</span></button>)}
        {!ended && gs.length < MAX_GROUPS ? <button type="button" className="btn" onClick={() => { let n = gs.length + 1; while (gs.some(x => x.name === `Ad group ${n}`)) n++; setGs([...gs, newGroup(n)]); setAt(gs.length); }}>Add an ad group</button> : null}
        <h2>{g ? 'Ads in this group' : 'Ads'}</h2>{(g ? ads.filter(x => g.creatives.includes(x.id)) : ads).map(x => <div key={x.id} className="levels__ad">{x.media?.[0]?.url ? <img src={mediaSrc(firstPicture(x.media))} alt="" /> : null}<span><b>{name(x)}</b><br /><span className="muted small">{formatLabel(x.format)}</span></span></div>)}
        {!ads.length ? <p className="muted small">No ads yet.</p> : null}<a className="btn btn--link" href={`#/campaigns/${c.id}`}>Add or change an ad</a>
      </nav>
      {g == null ? <div className="card"><h2>The campaign</h2><p>An ad group is a part of this campaign with its own place, people, hours and budget for a day. It can only narrow what the campaign already allows, so nothing needs a new check by our team.</p>
        <dl className="dl"><div><dt>Budget</dt><dd>{c.pricing === 'free' ? c.label ?? 'Free ad' : `${rupees(c.budget)}, ${rupees(c.spent)} spent`}</dd></div><div><dt>Shown in</dt><dd>{placeNames(c.placements)}</dd></div></dl>
        {gs.length && free.length ? <p className="muted small">{free.length} {free.length === 1 ? 'ad is' : 'ads are'} in no group: shown wherever the campaign is.</p> : null}{!gs.length ? <Empty title="No ad groups yet">Add one to try two places or two kinds of people side by side.</Empty> : null}</div>
      : <div className="levels__edit"><div className="card">
          <div className="grid2"><Field label="Name"><input value={g.name} maxLength={60} disabled={ended} onChange={e => set({ name: e.target.value })} /></Field>
            <Field label="Most for one day (₹)" hint="Empty: only the campaign's budget counts"><input inputMode="numeric" disabled={ended} value={g.dayCap ? String(g.dayCap / 100) : ''} onChange={e => { const n = Number(e.target.value.replace(/\D/g, '')); set({ dayCap: n ? n * 100 : undefined }); }} /></Field></div>
          <label className="check"><input type="checkbox" checked={g.on} disabled={ended} onChange={e => set({ on: e.target.checked })} /> This group is on</label></div>
        <div className="card"><h2>Where</h2>{radiusOn(rad) ? <><RadiusPicker simple r={g.targeting.radius ?? null} set={r => aim({ radius: r ? { ...r, label: r.label || '' } : undefined })} minKm={min} maxKm={max} start={clampKm(5, min, max)} bg={rad?.map} />
          <p className="muted small">No place chosen: the same place as the campaign.</p></> : <p className="muted small">The same place as the campaign.</p>}</div>
        <div className="card"><h2>Who</h2><div className="grid2"><Field label="Languages" hint="Codes like ta, hi, en. Empty: every language"><Words key={`l${at}`} v={g.targeting.langs} set={langs => aim({ langs })} /></Field><Field label="Likes" hint="Like food, travel. Only people who allow personal ads"><Words key={`i${at}`} v={g.targeting.interests} set={interests => aim({ interests })} /></Field></div></div>
        <div className="card"><h2>When</h2><div className="tabs" role="group" aria-label="Hours"><button type="button" aria-pressed={!g.targeting.hours} className={!g.targeting.hours ? 'on' : ''} onClick={() => aim({ hours: undefined })}>All day</button><button type="button" aria-pressed={!!g.targeting.hours} className={g.targeting.hours ? 'on' : ''} onClick={() => aim({ hours: g.targeting.hours ?? { days: DAYS, from: '17:00', to: '21:00' } })}>Choose hours</button></div>
          {g.targeting.hours ? <><div className="row"><label>From <input type="time" value={g.targeting.hours.from} onChange={e => aim({ hours: { ...g.targeting.hours!, from: e.target.value } })} /></label><label>to <input type="time" value={g.targeting.hours.to} onChange={e => aim({ hours: { ...g.targeting.hours!, to: e.target.value } })} /></label></div>
            <div className="row">{DAYS.map(x => { const on = (g.targeting.hours!.days ?? DAYS).includes(x); return <label key={x} className="check"><input type="checkbox" checked={on} onChange={() => { const now = g.targeting.hours!.days ?? DAYS, next = on ? now.filter(y => y !== x) : DAYS.filter(y => y === x || now.includes(y)); if (next.length) aim({ hours: { ...g.targeting.hours!, days: next } }); }} /> {x[0].toUpperCase() + x.slice(1)}</label>; })}</div></> : null}</div>
        <div className="card"><h2>Ads in this group</h2>{ads.map(x => { const other = gs.find((y, i) => i !== at && y.creatives.includes(x.id)); return <label key={x.id} className="check"><input type="checkbox" disabled={ended} checked={g.creatives.includes(x.id)} onChange={e => setGs(putAd(gs, at!, x.id, e.target.checked))} /> {name(x)} <span className="muted small">{formatLabel(x.format)}{other ? `, now in ${other.name}` : ''}</span></label>; })}{!ads.length ? <p className="muted small">Add an ad to the campaign first.</p> : null}</div>
        {!ended ? <button type="button" className="btn btn--danger" onClick={() => { setGs(gs.filter((_, i) => i !== at)); setAt(null); }}>Remove this group</button> : null}</div>}
    </div></section>;
}
/** Words with commas; kept as typed until the field is left. */
function Words({ v, set }: { v?: string[]; set: (v: string[]) => void }) { const [t, setT] = useState((v ?? []).join(', ')); return <input value={t} onChange={e => setT(e.target.value)} onBlur={() => set(list(t))} />; }

// ---------------- what worked ----------------
const Bar = ({ name, value, part, none }: { name: string; value: string; part: number; none?: boolean }) => <li><div><span>{name}</span><b className={none ? 'muted small' : ''}>{value}</b></div><i aria-hidden="true"><u style={{ width: `${part}%` }} /></i></li>;
function Rows({ title, rows, name }: { title: string; rows: PartRow[]; name: (r: PartRow) => string }) {
  const all = rows.map(r => r.clicks); if (!rows.length) return null;
  return <div className="card"><h3>{title}</h3><ul className="worked">{rows.map((r, i) => <Bar key={r.id ?? i} name={name(r)} value={r.few ? 'Too few people' : `${num(r.clicks ?? 0)} taps of ${num(r.impressions ?? 0)} shown`} none={r.few} part={share(r.clicks, all)} />)}</ul></div>;
}
export function WhatWorked({ id }: { id: string }) { return <Open part="parts"><Worked id={id} /></Open>; }
function Worked({ id }: { id: string }) {
  const [days, setDays] = useState(7); const q = useLoad(() => api<Parts>(`/business/campaigns/${id}/parts?days=${days}`), [id, days]);
  const go = (i: Idea) => { if (i.do === 'budget') document.querySelector('[data-mscreen="BudgetChange"], .stats')?.scrollIntoView({ behavior: 'smooth' }); else if (i.do === 'ads') document.querySelector('[data-mscreen="Creatives"]')?.scrollIntoView({ behavior: 'smooth' }); else location.hash = `#/campaigns/${id}/groups`; };
  return <section data-mscreen="WhatWorked"><div className="page__head"><h2>What worked</h2><div className="tabs" role="group" aria-label="Days">{[7, 30].map(n => <button key={n} type="button" className={days === n ? 'on' : ''} aria-pressed={days === n} onClick={() => setDays(n)}>{n} days</button>)}</div></div>
    <Gate q={q}>{p => { const top = p.days.map(d => d.clicks); return <>
      <div className="card"><h3>Taps each day</h3><div className="daybars" role="img" aria-label={p.days.map(d => `${dayName(d.day!)}: ${d.none ? 'not shown' : d.few ? 'too few people' : `${d.clicks} taps`}`).join(', ')}>{p.days.map(d => <div key={d.day} title={`${dayName(d.day!)} · ${d.none ? 'Not shown' : d.few ? 'Too few people' : `${d.clicks} taps of ${num(d.impressions ?? 0)} shown`} · ${rupees(d.spent)}`}><b>{d.clicks ?? ''}</b><u style={{ height: d.clicks == null ? 0 : Math.max(2, Math.round(share(d.clicks, top) * 1.2)) }} />{days === 7 ? <span>{dayName(d.day!).split(' ')[0].replace(',', '')}</span> : null}</div>)}</div>
        <p className="muted small">{rupees(p.spent)} spent{p.leads ? ` · ${p.leads} ${p.leads === 1 ? 'person' : 'people'} sent a form or a message` : ''}. A day or part with fewer than {p.fewUnder} people shows no numbers.</p></div>
      <div className="worked2">{p.areas.length ? <div className="card"><h3>Which area worked</h3><ul className="worked">{p.areas.map(x => <Bar key={x.name || '-'} name={x.name || 'Other places'} value={x.clicked == null ? `${num(x.people)} people, few taps` : `${num(x.clicked)} of ${num(x.people)} people tapped`} part={share(x.clicked, p.areas.map(y => y.clicked))} />)}</ul></div> : null}
        <Rows title="Which look worked" rows={p.formats} name={r => formatLabel(r.name)} /><Rows title="Which ad worked" rows={p.ads.length > 1 ? p.ads : []} name={r => formatLabel(r.name)} /><Rows title="Which ad group worked" rows={p.groups} name={r => r.name} /></div>
      <div className="card"><h3>Ideas</h3>{p.ideas.length ? <ul className="ideas">{p.ideas.map(i => <li key={i.title}><b>{i.title}</b><p>{i.why}</p><button type="button" className="btn btn--link" onClick={() => go(i)}>{i.button}</button></li>)}</ul> : <p className="muted small">No ideas yet. They come once enough people have seen the ad.</p>}<p className="muted small">Each idea says why. Nothing changes until you change it.</p></div></>; }}</Gate></section>;
}

// ---------------- how it looks ----------------
export function LookPick({ now, on, pick, title, body, cta, photo, words }: { now: string; on: (f: string) => boolean; pick: (f: string) => void; title: string; body: string; cta: string; photo?: string; words?: Words }) {
  const cards = now === 'carousel' ? 3 : now === 'collection_ad' ? 4 : 1; const pic = (i: number) => <span key={i} className="lookpic" style={i === 0 && photo ? { backgroundImage: `url("${photo}")` } : undefined} />;
  return <fieldset className="field" data-mscreen="LookPick"><legend className="field__label">How should it look?</legend>
    <div className="looks" role="radiogroup">{openLooks(on, now).map(([k, n, line, icon]) => <label key={k} className={`look${k === now ? ' on' : ''}`}><input type="radio" name="look" className="sr" checked={k === now} onChange={() => pick(k)} /><i aria-hidden="true"><svg width={20} height={20} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" focusable="false"><path d={icon} /></svg></i><b>{n}</b><span>{line}</span></label>)}</div>
    <p className="field__label">How people will see it</p>
    <div className={`lookshow lookshow--${now}`} role="group" aria-label="Preview"><small>Sponsored{words?.brand ? ` · ${words.brand}` : ''}</small>{now === 'text' ? null : now === 'audio' ? <span className="lookaudio" aria-hidden="true"><i /><i /><i /><i /><i /></span> : <div className="lookpics">{Array.from({ length: cards }, (_, i) => pic(i))}</div>}
      <b>{title || 'Your headline'}</b>{body || now === 'text' ? <p>{body || 'Your words come here.'}</p> : null}<WordsOn w={words} />{now === 'lead_form' ? <p className="lookform"><span>Name</span><span>Phone</span></p> : null}<span className="btn btn--primary">{cta}</span></div></fieldset>;
}
