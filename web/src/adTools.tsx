// Four tools for a business on the Ads website (owner's yes 16 Dec): offer maker, festival planner, reach estimate, two versions. Each shows only while GET /business/ads/options says so.
import { useState } from 'react';
import { api, rupees, uploadMedia } from './api';
import { awayText, canPlan, dateText, noReach, offerLine, offerProblem, offerTitle, offerWords, peopleText, postTime, stepTitle, stepWords, tapsText, testText, type Festival, type Offer, type Reach, type Versions } from './adToolsModel';
import { readAsDataUrl } from './creativeTools';
import { go } from './router';
import { loadOptions, readOptions } from './shop';
import { shows } from './shopModel';
import { ErrorBox, Field, FormError, Gate, Loading, useAction, useLoad } from './ui';

const Closed = ({ title }: { title: string }) => <section className="page narrow"><h1>{title}</h1><p className="muted">This page is turned off.</p></section>;
/** What the offer maker hands to the easy ad: kept in memory only, used once. */
let handed: { line: string; photo: string | null; seen: string } | null = null;
export const takeOffer = () => { const x = handed; setTimeout(() => { handed = null; }, 0); return x; };

type Photo = { url: string; seen: string };
function PhotoPick({ photo, set }: { photo: Photo | null; set: (p: Photo | null) => void }) {
  const up = useAction(); const pick = (f?: File) => { if (f) void up.run(async () => { const u = await uploadMedia(f); if (u.kind !== 'image') throw new Error('Choose a photo'); set({ url: u.url, seen: await readAsDataUrl(f) }); }); };
  return <><Field label={photo ? 'Change the photo' : 'Your photo'}><input type="file" accept="image/jpeg,image/png,image/webp" disabled={up.busy} onChange={e => { pick(e.target.files?.[0]); e.target.value = ''; }} /></Field>
    {up.busy ? <p className="muted small" role="status">Adding the photo…</p> : null}<FormError err={up.err} /></>;
}

export function OfferMaker() {
  const o = useLoad(readOptions, []); const [f, setF] = useState<Offer>({ what: '', price: '', until: '' }), [photo, setPhoto] = useState<Photo | null>(null), [tried, setTried] = useState(false), [posted, setPosted] = useState<string | null>(null); const a = useAction();
  if (o.loading) return <Loading rows={4} />; if (o.error) return <section className="page narrow"><h1>Make an offer</h1><ErrorBox error={o.error} retry={o.reload} /></section>; if (!shows(o.data, 'offer')) return <Closed title="Make an offer" />;
  const no = offerProblem(f, !!photo), set = (x: Partial<Offer>) => { setF({ ...f, ...x }); setPosted(null); };
  const post = () => { setTried(true); if (!no) void a.run(async () => { let id = posted; if (!id) { id = (await api<{ id: string }>('/posts', { method: 'POST', body: { kind: 'photo', text: offerLine(f), mediaUrl: photo!.url, audience: 'public' } })).id; setPosted(id); } /* trying again adds the words; it never posts twice */ await api(`/posts/${id}/canvas`, { method: 'PUT', body: { stickers: offerWords(f) } }); }); };
  const ad = () => { setTried(true); if (!no) { handed = { line: offerLine(f), photo: photo!.url, seen: photo!.seen }; go('/easy'); } };
  return <section className="page narrow" data-mscreen="OfferMaker"><h1>Make an offer</h1><p className="muted">A photo and a price become a poster, a post and an ad.</p>
    {photo ? <div className="card" style={{ position: 'relative', padding: 0, overflow: 'hidden' }}><img src={photo.seen} alt="Your offer" style={{ width: '100%', maxHeight: 420, objectFit: 'cover', display: 'block' }} />
      {no ? null : <div style={{ position: 'absolute', left: 0, right: 0, bottom: 0, padding: '48px 16px 20px', textAlign: 'center', color: '#fff', background: 'linear-gradient(transparent, rgba(0,0,0,.7))' }}><b style={{ fontSize: 28 }}>{offerTitle(f)}</b>{f.until.trim() ? <div>Until {f.until.trim()}</div> : null}</div>}</div> : null}
    <div className="card"><PhotoPick photo={photo} set={p => { setPhoto(p); setPosted(null); }} />
      <div className="grid2"><Field label="What is it?"><input value={f.what} maxLength={40} placeholder="Ghee dosa" onChange={e => set({ what: e.target.value })} /></Field>
        <Field label="Price in rupees"><input value={f.price} inputMode="decimal" maxLength={10} placeholder="60" onChange={e => set({ price: e.target.value })} /></Field></div>
      <Field label="Until (you can skip this)" hint="Write the date, not “today”: the post is still there tomorrow."><input value={f.until} maxLength={24} placeholder="20 December, 6 pm" onChange={e => set({ until: e.target.value })} /></Field>
      <p className="muted small">Use your own photo and a price you will honour. The post stays up after the offer ends until you delete it.</p>
      {tried && no ? <p className="form-err" role="alert">{no}</p> : null}<FormError err={a.err} />
      <div className="row"><button className="btn btn--primary" disabled={a.busy || (!!posted && !a.err)} onClick={post}>{a.busy ? 'Posting…' : posted ? (a.err ? 'Try again' : 'Posted') : 'Post on Glow'}</button>{shows(o.data, 'easy') ? <button className="btn" disabled={a.busy} onClick={ad}>Make an ad</button> : null}</div>
      {posted && !a.err ? <p role="status">It is on Glow now. Stories are made in the app.</p> : null}</div></section>;
}

export function FestivalPlanner() {
  const o = useLoad(readOptions, []), geo = useLoad(() => api<{ code: string; name: string }[]>('/geo/states').catch(() => []), []); const [state, setState] = useState(''), [open, setOpen] = useState<string | null>(null); const on = shows(o.data, 'festival');
  const q = useLoad(() => on ? api<{ items: Festival[] }>(`/business/festivals?state=${encodeURIComponent(state)}`) : Promise.resolve({ items: [] as Festival[] }), [state, on]);
  if (o.loading) return <Loading rows={4} />; if (o.error) return <section className="page narrow"><h1>Festival planner</h1><ErrorBox error={o.error} retry={o.reload} /></section>; if (!on) return <Closed title="Festival planner" />;
  return <section className="page narrow" data-mscreen="FestivalPlanner"><h1>Festival planner</h1><p className="muted">Ready plans for Indian festivals. Our team checks each date before it appears here. Dates that follow the moon can still move by a day.</p>
    <Field label="State"><select value={state} onChange={e => { setState(e.target.value); setOpen(null); }}><option value="">All of India</option>{(geo.data ?? []).map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></Field>
    <Gate q={q}>{d => d.items.length ? <>{d.items.map(f => <article key={f.id} className="card"><div className="row"><div style={{ flex: 1 }}><h2 style={{ margin: 0 }}>{f.name}</h2><p className="muted small">{dateText(f.date)} · {awayText(f.daysAway)}</p></div>
      <button className="btn" aria-expanded={open === f.id} onClick={() => setOpen(open === f.id ? null : f.id)}>{open === f.id ? 'Close' : 'Plan'}</button></div>{open === f.id ? <Plan f={f} /> : null}</article>)}</> : <p className="muted">No checked festival dates for this state yet.</p>}</Gate></section>;
}

function Plan({ f }: { f: Festival }) {
  const max = useLoad(() => api<{ maxDays: number }>('/posts/scheduled').then(r => r.maxDays).catch(() => 30), []); const [w, setW] = useState<Record<string, string>>(() => Object.fromEntries(f.steps.map(s => [s.step, stepWords(s, f.name)]))), [off, setOff] = useState<string[]>([]), [made, setMade] = useState<string[]>([]), [photo, setPhoto] = useState<Photo | null>(null); const a = useAction();
  const can = (s: Festival['steps'][number]) => canPlan(s, max.data ?? 30), todo = f.steps.filter(s => can(s) && !off.includes(s.step) && !made.includes(s.step) && w[s.step].trim());
  const make = () => a.run(async () => { for (const s of todo) { await api('/posts', { method: 'POST', body: { kind: photo ? 'photo' : 'thought', text: w[s.step].trim(), audience: 'public', ...(photo ? { mediaUrl: photo.url } : {}), publishAt: postTime(s.date) } }); setMade(x => [...x, s.step]); } });
  return <div>{f.steps.map(s => <div key={s.step} style={{ marginTop: 12 }}><label className="check"><input type="checkbox" disabled={!can(s) || made.includes(s.step)} checked={can(s) && !off.includes(s.step)} onChange={e => setOff(x => e.target.checked ? x.filter(k => k !== s.step) : [...x, s.step])} /> <b>{stepTitle(s)}</b>, {dateText(s.date)}</label>
      {made.includes(s.step) ? <p className="small" role="status">Planned for 10 in the morning.</p> : s.past ? <p className="muted small">This day has passed.</p> : !can(s) ? <p className="muted small">You can plan this one later: posts are planned at most {max.data ?? 30} days ahead.</p>
        : off.includes(s.step) ? null : <textarea aria-label={`Words: ${stepTitle(s)}`} rows={2} maxLength={300} value={w[s.step]} onChange={e => setW({ ...w, [s.step]: e.target.value })} />}</div>)}
    {photo ? <img src={photo.seen} alt="Your photo" style={{ width: 140, height: 140, objectFit: 'cover', borderRadius: 12, marginTop: 12 }} /> : null}<PhotoPick photo={photo} set={setPhoto} /><FormError err={a.err} />
    <button className="btn btn--primary" disabled={a.busy || !todo.length} onClick={() => void make()}>{a.busy ? 'Planning…' : 'Make these posts'}</button></div>;
}

/** Before paying: a range and the most it can cost. body = what the price estimate is asked with. */
export function ReachPanel({ body }: { body: object | null }) {
  const key = body ? JSON.stringify(body) : ''; const o = useLoad(loadOptions, []), on = shows(o.data, 'reach');
  const q = useLoad(() => on && key ? api<Reach>('/business/campaigns/reach', { method: 'POST', body: JSON.parse(key) }).catch(() => null) : Promise.resolve(null), [on, key]);
  if (!on || !q.data) return null; const r = q.data, p = peopleText(r);
  return <div className="card" data-mscreen="ReachPanel" aria-live="polite"><h3>How many may see it?</h3>{p ? null : <p className="muted">{noReach(r.why)}</p>}
    <dl className="dl">{p ? <div><dt>People who may see it</dt><dd className="estimate">{p}</dd></div> : null}<div><dt>Days</dt><dd>{r.days}</dd></div><div><dt>Most you will pay</dt><dd>{rupees(r.most)}</dd></div></dl><p className="muted small">An estimate, not a promise.</p></div>;
}

export function VersionsCard({ id }: { id: string }) {
  const url = `/business/campaigns/${encodeURIComponent(id)}/two-versions`; const q = useLoad(async () => shows(await loadOptions(), 'versions') ? api<Versions>(url) : null, [id]); const [two, setTwo] = useState<string[]>([]), [days, setDays] = useState(5); const a = useAction();
  const v = q.data; if (!v) return null; const t = v.test; const send = (path: string, body: object) => a.run(async () => { await api(path, { method: 'POST', body }); setTwo([]); q.reload(); });
  return <div className="card" data-mscreen="VersionsCard"><h3>Try two versions</h3>
    {t ? <div aria-live="polite">{t.status === 'running' ? <p className="muted small">Day {t.day} of {t.days}</p> : null}{t.versions.map(x => <div key={x.id}><b>{x.key}: {x.title || 'Ad without a title'}</b>{tapsText(x) ? <><meter min={0} max={Math.max(1, ...t.versions.map(y => y.taps ?? 0))} value={x.taps ?? 0} style={{ display: 'block', width: '100%' }} aria-label={`Version ${x.key}`} /><p className="small">{tapsText(x)}</p></> : null}</div>)}<p>{testText(t)}</p></div> : null}
    {t && t.status !== 'ended' ? <div className="row">{t.status === 'running' ? t.versions.filter(x => x.live).map(x => <button key={x.id} className={`btn${t.ahead === x.key ? ' btn--primary' : ''}`} disabled={a.busy} onClick={() => send(`${url}/use`, { use: x.id })}>Use {x.key} now</button>) : null}
      <button className="btn" disabled={a.busy} onClick={() => send(`${url}/end`, {})}>{t.status === 'running' ? 'Stop the test' : 'Show all my ads again'}</button></div>
      : v.ads.length >= 2 ? <><fieldset><legend className="small">Choose two of your approved ads. Each person sees only one of them.</legend>{v.ads.map(x => <label key={x.id} className="check"><input type="checkbox" checked={two.includes(x.id)} disabled={two.length === 2 && !two.includes(x.id)} onChange={e => setTwo(e.target.checked ? [...two, x.id] : two.filter(y => y !== x.id))} /> {x.title || x.format}</label>)}</fieldset>
        <Field label="Days"><select value={days} onChange={e => setDays(+e.target.value)}>{[3, 5, 7, 14].filter(n => n <= v.maxDays).map(n => <option key={n}>{n}</option>)}</select></Field>
        <button className="btn btn--primary" disabled={a.busy || two.length !== 2} onClick={() => send(url, { a: two[0], b: two[1], days })}>Start the test</button></>
      : <p className="muted">You need two approved ads in this campaign. Add a second one, and you can compare them.</p>}<FormError err={a.err} /></div>;
}
