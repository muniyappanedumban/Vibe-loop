/* Ads Manager website: ad pictures and short ad videos (features.adPictures and adPictureVideo, both OFF; the server part is backend/app/ad_pictures.py).
   One sentence and the person's own photos become ads. The layouts are the app's (./adpic). A price, offer or place nobody wrote is never added.
   Saving is counted once per ad (POST /maker/use); the price is shown before anything is paid. Drafts are the same ones as in the app. */
import { useEffect, useMemo, useRef, useState, type PointerEvent } from 'react';
import { api, ApiError, mediaSrc, rupees, uploadMedia } from './api';
import { Field, FormError, useAction, useLoad } from './ui';
import { AD_DESIGNS, AD_SIZES, EFFECTS, LOOKS, PHOTOS_MOST, PHOTO_LOOKS, SECONDS, SIZES, adParts, allOps, asText, factsOf, liftOf, markOp, marksOf, newDraftId, pixels, problem, type AdDesign, type AdMark, type AdSize, type AdWords, type Stroke } from './adpic/adPicture';
import { askOf, canMake, leftLine, newIdem, svgOf, type Status } from './adPicturesModel';
import type { Op } from './adpic/designKinds';

type Pic = { url: string; show: string; data: string; look: string; whole: boolean; keep: Stroke[]; drop: Stroke[] };
type Draft = { id: string; text: string; title: string; facts: string[]; price: string; unit: string; shop: string; design: string; colour: string; look: string; whole: boolean; sizes: AdSize[]; effect: string; sec: number; sound: string | null; photos: { url: string; show: string }[] };
type Mark = { mark: AdMark | null; ownAllowed?: boolean; clean: Status | null };
type Found = { designs: { id: string; name: string }[]; ads: { id: string; campaignId: string; title: string }[] };
const EMPTY = { title: '', facts: '', price: '', unit: '', shop: '' };

const readData = (b: Blob) => new Promise<string>((ok, no) => { const f = new FileReader(); f.onload = () => ok(String(f.result)); f.onerror = () => no(new Error('The photo could not be read.')); f.readAsDataURL(b); });
async function dataOf(url: string): Promise<string> { const r = await fetch(mediaSrc(url)); if (!r.ok) throw new ApiError('The photo could not be loaded. Please try again.', r.status); return readData(await r.blob()); }
/** SVG text to PNG (base64, no data: in front), drawn in this browser. */
async function pngOf(svg: string, px: { width: number; height: number }): Promise<string> {
  const img = new Image(); const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
  try { await new Promise((ok, no) => { img.onload = ok; img.onerror = () => no(new Error('The picture could not be made. Please try again.')); img.src = url; });
    const c = document.createElement('canvas'); c.width = px.width; c.height = px.height; c.getContext('2d')!.drawImage(img, 0, 0, px.width, px.height); return c.toDataURL('image/png').split(',')[1]!; }
  finally { URL.revokeObjectURL(url); }
}
function download(b64: string, name: string, mime: string) {
  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); const url = URL.createObjectURL(new Blob([bytes], { type: mime })); const a = document.createElement('a');
  a.href = url; a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
const Pick = <T extends string | number>({ name, of, value, onPick }: { name: string; of: readonly (readonly [T, string])[]; value: T; onPick: (v: T) => void }) =>
  <div className="adpic__pick" role="group" aria-label={name}><span className="small muted">{name}</span><div className="row">{of.map(([k, label]) => <button key={k} type="button" className={'btn btn--sm' + (value === k ? ' btn--primary' : '')} aria-pressed={value === k} onClick={() => onPick(k)}>{label}</button>)}</div></div>;

export function AdPictures() {
  const maker = useLoad(() => api<{ adpic?: Status; advid?: Status }>('/maker'), []); const on = maker.data?.adpic?.on === true, vid = maker.data?.advid?.on === true;
  if (maker.loading && !maker.data) return <section className="page"><h1>Ad pictures</h1><p className="muted">Loading…</p></section>;
  if (!maker.data) return <section className="page"><h1>Ad pictures</h1><FormError err={maker.error?.message ?? 'Could not load'} /><button className="btn" onClick={maker.reload}>Try again</button></section>;
  if (!on) return <section className="page"><h1>Ad pictures</h1><p className="muted">Ad pictures aren’t open right now.</p></section>;
  return <Maker pic={maker.data.adpic!} vid={vid ? maker.data.advid! : null} reload={maker.reload} />;
}

function Maker({ pic: picStatus, vid, reload }: { pic: Status; vid: Status | null; reload: () => void }) {
  const [text, setText] = useState(''), [f, setF] = useState(EMPTY), [open, setOpen] = useState(false), [msg, setMsg] = useState('');
  const [pics, setPics] = useState<Pic[]>([]), [at, setAt] = useState(0), [design, setDesign] = useState<AdDesign>('shelf'), [colour, setColour] = useState('sky'), [size, setSize] = useState<AdSize>('post');
  const [effect, setEffect] = useState('drop'), [sec, setSec] = useState(6), [sound, setSound] = useState(''), [voice, setVoice] = useState<{ url: string; name: string } | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]), [q, setQ] = useState(''), [found, setFound] = useState<Found | null>(null), [ask, setAsk] = useState<{ paise: number; balancePaise: number; go: () => void } | null>(null);
  const draft = useRef(newDraftId()); const idem = useRef({ adpic: newIdem(), advid: newIdem() }); const counted = useRef({ adpic: false, advid: false }); const a = useAction();
  const sounds = useLoad(() => (vid ? api<{ items: { id: string; title: string; source: string }[] }>('/sounds').then(r => r.items.filter(x => x.source === 'library').slice(0, 12)) : Promise.resolve([])), [!!vid]);
  const loadDrafts = () => api<{ items: Draft[] }>('/ads/pictures/drafts').then(r => setDrafts(r.items), () => {});
  useEffect(() => { void loadDrafts(); }, []);

  const words: AdWords = useMemo(() => ({ ...f, facts: factsOf(f.facts) }), [f]); const pic = pics[Math.min(at, pics.length - 1)] as Pic | undefined; const { w, h } = SIZES[size];
  // The mark at the bottom: LoopVib's, or the shop's own words when the admin allows them. Taken off for one ad, it stays off for every size and the video of that ad.
  const [wm, setWm] = useState<Mark | null>(null), [own, setOwn] = useState(false), [bare, setBare] = useState(false); const adId = useRef(newIdem()); const ownWords = own ? f.shop.trim() : '';
  useEffect(() => { let live = true; const t = setTimeout(() => api<Mark>(`/ads/pictures/mark?own=${encodeURIComponent(ownWords)}`).then(x => { if (live) setWm(x); }, () => {}), ownWords ? 600 : 0); return () => { live = false; clearTimeout(t); }; }, [ownWords]);
  const mark = bare ? null : wm?.mark ?? null, markSrc = mark ? `data:image/png;base64,${mark.png}` : null;
  const partsOf = (s: AdSize, photo: boolean) => adParts(s, design, colour, words, photo, liftOf(s, mark));
  const draw = (s: AdSize, ops: Op[], photo?: string, px = pixels(s)) => pngOf(svgOf(ops, SIZES[s].w, SIZES[s].h, photo, px, markSrc), px);
  const whole = (s: AdSize, p?: Pic, px?: { width: number; height: number }) => draw(s, [...allOps(partsOf(s, !!p)), ...markOp(s, mark)], p?.data, px);
  const preview = useMemo(() => 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svgOf([...allOps(partsOf(size, !!pic)), ...markOp(size, mark)], w, h, pic?.data, undefined, markSrc)), [size, design, colour, words, pic?.data, mark]);
  const no = problem(words);
  /** Another ad: the next save counts again. */
  const fresh = () => { idem.current = { adpic: newIdem(), advid: newIdem() }; counted.current = { adpic: false, advid: false }; setAsk(null); adId.current = newIdem(); setBare(false); };

  const readIt = () => a.run(async () => { setMsg(''); const r = await api<AdWords>('/ads/pictures/read', { method: 'POST', body: { text: text.trim() } }); setF({ title: r.title, facts: r.facts.join(', '), price: r.price, unit: r.unit, shop: r.shop || f.shop }); setOpen(true); fresh(); });
  const make = async (p: Omit<Pic, 'show' | 'data'>): Promise<Pic> => { const show = p.whole && p.look === 'plain' ? p.url
    : (await api<{ show: string }>('/ads/pictures/cut', { method: 'POST', body: { url: p.url, look: p.look, whole: p.whole, keep: marksOf(p.keep), drop: marksOf(p.drop) } })).show; return { ...p, show, data: await dataOf(show) }; };
  const change = (n: Partial<Pic>) => a.run(async () => { if (!pic) return; setMsg(''); const x = await make({ ...pic, ...n }); setPics(l => l.map(y => (y === pic ? x : y))); });
  const add = (file?: File) => file && a.run(async () => { setMsg(''); const u = await uploadMedia(file); if (u.kind !== 'image') throw new ApiError('Choose a photo', 400);
    const p = { url: u.url.split('?')[0]!, look: 'plain', whole: false, keep: [], drop: [] }; let x: Pic;
    try { x = await make(p); } catch (e) { if (!(e instanceof ApiError) || e.status !== 422) throw e; x = await make({ ...p, whole: true }).catch(async () => ({ ...p, whole: true, show: u.url, data: await readData(file) })); setMsg('Nothing stood out in this photo, so the whole photo is used.'); }
    setPics(l => [...l, x].slice(0, PHOTOS_MOST)); setAt(pics.length); fresh(); });

  /** Counts this ad once, then does the work; a retry of the same ad costs nothing. A price is asked first. */
  const counting = (tool: 'adpic' | 'advid', work: () => Promise<void>, pay?: number): Promise<unknown> => a.run(async () => { setMsg('');
    if (!counted.current[tool]) {
      try { await api('/maker/use', { method: 'POST', body: { tool, idem: idem.current[tool], ...(pay ? { payPaise: pay } : {}) } }); }
      catch (e) { const p = e instanceof ApiError ? askOf(e.status, e.detail) : null; if (p) { setAsk({ ...p, go: () => void counting(tool, work, p.paise) }); return; } if (e instanceof ApiError && e.status === 409) idem.current[tool] = newIdem(); throw e; }
      counted.current[tool] = true; setAsk(null); reload(); }
    await work(); });
  /** One ad without the mark: counted or paid once for every size and its video; the price is asked first. */
  const unmark = (pay?: number): Promise<unknown> => a.run(async () => { setMsg('');
    try { const r = await api<{ clean: Status | null }>('/ads/pictures/unmark', { method: 'POST', body: { idem: adId.current, ...(pay ? { payPaise: pay } : {}) } }); setBare(true); setAsk(null); if (r.clean) setWm(x => x && { ...x, clean: r.clean }); }
    catch (e) { const p = e instanceof ApiError ? askOf(e.status, e.detail) : null; if (!p) throw e; setAsk({ ...p, go: () => void unmark(p.paise) }); } });
  const savePng = (sizes: readonly AdSize[]) => counting('adpic', async () => { for (const s of sizes) download(await whole(s, pic), `ad-${s}.png`, 'image/png'); setMsg(sizes.length > 1 ? `${sizes.length} pictures saved` : 'Picture saved'); });
  const savePdf = () => counting('adpic', async () => { const r = await api<{ pdf: string }>('/maker/design/pdf', { method: 'POST', body: { kind: 'adpic', png: await whole(size, pic) } }); download(r.pdf, 'ad-picture.pdf', 'application/pdf'); setMsg('Poster saved as a PDF'); });
  const saveVideo = () => counting('advid', async () => { const px = { width: w, height: h }; const body: Record<string, unknown> = { size, effect, sec, ad: adId.current, own: ownWords, ...(sound ? { sound } : {}), ...(voice ? { voice: voice.url } : {}) };
    if (pics.length > 1) { const pages: string[] = []; for (const p of pics) pages.push(await draw(size, allOps(partsOf(size, true)), p.data, px)); body.pages = pages; }
    else { const parts = partsOf(size, !!pic), layers: Record<string, string> = {}; for (const k of ['base', 'photo', 'words', 'price'] as const) if (parts[k].length) layers[k] = await draw(size, parts[k], pic?.data, px); body.layers = layers; }
    const v = await api<{ mp4: string; seconds: number; sound: boolean; soundCredit?: string | null }>('/ads/pictures/video', { method: 'POST', body }); download(v.mp4, `ad-${size}.mp4`, 'video/mp4');
    setMsg(`Video saved: ${v.seconds} seconds, ${v.sound ? 'with sound' : 'no sound'}${v.soundCredit ? `. Sound: ${v.soundCredit}` : ''}`); });

  const keepDraft = () => a.run(async () => { await api(`/ads/pictures/drafts/${draft.current}`, { method: 'PUT', body: { text, ...f, facts: words.facts, design, colour, look: pic?.look ?? '', whole: pic?.whole ?? false, sizes: [size], effect, sec, sound: sound || null, photos: pics.map(p => p.url) } }); setMsg('Kept. You can go on later, here or in the app.'); await loadDrafts(); });
  const openDraft = (d: Draft) => a.run(async () => { setMsg(''); draft.current = d.id; fresh(); setText(d.text); setF({ title: d.title, facts: d.facts.join(', '), price: d.price, unit: d.unit, shop: d.shop }); setOpen(true);
    if (AD_DESIGNS.some(x => x.key === d.design)) setDesign(d.design as AdDesign); setColour(d.colour || 'sky'); if (d.sizes[0]) setSize(d.sizes[0]); if (EFFECTS.some(e => e[0] === d.effect)) setEffect(d.effect); setSec(d.sec); setSound(d.sound ?? '');
    const l: Pic[] = []; for (const p of d.photos) { const x = { url: p.url, look: d.look || 'plain', whole: d.whole, keep: [], drop: [] }; l.push(await make(x).catch(async () => ({ ...x, whole: true, look: 'plain', show: p.show, data: await dataOf(p.show) }))); } setPics(l); setAt(0); });
  const dropDraft = (id: string) => a.run(async () => { await api(`/ads/pictures/drafts/${id}`, { method: 'DELETE' }); setDrafts(l => l.filter(d => d.id !== id)); });
  const search = () => a.run(async () => setFound(await api<Found>(`/ads/pictures/find?q=${encodeURIComponent(q.trim())}`)));
  const addVoice = (file?: File) => file && a.run(async () => { const u = await uploadMedia(file); if (u.kind !== 'audio') throw new ApiError('Choose a voice recording', 400); setVoice({ url: u.url.split('?')[0]!, name: file.name }); });
  const type = (k: keyof typeof EMPTY, label: string, max: number) => <Field label={label}><input value={f[k]} maxLength={max} onChange={e => setF(x => ({ ...x, [k]: e.target.value }))} /></Field>;

  return <section data-mscreen="AdPictures" className="page adpic">
    <h1>Ad pictures</h1><p className="muted">Your words and your photo. We never add a price or an offer.</p>
    {drafts.length > 0 && !open && <div className="card"><h2>Go on with</h2>{drafts.slice(0, 5).map(d => <div key={d.id} className="row"><button className="btn btn--sm" disabled={a.busy} onClick={() => openDraft(d)}>{d.title || d.text || 'Ad picture'}</button><button className="btn btn--sm" disabled={a.busy} aria-label={`Delete ${d.title || 'this draft'}`} onClick={() => dropDraft(d.id)}>Delete</button></div>)}</div>}
    <div className="card"><Field label="Say what you sell, in one sentence"><textarea rows={2} maxLength={300} value={text} placeholder="Idli batter, fresh at 6 am, ₹45 a litre, Selvi Foods" onChange={e => setText(e.target.value)} /></Field>
      <div className="row"><button className="btn btn--primary" disabled={a.busy || text.trim().length < 4} onClick={readIt}>Make my ad</button>{!open && <button className="btn" onClick={() => setOpen(true)}>Write it by hand</button>}</div></div>
    <FormError err={a.err} />{msg && <p role="status">{msg}</p>}
    {open && <div className="adpic__cols">
      <div className="adpic__show"><img src={preview} alt={`Your ad: ${asText(words).replace(/\n/g, ', ')}`} style={{ aspectRatio: `${w} / ${h}`, opacity: a.busy ? 0.6 : 1 }} />
        <Pick name="Size" of={AD_SIZES.map(s => [s, `${SIZES[s].name} ${SIZES[s].use}`] as const)} value={size} onPick={setSize} />
        <Pick name="Design" of={AD_DESIGNS.map(d => [d.key, d.name] as const)} value={design} onPick={setDesign} />
        <Pick name="Colour" of={LOOKS.map(l => [l.key, l.name] as const)} value={colour} onPick={setColour} /></div>
      <div>
        <div className="card"><h2>Words</h2>{type('title', 'What you sell', 60)}{type('facts', 'Facts, with commas between', 240)}{type('price', 'Price', 24)}{type('unit', 'For how much', 24)}{type('shop', 'Shop name', 40)}</div>
        <div className="card"><h2>Photos</h2>
          {pics.length > 0 && <div className="row">{pics.map((p, i) => <button key={p.url + i} type="button" className={'adpic__thumb' + (p === pic ? ' on' : '')} aria-label={`Photo ${i + 1}`} aria-pressed={p === pic} onClick={() => setAt(i)}><img src={p.data} alt="" /></button>)}</div>}
          {pics.length < PHOTOS_MOST && <Field label={pics.length ? 'Add another photo' : 'Add a photo of your own'}><input type="file" accept="image/jpeg,image/png,image/webp" disabled={a.busy} onChange={e => { void add(e.target.files?.[0]); e.target.value = ''; }} /></Field>}
          {pic && <><Pick name="Look" of={PHOTO_LOOKS} value={pic.look} onPick={look => change({ look })} />
            <label className="check"><input type="checkbox" checked={pic.whole} disabled={a.busy} onChange={e => change({ whole: e.target.checked })} /> Use the whole photo</label>
            {!pic.whole && <TouchUp key={pic.url} pic={pic} busy={a.busy} onDone={change} />}
            <button className="btn btn--sm" disabled={a.busy} onClick={() => { setPics(l => l.filter(x => x !== pic)); setAt(0); fresh(); }}>Remove this photo</button></>}</div>
        {wm?.mark && <div className="card"><h2>Mark on the picture</h2>{bare ? <p className="muted">No mark on this ad, in any size or in its video.</p> : <>
          {wm.ownAllowed && f.shop.trim() && <label className="check"><input type="checkbox" checked={own} onChange={e => setOwn(e.target.checked)} /> Show my shop’s name instead of LoopVib</label>}
          {wm.clean ? <><button className="btn btn--sm" disabled={a.busy || !!ask || !canMake(wm.clean)} onClick={() => unmark()}>Take the mark off this ad</button><p className="muted small">{leftLine(wm.clean, rupees)}</p></> : <p className="muted small">A small mark stays at the bottom.</p>}</>}</div>}
        <div className="card"><h2>Save</h2><p className="muted small">{leftLine(picStatus, rupees)}</p>{no && <p className="muted">{no}</p>}
          <div className="row"><button className="btn btn--primary" disabled={a.busy || !!no || !!ask || !(counted.current.adpic || canMake(picStatus))} onClick={() => savePng([size])}>Save picture</button>
            <button className="btn" disabled={a.busy || !!no || !!ask || !(counted.current.adpic || canMake(picStatus))} onClick={() => savePng(AD_SIZES)}>Save all four sizes</button>
            <button className="btn" disabled={a.busy || !!no || !!ask || !(counted.current.adpic || canMake(picStatus))} onClick={savePdf}>Save as a poster (PDF)</button>
            <button className="btn" disabled={a.busy} onClick={keepDraft}>Keep for later</button></div>
          {ask && <div role="status"><p>This one costs {rupees(ask.paise)}. Your credits: {rupees(ask.balancePaise)}{ask.balancePaise < ask.paise ? ', which is not enough' : ''}.</p><div className="row">{ask.balancePaise >= ask.paise && <button className="btn btn--primary" disabled={a.busy} onClick={ask.go}>Pay {rupees(ask.paise)}</button>}<button className="btn" onClick={() => setAsk(null)}>Not now</button></div></div>}</div>
        {vid && <div className="card"><h2>Short video</h2><p className="muted small">{leftLine(vid, rupees)}{pics.length > 1 ? ` Your ${pics.length} photos are shown one after another.` : ''}</p>
          <Pick name="Movement" of={EFFECTS} value={effect} onPick={setEffect} /><Pick name="Seconds" of={SECONDS.map(s => [s, String(s)] as const)} value={sec} onPick={setSec} />
          <Field label="Sound"><select value={sound} onChange={e => setSound(e.target.value)}><option value="">No sound</option>{(sounds.data ?? []).map(s => <option key={s.id} value={s.id}>{s.title}</option>)}</select></Field>
          {voice ? <p>{voice.name} <button className="btn btn--sm" onClick={() => setVoice(null)}>Remove</button></p> : <Field label="Your voice (a recording)"><input type="file" accept="audio/*" disabled={a.busy} onChange={e => { void addVoice(e.target.files?.[0]); e.target.value = ''; }} /></Field>}
          <button className="btn btn--primary" disabled={a.busy || !!no || !!ask || !(counted.current.advid || canMake(vid))} onClick={saveVideo}>Save video</button></div>}
      </div></div>}
    <div className="card"><h2>Find an older ad or a ready design</h2><div className="row"><input aria-label="Search your ads and designs" maxLength={60} value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') void search(); }} /><button className="btn" disabled={a.busy} onClick={search}>Search</button></div>
      {found && (found.ads.length + found.designs.length === 0 ? <p className="muted">Nothing found.</p> : <ul>{found.ads.map(x => <li key={x.id}><a href={`#/campaigns/${x.campaignId}`}>{x.title || 'Ad'}</a></li>)}{found.designs.map(x => <li key={x.id}>{x.name} <span className="muted small">ready design, opens in the app</span></li>)}</ul>)}</div>
  </section>;
}

/** Paint over what to keep or take away; the server cuts the photo again with these marks. */
function TouchUp({ pic, busy, onDone }: { pic: Pic; busy: boolean; onDone: (p: Partial<Pic>) => void }) {
  const [mode, setMode] = useState<'' | 'keep' | 'drop'>(''), [line, setLine] = useState<number[]>([]), [src, setSrc] = useState(''), [wide, setWide] = useState({ w: 1, h: 1 }); const box = useRef<HTMLDivElement>(null);
  useEffect(() => { let live = true; if (mode && !src) dataOf(pic.url).then(d => live && setSrc(d), () => {}); return () => { live = false; }; }, [mode, src, pic.url]);
  const pt = (e: PointerEvent) => { const r = box.current!.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), Math.min(1, Math.max(0, (e.clientY - r.top) / r.height))]; };
  const end = () => { if (mode && line.length > 1) onDone({ [mode]: [...pic[mode], { points: line, size: 0.03 }] }); setLine([]); };
  const unit = Math.max(wide.w, wide.h);
  return <div className="adpic__touch"><div className="row"><button type="button" className={'btn btn--sm' + (mode === 'keep' ? ' btn--primary' : '')} aria-pressed={mode === 'keep'} onClick={() => setMode(m => (m === 'keep' ? '' : 'keep'))}>Paint what to keep</button>
    <button type="button" className={'btn btn--sm' + (mode === 'drop' ? ' btn--primary' : '')} aria-pressed={mode === 'drop'} onClick={() => setMode(m => (m === 'drop' ? '' : 'drop'))}>Paint what to take away</button>
    {(pic.keep.length > 0 || pic.drop.length > 0) && <button type="button" className="btn btn--sm" disabled={busy} onClick={() => onDone({ keep: [], drop: [] })}>Undo touch-up</button>}</div>
    {mode && src && <div ref={box} className="magicpic__area" onPointerDown={e => { if (busy) return; e.currentTarget.setPointerCapture(e.pointerId); setLine(pt(e)); }} onPointerMove={e => { if (line.length) setLine(l => [...l, ...pt(e)]); }} onPointerUp={end} onPointerCancel={() => setLine([])}>
      <img src={src} alt="Your photo, to paint on" draggable={false} onLoad={e => setWide({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })} />
      <svg viewBox={`0 0 ${wide.w} ${wide.h}`} className="adpic__paint" aria-hidden="true"><polyline points={line.map((n, i) => n * (i % 2 ? wide.h : wide.w)).join(' ')} fill="none" stroke={mode === 'keep' ? '#2F6BFF' : '#E4572E'} strokeOpacity={0.6} strokeWidth={unit * 0.06} strokeLinecap="round" strokeLinejoin="round" /></svg></div>}</div>;
}
