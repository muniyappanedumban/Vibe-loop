/* Ads Manager website: make an ad picture (features.magicEdit and the admin's "ads" place, both OFF). Choose a photo of your own, remove things, add
   words in a font and style, and save it in several sizes. The server draws the result; every saved picture is reviewed like any other ad. */
import { useEffect, useRef, useState, type CSSProperties, type PointerEvent } from 'react';
import { api, API_URL, ApiError, getToken, mediaSrc, rupees, uploadMedia } from './api';
import { Field, FormError, useAction, useLoad } from './ui';
import { boxOf, COLOURS, costText, familyOf, fontPath, MAX_BOXES, MAX_TEXT, MAX_WORDS, PLACES, ready, SIZES, underOf, usable, wordBody, type Box, type Styles, type Tools, type Word } from './magicModel';

const none = <T,>(p: Promise<T>) => p.catch((e: unknown) => { if (e instanceof ApiError && e.status === 404) return null; throw e; });
const loaded = new Set<string>();
async function loadFont(font: string) {
  if (loaded.has(font)) return;
  const r = await fetch(API_URL + fontPath(font), font.startsWith('own:') ? { headers: { Authorization: `Bearer ${getToken()}` } } : {}); if (!r.ok) return;
  document.fonts.add(await new FontFace(familyOf(font), await r.arrayBuffer()).load()); loaded.add(font);
}

export function MagicPicture({ onSaved }: { onSaved?: () => void }) {
  const tools = useLoad(() => none(api<Tools>('/media/magic-edit/tools?use=ads')), []); const styles = useLoad(() => none(api<Styles>('/text-styles?use=ads')), []);
  const [pic, setPic] = useState<{ url: string; view: string } | null>(null); const [before, setBefore] = useState<{ url: string; view: string }[]>([]);
  const [boxes, setBoxes] = useState<Box[]>([]); const [own, setOwn] = useState(false); const [words, setWords] = useState<Word[]>([]); const [at, setAt] = useState(-1);
  const [sizes, setSizes] = useState<string[]>([]); const [fill, setFill] = useState('blur'); const [title, setTitle] = useState(''); const [msg, setMsg] = useState(''); const [ask, setAsk] = useState<{ text: string; yes?: string; go: () => void } | null>(null);
  const [drag, setDrag] = useState<[number, number][] | null>(null); const area = useRef<HTMLDivElement>(null); const [wide, setWide] = useState(360); const [, redraw] = useState(0); const a = useAction();
  const fonts = [...new Set(words.map(w => w.font).filter((f): f is string => !!f))].join();
  useEffect(() => { let live = true; for (const f of fonts.split(',').filter(Boolean)) loadFont(f).then(() => live && redraw(n => n + 1), () => {}); return () => { live = false; }; }, [fonts]);
  useEffect(() => { const el = area.current; if (!el) return; const o = new ResizeObserver(() => setWide(el.clientWidth)); o.observe(el); return () => o.disconnect(); }, [pic?.url]);
  const t = tools.data; if (!t || !ready(t, 'fonts')) return null;
  const s = styles.data; const w = words[at]; const set = (p: Partial<Word>) => setWords(l => l.map((x, i) => (i === at ? { ...x, ...p } : x)));

  const next = (url: string) => { if (pic) setBefore(b => [...b, pic]); setPic({ url, view: mediaSrc(url) }); setBoxes([]); setAsk(null); };
  const choose = (f?: File) => { if (f) a.run(async () => { setMsg(''); const u = await uploadMedia(f); if (u.kind !== 'image') throw new ApiError('Choose a photo', 400); setBefore([]); setBoxes([]); setOwn(false); setAsk(null); setPic({ url: u.url, view: URL.createObjectURL(f) }); }); };
  /** The price is asked first whenever today's count is used up, and nothing is paid without the button. */
  const priced = (tool: string, n: number, go: (pay: number) => Promise<void>) => a.run(async () => { setMsg(''); setAsk(null);
    const p = await api<{ over: number; price: number | null }>(`/media/magic-edit/price?tool=${tool}&n=${n}&use=ads`);
    if (p.over && p.price == null) throw new ApiError('You’ve used today’s edits. You get more tomorrow.', 429);
    if (p.over && p.price) { const pay = p.price; setAsk({ text: costText(rupees(pay)), go: () => a.run(async () => { setAsk(null); await go(pay); }) }); return; } await go(0); });
  const clean = (tool: 'erase' | 'textRemove') => priced(tool, 1, async pay => { const r = await api<{ url: string }>('/media/magic-edit/clean', { method: 'POST', body: { url: pic!.url, tool, use: 'ads', own, pay, boxes } }); next(r.url); });
  const find = () => a.run(async () => { setMsg(''); const r = await api<{ boxes: Box[] }>('/media/magic-edit/find-text', { method: 'POST', body: { url: pic!.url, use: 'ads' } }); setBoxes(r.boxes); if (!r.boxes.length) setMsg('No words were found. Draw a box around them.'); });
  const save = () => priced(sizes.length ? 'sizes' : 'fonts', sizes.length || 1, async pay => {
    const r = await api<{ items: unknown[] }>('/media/magic-edit/bake', { method: 'POST', body: { url: pic!.url, use: 'ads', pay, title: title.trim(), sizes, fill, layers: usable(words).map(wordBody) } });
    setMsg(`${r.items.length} saved in your Studio creatives. Choose one when you make an ad.`); setPic(null); setWords([]); setAt(-1); setBefore([]); setTitle(''); onSaved?.(); });
  const addFont = (f?: File) => { if (!f) return; if (!/\.(ttf|otf)$/i.test(f.name)) { setMsg('Choose a TTF or OTF font file.'); return; }
    setAsk({ text: 'Do you have the right to use this font? People who see your ad picture see its letters.', yes: 'I may use it, add', go: () => { setAsk(null); a.run(async () => { const fd = new FormData(); fd.append('file', f); fd.append('name', f.name.replace(/\.\w+$/, '').slice(0, 40)); fd.append('rights', 'true');
      const r = await fetch(API_URL + '/text-styles/fonts', { method: 'POST', headers: { Authorization: `Bearer ${getToken()}` }, body: fd }); const d = await r.json().catch(() => null);
      if (!r.ok) throw new ApiError(typeof d?.detail === 'string' ? d.detail : 'The font could not be added', r.status); styles.reload(); if (w) set({ font: `own:${d.id}` }); }); } }); };
  const dropFont = () => a.run(async () => { const f = w!.font!; await api(`/text-styles/fonts/${f.slice(4)}`, { method: 'DELETE' }); setWords(l => l.map(x => (x.font === f ? { ...x, font: null } : x))); styles.reload(); });

  const pt = (e: PointerEvent): [number, number] => { const r = area.current!.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  const up = () => { const b = drag && boxOf(drag[0], drag[1]); setDrag(null); if (b) setBoxes(l => (l.length < MAX_BOXES ? [...l, b] : l)); };
  const rect = (b: Box): CSSProperties => ({ left: `${b.x * 100}%`, top: `${b.y * 100}%`, width: `${b.w * 100}%`, height: `${b.h * 100}%` }); const now = drag && boxOf(drag[0], drag[1]);
  const look = (x: Word): CSSProperties => { const px = wide * 0.072 * x.scale; const blend = x.color2 && x.style !== 'stacked' && x.style !== 'glow';
    return { marginLeft: `${(x.x - 0.5) * 200}%`, fontSize: px, color: x.color, fontFamily: x.font && loaded.has(x.font) ? familyOf(x.font) : undefined, fontWeight: x.font ? 400 : 900,
      ...(x.style === 'shadow' ? { textShadow: `${px / 14}px ${px / 14}px 0 #000` } : x.style === 'glow' ? { textShadow: `0 0 ${px / 2.5}px ${x.color2 ?? '#7C5CFF'}` } : x.style === 'stacked' ? { textShadow: `0 ${px / 14}px 0 #E4572E, 0 ${px / 7}px 0 ${x.color2 ?? '#FFD24A'}` } : {}),
      ...(x.style === 'label' ? { background: underOf(x.color), borderRadius: px / 4 } : {}), ...(blend && x.style !== 'label' ? { background: `linear-gradient(90deg, ${x.color}, ${x.color2})`, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent' } : {}) }; };

  return (
    <div className="card magicpic" data-testid="magic-picture">
      <h2>Make an ad picture</h2>
      <p className="muted small">Use a photo of your own. Remove what you don’t want, add words and save it in several sizes.</p>
      <Field label={pic ? 'Choose another photo' : 'Choose a photo'}><input type="file" accept="image/jpeg,image/png,image/webp" disabled={a.busy} onChange={e => { choose(e.target.files?.[0]); e.target.value = ''; }} /></Field>
      {pic && <div className="magicpic__cols"><div>
        <div ref={area} className="magicpic__area" onPointerDown={e => { if (a.busy) return; e.currentTarget.setPointerCapture(e.pointerId); const p = pt(e); setDrag([p, p]); }} onPointerMove={e => { if (drag) setDrag([drag[0], pt(e)]); }} onPointerUp={up} onPointerCancel={() => setDrag(null)}>
          <img src={pic.view} alt="Your photo" draggable={false} />
          {words.map((x, i) => x.value.trim() ? <div key={i} className="magicpic__line" style={x.y > 0.5 ? { bottom: `${(1 - x.y) * 100}%` } : { top: `${x.y * 100}%` }}><span style={look(x)}>{x.value}</span></div> : null)}
          {boxes.map((b, i) => <i key={i} className="magicpic__box" style={rect(b)} />)}{now && <i className="magicpic__box" style={rect(now)} />}</div>
        <p className="muted small">Draw a box on the photo to mark what should go.{sizes.length ? '' : ' The preview is close to the saved picture; a curve shows only when it is saved.'}</p>
        <div className="row">
          {ready(t, 'erase') && <button className="btn" disabled={a.busy || !boxes.length} onClick={() => clean('erase')}>Erase marked</button>}
          {ready(t, 'textRemove') && <button className="btn" disabled={a.busy} onClick={find}>Find words</button>}
          {ready(t, 'textRemove') && <button className="btn" disabled={a.busy || !boxes.length || !own} onClick={() => clean('textRemove')}>Remove words</button>}
          <button className="btn" disabled={a.busy || (!boxes.length && !before.length)} onClick={() => { if (boxes.length) setBoxes(l => l.slice(0, -1)); else { setPic(before[before.length - 1]); setBefore(b => b.slice(0, -1)); } }}>Undo</button></div>
        {ready(t, 'textRemove') && <label className="check"><input type="checkbox" checked={own} onChange={e => setOwn(e.target.checked)} /> This photo is mine</label>}
      </div><div>
        <div className="row"><button className="btn" disabled={words.length >= MAX_WORDS} onClick={() => { setWords(l => [...l, { kind: 'text', value: 'Your words', x: 0.5, y: 0.5, scale: 1, color: '#FFFFFF' }]); setAt(words.length); }}>Add words</button>
          {s && s.emojis.length > 0 && <select aria-label="Add an emoji" value="" disabled={words.length >= MAX_WORDS} onChange={e => { if (e.target.value) { setWords(l => [...l, { kind: 'emoji', value: e.target.value, x: 0.5, y: 0.5, scale: 1.5, color: '#FFFFFF' }]); setAt(words.length); } }}><option value="">Add an emoji…</option>{s.emojis.map(x => <option key={x}>{x}</option>)}</select>}</div>
        {words.length > 0 && <div className="row">{words.map((x, i) => <button key={i} className={`btn${i === at ? ' btn--primary' : ''}`} aria-pressed={i === at} onClick={() => setAt(i)}>{x.value.trim().slice(0, 16) || 'Empty'}</button>)}</div>}
        {w && <>
          {w.kind === 'text' && <Field label="Words"><input value={w.value} maxLength={MAX_TEXT} onChange={e => set({ value: e.target.value })} /></Field>}
          <Field label="Size"><select value={w.scale} onChange={e => set({ scale: Number(e.target.value) })}>{SIZES.map(([n, v]) => <option key={n} value={v}>{n}</option>)}</select></Field>
          <Field label="Place"><select value={PLACES.findIndex(p => p[1] === w.x && p[2] === w.y)} onChange={e => { const p = PLACES[Number(e.target.value)]; set({ x: p[1], y: p[2] }); }}>{PLACES.map(([n], i) => <option key={n} value={i}>{n}</option>)}</select></Field>
          {w.kind === 'text' && <>
            <Field label="Colour"><select value={COLOURS.some(c => c[0] === w.color) ? w.color : ''} onChange={e => { if (e.target.value) set({ color: e.target.value }); }}><option value="">My own</option>{COLOURS.map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></Field>
            <Field label="Any shade"><input type="color" value={w.color} onChange={e => set({ color: e.target.value.toUpperCase() })} /></Field>
            {s?.blend && <><label className="check"><input type="checkbox" checked={!!w.color2} onChange={e => set({ color2: e.target.checked ? '#FFD24A' : null })} /> Two-colour blend</label>{w.color2 && <Field label="Second colour"><input type="color" value={w.color2} onChange={e => set({ color2: e.target.value.toUpperCase() })} /></Field>}</>}
            {s && s.fonts.length > 0 && <Field label="Font"><select value={w.font ?? ''} onChange={e => set({ font: e.target.value || null })}><option value="">Usual</option>{s.fonts.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}{s.own.map(f => <option key={f.id} value={`own:${f.id}`}>{f.name} (yours)</option>)}</select></Field>}
            {s && s.ownMax > 0 && (w.font?.startsWith('own:') ? <button className="btn" disabled={a.busy} onClick={dropFont}>Remove this font</button> : s.own.length < s.ownMax ? <Field label="Add your own font (TTF or OTF)"><input type="file" accept=".ttf,.otf" disabled={a.busy} onChange={e => { addFont(e.target.files?.[0]); e.target.value = ''; }} /></Field> : null)}
            {s && s.styles.length > 0 && <Field label="Style"><select value={w.style ?? ''} onChange={e => set({ style: e.target.value || null })}><option value="">Plain</option>{s.styles.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>}</>}
          <button className="btn" onClick={() => { setWords(l => l.filter((_, i) => i !== at)); setAt(-1); }}>Remove this</button></>}
        {ready(t, 'sizes') && <fieldset><legend>Sizes to save</legend>{t.sizes.map(x => <label key={x} className="check"><input type="checkbox" checked={sizes.includes(x)} onChange={e => { setAsk(null); setSizes(l => (e.target.checked ? [...l, x] : l.filter(y => y !== x))); }} /> {x}</label>)}
          {sizes.length > 0 && <Field label="When the shape is different"><select value={fill} onChange={e => setFill(e.target.value)}><option value="blur">Fit with blur</option><option value="crop">Crop</option></select></Field>}</fieldset>}
        <Field label="Name for your library"><input value={title} maxLength={80} onChange={e => setTitle(e.target.value)} /></Field>
        <button className="btn btn--primary" disabled={a.busy || !usable(words).length} onClick={save}>{a.busy ? 'Working…' : 'Save to my library'}</button>
      </div></div>}
      {ask && <div className="notice" role="note"><p>{ask.text}</p><button className="btn btn--primary" disabled={a.busy} onClick={ask.go}>{ask.yes ?? 'Pay and continue'}</button> <button className="btn" onClick={() => setAsk(null)}>Not now</button></div>}
      {msg && <p className="small" role="status">{msg}</p>}<FormError err={a.err} />
    </div>
  );
}
