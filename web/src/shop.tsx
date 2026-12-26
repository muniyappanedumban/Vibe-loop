// Small-shop ads (owner 14 Dec): the one-page easy ad, and the hold card on a campaign. Both show only while GET /business/ads/options says so.
import { useRef, useState } from 'react';
import { sameTry } from './sameTry';
import { api, fromIstInput, rupees, toIstInput, uploadMedia, when, type Advertiser, type Campaign } from './api';
import { readAsDataUrl } from './creativeTools';
import { AreaMap } from './areaMap';
import { RadiusPicker } from './extra';
import type { MapBg } from './mapMath';
import { clampKm } from './placeTargets';
import type { Quote } from './quote';
import { shownRange } from './quote';
import { go } from './router';
import { ReachPanel, takeOffer } from './adTools';
import { easyReach } from './adToolsModel';
import { FreeFacts, WayPick, useAllowed } from './freeAds';
import { firstWay, rulesOf } from './freeAdsModel';
import { easyBody, heldFor, holdMode, fromRaji, shows, span, DEVICES, type Area, type People, type RajiForm, type Times, type AdState, type Easy, type Options, type Part } from './shopModel';
import { RajiLines } from './rajiLines';
import { ErrorBox, Field, FormError, Loading, notThere, useAction, useLoad } from './ui';

export const loadOptions = () => api<Options>('/business/ads/options').catch(() => null);
/** For a whole page: "switched off" and "could not be read" are two different things. */
export const readOptions = () => api<Options>('/business/ads/options').catch(notThere);
/** Shown only while the part is open here: a button or link to it. */
export function Open({ part, children }: { part: Part; children: React.ReactNode }) {
  const o = useLoad(loadOptions, []); return shows(o.data, part) ? <>{children}</> : null;
}

/** The admin's times as buttons. None chosen = all day. */
function SlotPick({ o, ids, set }: { o: Options; ids: string[]; set: (ids: string[]) => void }) {
  return <div className="row" role="group" aria-label="When to show it">
    <button type="button" className={`btn${ids.length ? '' : ' btn--primary'}`} aria-pressed={!ids.length} onClick={() => set([])}>All day</button>
    {o.slots.map(s => { const on = ids.includes(s.id); return <button key={s.id} type="button" className={`btn${on ? ' btn--primary' : ''}`} aria-pressed={on} onClick={() => set(on ? ids.filter(i => i !== s.id) : [...ids, s.id])}>
      {s.name} · {span(s)}{s.cpm != null ? ` · ${rupees(s.cpm)}` : ''}</button>; })}</div>;
}
const WEEK = [['mon', 'Mon'], ['tue', 'Tue'], ['wed', 'Wed'], ['thu', 'Thu'], ['fri', 'Fri'], ['sat', 'Sat'], ['sun', 'Sun']] as const;
/** The long form's times: the admin's, up to five of your own, and the days. */
export function TimesPick({ o, t, set }: { o: Options; t: Times; set: (t: Times) => void }) {
  const own = (i: number, k: 'from' | 'to', v: string) => set({ ...t, own: t.own.map((x, n) => n === i ? { ...x, [k]: v } : x) });
  return <fieldset className="field" data-mscreen="TimesPick"><legend className="field__label">When to show it (India time)</legend>
    {o.slots.length ? <SlotPick o={o} ids={t.ids} set={ids => set({ ...t, ids })} /> : null}
    {t.own.map((x, i) => <div key={i} className="row"><Field label="From"><input type="time" value={x.from} onChange={e => own(i, 'from', e.target.value)} /></Field><Field label="To"><input type="time" value={x.to} onChange={e => own(i, 'to', e.target.value)} /></Field>
      <button type="button" className="btn btn--link" onClick={() => set({ ...t, own: t.own.filter((_, n) => n !== i) })}>Remove</button></div>)}
    {t.own.length < 5 ? <button type="button" className="btn btn--link" onClick={() => set({ ...t, own: [...t.own, { from: '', to: '' }] })}>Add my own time</button> : null}
    <div className="row">{WEEK.map(([d, n]) => <label key={d} className="check"><input type="checkbox" checked={t.days.includes(d)} onChange={e => set({ ...t, days: e.target.checked ? [...t.days, d] : t.days.filter(y => y !== d) })} /> {n}</label>)}</div>
    <p className="muted small">No times or days chosen: shown all day, every day. A time past midnight belongs to the day it starts. At least {o.minSlotMinutes} minutes each.</p></fieldset>;
}

const ABOUT: [string, string][] = [['retail', 'Shop or products'], ['food', 'Food'], ['beauty', 'Beauty or clothes'], ['education', 'Education'], ['fitness', 'Fitness'], ['travel', 'Travel'], ['entertainment', 'Entertainment'], ['tech', 'Phones and computers'], ['services', 'Services'], ['local', 'Local event or news'], ['jobs', 'A job'], ['property', 'A house, land or rent'], ['loans', 'A loan or credit'], ['other', 'Something else']];

/** What the ad is about. A kind the admin has closed isn't offered; one that was chosen before says so. */
function AboutField({ o, now, hint, set, need }: { o: Options; now: string; hint: string; set: (k: string) => void; need?: boolean }) {
  const shut = o.about?.closed ?? [], open = ABOUT.filter(([k]) => !shut.includes(k));
  return <Field label={`What is this ad about?${need ? ' *' : ''}`} hint={hint}><select value={now} required={need} onChange={e => set(e.target.value)}><option value="">Choose one</option>{open.map(([k, n]) => <option key={k} value={k}>{n}</option>)}
    {now && !open.some(x => x[0] === now) ? <option value={now}>{(ABOUT.find(x => x[0] === now)?.[1] ?? now) + (shut.includes(now) ? ' (closed at the moment)' : '')}</option> : null}</select></Field>;
}
/** On the first step, while the admin asks it of every ad: it must not sit in a part that is folded or skipped. */
export function AboutFirst({ now, set }: { now: string; set: (k: string) => void }) {
  const q = useLoad(loadOptions, []);
  return q.data?.about?.ask ? <AboutField o={q.data} now={now} need hint="Every ad needs this. Ads for jobs, property and loans go to everyone: they can't choose an age or a gender." set={set} /> : null;
}

/** Who it is for: age, women or men, devices and small areas, each only while LoopVib has it on. */
export function PeoplePick({ o, p, set, bg, place }: { o: Options; p: People; set: (p: People) => void; bg?: MapBg | null; /** a circle or map area is chosen already */ place: boolean }) {
  const s = (k: Part) => shows(o, k), limited = o.noAgeGender.includes(p.category), ask = o.about?.ask === true;
  if (!s('age') && !s('gender') && !s('device') && !s('smallZones')) return null;
  const ages = Array.from({ length: 48 }, (_, i) => i + 18);
  return <div data-mscreen="PeoplePick">
    {s('age') || s('gender') ? <>
      {ask ? null : <AboutField o={o} now={p.category} hint="Needed when you choose an age or a gender. Ads for jobs, property and loans can't choose them." set={category => set({ ...p, category })} />}
      {limited ? null : <div className="grid2">
        {s('age') ? <><Field label="Age from"><select value={p.min} onChange={e => set({ ...p, min: +e.target.value, max: Math.max(p.max, +e.target.value) })}>{ages.map(a => <option key={a}>{a}</option>)}</select></Field>
          <Field label="Age up to"><select value={p.max} onChange={e => set({ ...p, max: +e.target.value, min: Math.min(p.min, +e.target.value) })}>{ages.map(a => <option key={a} value={a}>{a === 65 ? '65 and over' : a}</option>)}</select></Field></> : null}
        {s('gender') ? <Field label="Women or men"><select value={p.gender} onChange={e => set({ ...p, gender: e.target.value as People['gender'] })}><option value="">Everybody</option><option value="women">Women</option><option value="men">Men</option></select></Field> : null}</div>}
      {!limited && (p.min > 18 || p.max < 65 || p.gender) ? <p className="muted small">At least {o.minPeople.toLocaleString('en-IN')} people must match, or the ad can't be sent. Only adults who allow personalised ads are counted{p.gender ? ', and only those who told us their gender for ads' : ''}.{p.category ? '' : ' Choose what the ad is about first.'}{p.gender ? ' It can open your website, not a chat, a form or a call.' : ''}</p> : null}</> : null}
    {s('device') ? <fieldset className="field"><legend className="field__label">Devices (none chosen = all)</legend><div className="row">{DEVICES.map(([k, n]) => <label key={k} className="check"><input type="checkbox" checked={p.devices.includes(k)} onChange={e => set({ ...p, devices: e.target.checked ? [...p.devices, k] : p.devices.filter(x => x !== k) })} /> {n}</label>)}</div></fieldset> : null}
    {s('smallZones') && o.radius.enabled ? place ? <p className="muted small">To draw small areas, remove the circle or map area first.</p> : <AreasPick areas={p.areas} max={o.maxZones} set={areas => set({ ...p, areas })} bg={bg} /> : null}
  </div>;
}
function AreasPick({ areas, max, set, bg }: { areas: Area[]; max: number; set: (a: Area[]) => void; bg?: MapBg | null }) {
  const [pts, setPts] = useState<[number, number][]>([]); const [name, setName] = useState('');
  return <fieldset className="field"><legend className="field__label">Small areas you draw (up to {max})</legend>
    {areas.map((a, i) => <p key={i} className="small"><b>{a.name}</b> · {a.points.length} corners <button type="button" className="btn btn--link" onClick={() => set(areas.filter((_, n) => n !== i))}>Remove</button></p>)}
    {areas.length < max ? <><AreaMap bg={bg} mode="polygon" radius={null} corners={pts} onPick={(la, lo) => setPts(x => [...x, [la, lo]])} />
      <Field label="Name of this area"><input value={name} maxLength={40} onChange={e => setName(e.target.value)} placeholder="Near the bus stand" /></Field>
      <div className="row"><button type="button" className="btn" disabled={pts.length < 3} onClick={() => { set([...areas, { name: name.trim() || `Area ${areas.length + 1}`, points: pts }]); setPts([]); setName(''); }}>Add this area</button>
        <button type="button" className="btn btn--link" disabled={!pts.length} onClick={() => setPts([])}>Start over</button><span className="muted small">{pts.length < 3 ? 'Click at least 3 corners.' : `${pts.length} corners`}</span></div></> : null}</fieldset>;
}

const BLANK: Easy = { line: '', photo: null, how: 'circle', circle: null, pins: '', budget: '', days: '7' };

export function EasyAd({ adv }: { adv: Advertiser }) {
  const o = useLoad(readOptions, []);
  if (o.error) return <ErrorBox error={o.error} retry={o.reload} />;      // not read is not the same as turned off
  if (o.loading) return <Loading rows={4} />;
  return shows(o.data, 'easy') ? <EasyForm adv={adv} o={o.data!} /> : <section className="page narrow" data-mscreen="EasyAd"><h1>This page is turned off</h1><p><a className="btn" href="#/campaigns/new">Make a campaign</a></p></section>;
}

function EasyForm({ adv, o }: { adv: Advertiser; o: Options }) {
  const circles = o.radius.enabled; const [from] = useState(takeOffer); const [d, setD] = useState<Easy>({ ...BLANK, ...(from ? { line: from.line, photo: from.photo } : {}), how: circles ? 'circle' : 'pins', budget: String(o.minBudget / 100) });
  const [made, setMade] = useState<{ campaign: Campaign; quote: Quote | null } | null>(null); const [seen, setSeen] = useState(from?.seen ?? ''); const a = useAction(); const up = useAction();
  const set = <K extends keyof Easy>(k: K, v: Easy[K]) => setD(p => ({ ...p, [k]: v }));
  const brands = useLoad(() => adv.needsBrand ? api<{ id: string; name: string; status: string }[]>('/business/brands').then(r => r.filter(b => b.status === 'active')) : Promise.resolve([]), []);
  const pick = (f?: File) => { if (f) void up.run(async () => { const u = await uploadMedia(f); if (u.kind !== 'image') throw new Error('Choose a photo'); setSeen(await readAsDataUrl(f)); set('photo', u.url); }); };
  const allowed = useAllowed().data, [way, setWay] = useState<string | null>(null), now = way ?? firstWay(allowed), giftId = now.startsWith('gift:') ? now.slice(5) : '', rules = now === 'paid' ? null : rulesOf(allowed, giftId), free = rules ? { days: rules.days, giftId } : null;
  const again = useRef(sameTry()).current; const save = () => a.run(async () => { const b = easyBody(d, o, adv.needsBrand === true, free); if ('problem' in b) throw new Error(b.problem); setMade(await api('/business/ads/easy', { method: 'POST', body: again(b.body) })); scrollTo(0, 0); });
  const b = easyBody(d, o, adv.needsBrand === true, free), ready = free ? null : easyReach('body' in b ? b.body : null);
  if (made) return <Ready adv={adv} made={made} photo={d.photo ? seen : null} />;
  return (
    <section className="page narrow" data-mscreen="EasyAd">
      <div className="page__head"><h1>Easy ad</h1><a className="btn btn--link" href="#/campaigns/new">More choices</a></div>
      {shows(o, 'raji') ? <AskRaji fill={f => setD(p => fromRaji(p, f))} /> : null}
      <form onSubmit={e => { e.preventDefault(); void save(); }}>
        <WayPick a={allowed} now={now} pick={id => { setWay(id); const m = id === 'paid' ? 90 : rulesOf(allowed, id.startsWith('gift:') ? id.slice(5) : '')?.days ?? 90; if (Number(d.days) > m) set('days', String(m)); }} />
        <div className="card"><h2>1. Your ad</h2>
          {adv.needsBrand ? <Field label="Brand"><select value={d.brandId ?? ''} onChange={e => set('brandId', e.target.value)}><option value="">Choose a brand</option>{(brands.data ?? []).map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select></Field> : null}
          <Field label="One line about what you offer" hint={`${d.line.length}/80`}><input value={d.line} maxLength={80} onChange={e => set('line', e.target.value)} placeholder="Fresh idli and dosa, open from 6 am" /></Field>
          <RajiLines about={d.line} kind="headline" pick={line => set('line', line)} />
          {d.photo ? <div className="row"><img src={seen} alt="Your ad photo" style={{ width: 140, height: 140, objectFit: 'cover', borderRadius: 12 }} /><button type="button" className="btn btn--link" onClick={() => set('photo', null)}>Remove photo</button></div>
            : <Field label="Photo (you can skip this)"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={up.busy} onChange={e => { pick(e.target.files?.[0]); e.target.value = ''; }} /></Field>}
          <Field label="Your website (you can skip this)" hint={d.photo ? 'Without it, the button opens a chat with you.' : undefined}><input type="url" inputMode="url" maxLength={300} value={d.url ?? ''} onChange={e => set('url', e.target.value)} placeholder="https://" /></Field>
          {up.busy ? <p className="muted small" role="status">Adding the photo…</p> : null}<FormError err={up.err} /></div>
        <div className="card"><h2>2. Where</h2>
          {circles ? <div className="row" role="radiogroup" aria-label="Where to show it"><label className="check"><input type="radio" name="how" checked={d.how === 'circle'} onChange={() => set('how', 'circle')} /> Around a place</label>
            <label className="check"><input type="radio" name="how" checked={d.how === 'pins'} onChange={() => set('how', 'pins')} /> By PIN code</label></div> : null}
          {d.how === 'circle' ? <><RadiusPicker simple r={d.circle} set={r => set('circle', r)} minKm={o.radius.minKm} maxKm={o.radius.maxKm} start={clampKm(3, o.radius.minKm, o.radius.maxKm)} bg={adv.policy?.radius?.map} />
            <p className="muted small">Seen by adults whose PIN code is in this circle, and by adults nearby who allow ads to use their area.</p></>
            : <Field label="PIN codes" hint={`Up to ${o.maxPins}, with a space or comma between them`}><textarea rows={2} inputMode="numeric" value={d.pins} onChange={e => set('pins', e.target.value)} placeholder="600001 600002" /></Field>}</div>
        {shows(o, 'slots') && o.slots.length ? <div className="card"><h2>3. When</h2><SlotPick o={o} ids={d.slots ?? []} set={ids => set('slots', ids)} />{shows(o, 'slotPrices') ? <p className="muted small">The price is for 1,000 times shown.</p> : null}</div> : null}
        <div className="card"><h2>{shows(o, 'slots') && o.slots.length ? 4 : 3}. {free ? 'How long' : 'How much and how long'}</h2>
          <div className="grid2">{free ? null : <Field label="Total budget (₹)" hint={`From ${rupees(o.minBudget)}`}><input inputMode="decimal" value={d.budget} onChange={e => set('budget', e.target.value)} /></Field>}
            <Field label="Days" hint={free ? `At most ${free.days}` : undefined}><input type="number" min={1} max={free?.days ?? 90} value={d.days} onChange={e => set('days', e.target.value)} /></Field></div>
          {free ? <FreeFacts r={rules} /> : <p className="muted small">{shows(o, 'slotPrices') && d.slots?.length ? 'The price for 1,000 times shown is beside the time you chose.' : `${rupees(o.cpm)} for 1,000 times shown.`} You pay only for what is shown.</p>}</div>
        {free ? null : <ReachPanel body={ready} />}
        <FormError err={a.err} />
        <button className="btn btn--primary" disabled={a.busy || up.busy}>{a.busy ? 'Saving…' : free ? 'See my ad' : 'See the price'}</button>
        <p className="muted small">{free ? 'Nothing is sent yet.' : 'Nothing is charged now.'}</p>
      </form>
    </section>);
}

/** RAJI fills the form from the shop's own words and says why; the shop checks it and goes on itself. */
function AskRaji({ fill }: { fill: (f: RajiForm) => void }) {
  const [idea, setIdea] = useState(''); const [why, setWhy] = useState<{ field: string; text: string }[] | null>(null); const a = useAction();
  const go = () => a.run(async () => { const r = await api<{ form: RajiForm; why: { field: string; text: string }[] }>('/rji/ads/draft', { method: 'POST', body: { goal: 'sales', idea: idea.trim(), fill: true } }); fill(r.form); setWhy(r.why); });
  return <div className="card" data-mscreen="AskRaji"><h2>Let RAJI fill this in</h2>
    <Field label="Say what you sell and how much you want to spend"><textarea rows={2} maxLength={600} value={idea} onChange={e => setIdea(e.target.value)} placeholder="I have a tea shop, 500 rupees for 5 days, only in the evening" /></Field>
    <button type="button" className="btn" disabled={a.busy || idea.trim().length < 3} onClick={() => void go()}>{a.busy ? 'Filling…' : 'Fill the form'}</button><FormError err={a.err} />
    {why ? <div role="status"><ul>{why.map((w, i) => <li key={i} className="small">{w.text}</li>)}</ul><p className="muted small">Nothing is saved or sent. Check the form below and change what you like.</p></div> : null}</div>;
}

function Ready({ adv, made, photo }: { adv: Advertiser; made: { campaign: Campaign; quote: Quote | null }; photo: string | null }) {
  const a = useAction(); const { campaign: c, quote: q } = made; const ok = adv.status === 'verified';
  return (
    <section className="page narrow" data-mscreen="EasyAdReady">
      <h1>Your ad is saved</h1>
      <div className="card">{photo ? <img src={photo} alt="" style={{ width: '100%', maxHeight: 260, objectFit: 'cover', borderRadius: 12 }} /> : null}
        <p className="muted small">Sponsored · {adv.businessName}</p><h2>{c.name}</h2>
        {q ? <><dl className="dl">{q.lines.map((l, i) => l.amount == null ? null : <div key={i}><dt>{l.label}</dt><dd>{rupees(l.amount)}</dd></div>)}
          {shownRange(q) ? <div><dt>Times shown (estimate)</dt><dd>{shownRange(q)}</dd></div> : null}</dl>
        {q.problems.map((p, i) => <p key={i} className="form-err">{p}</p>)}</> : <p><b>{c.label ?? 'Free ad'}</b>: you pay nothing.</p>}
        <p className="muted small">LoopVib checks every ad first. The days start when it is approved.</p></div>
      {ok ? null : <div className="notice">Your business is waiting to be verified. You can send this ad after that.</div>}
      <FormError err={a.err} />
      <div className="row">{ok ? <button className="btn btn--primary" disabled={a.busy} onClick={() => void a.run(async () => { await api(`/business/campaigns/${c.id}/submit`, { method: 'POST' }); go(`/campaigns/${c.id}`); })}>{a.busy ? 'Sending…' : 'Send for checking'}</button> : null}
        <a className="btn" href={`#/campaigns/${c.id}`}>Keep as draft</a>{a.err && q ? <a className="btn" href="#/billing">Add money</a> : null}</div>
    </section>);
}

/** Put an ad on hold (also until a time) and run it again. The server counts the held time and moves the end date. */
export function HoldCard({ c, done }: { c: Campaign & { state?: AdState }; done: () => void }) {
  const s = c.state, mode = holdMode(s); const a = useAction(); const [timed, setTimed] = useState(false); const [at, setAt] = useState(''); const [end, setEnd] = useState<'add' | 'keep'>('add');
  if (!s || !mode) return null;
  const send = (what: string, body: Record<string, unknown>) => void a.run(async () => { await api(`/business/campaigns/${c.id}/${what}`, { method: 'POST', body }); setTimed(false); setAt(''); done(); });
  const choice = <fieldset className="field"><legend className="field__label">The end date</legend>
    <label className="check"><input type="radio" name="enddate" checked={end === 'add'} onChange={() => setEnd('add')} /> Add the held days</label>
    <label className="check"><input type="radio" name="enddate" checked={end === 'keep'} onChange={() => setEnd('keep')} /> Keep {when(c.endAt)}</label></fieldset>;
  const later = <><Field label="Start again on (India time)"><input type="datetime-local" value={at} min={toIstInput(Date.now() + 300_000)} onChange={e => setAt(e.target.value)} /></Field>{choice}
    <div className="row"><button className="btn btn--primary" disabled={a.busy || !at} onClick={() => send('hold', { until: fromIstInput(at), endDate: end })}>Hold until then</button><button className="btn btn--link" onClick={() => setTimed(false)}>Back</button></div></>;
  return (
    <div className="card" data-mscreen="HoldCard">
      <h2>{s.label}</h2>
      {mode === 'stopped' ? <><p>{s.reason || 'Ask support to have it looked at.'}</p><a className="btn" href="#/support">Ask support</a></> : null}
      {s.nextAt ? <p>Next: {when(s.nextAt)}</p> : null}
      {mode === 'hold' ? timed ? later : <><p className="muted small">On hold, the ad is not shown and costs nothing.</p><div className="row"><button className="btn" disabled={a.busy} onClick={() => send('hold', {})}>Hold</button>
        <button className="btn" disabled={a.busy} onClick={() => setTimed(true)}>Hold until…</button></div></> : null}
      {mode === 'run' ? <>{s.until ? <p>Starts again {when(s.until)}</p> : null}{s.heldMs != null ? <p className="muted small">On hold for {heldFor(s.heldMs)}.</p> : null}
        {timed ? later : <>{choice}<div className="row"><button className="btn btn--primary" disabled={a.busy} onClick={() => send('run-again', { endDate: end })}>Run again now</button>
          <button className="btn" disabled={a.busy} onClick={() => setTimed(true)}>{s.until ? 'Change the time' : 'Start again later…'}</button></div></>}</> : null}
      <FormError err={a.err} />
    </div>);
}
