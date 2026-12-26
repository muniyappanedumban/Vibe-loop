/* What people make with the new engines (owner's yes, 26 Dec 2026): street reports, town walls, games of their own and free draws, and (MadePictures.tsx) study cards, turning photos, notes about edited pictures and words for pictures.
   Staff look, say yes or no, and set the rules here. Only the chosen part is loaded.
   Each part starts OFF; who may use it (state, plan, age, one person) is on the Switch desk. Server: street_issues.py, town_mural.py, made_games.py, fair_draw.py. */
import { useEffect, useRef, useState } from 'react';
import { KIT } from '../App';
import { API_URL, api, useApi } from '../api';
import { ask, sure } from '../Ask';
import { Calm } from '../calmView';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';
import { Decks, Edited, Spins, Words } from './MadePictures';
import { CameraFiles } from './CameraFiles';

export type By = { id: string; name?: string; handle?: string } | null;
export const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
export const byLine = (b: By) => b ? [b.name, b.handle].filter(Boolean).join(', ') || b.id : 'The account is gone';
export const src = (u: string) => u.startsWith('/') ? API_URL + u : u;
export const Wait = () => <p className="muted" role="status">Loading…</p>;
export function Pick<T extends string>({ v, set, all, label }: { v: T; set: (x: T) => void; all: readonly (readonly [T, string])[]; label: string }) {
  return <div className="row wrap" role="group" aria-label={label}>{all.map(([k, n]) => <button key={k} className={'btn sm' + (v === k ? '' : ' ghost')} aria-pressed={v === k} onClick={() => set(k)}>{n}</button>)}</div>;
}
/** The person reads this note, so it is written by hand. null: cancelled. */
export async function note(what: string, first = ''): Promise<string | null> {
  const n = (await ask(`${what} The person reads this note:`, first))?.trim(); if (n === undefined) return null; if (n.length >= 5) return n;
  return note('Please write a few words more.', n);
}

type Cfg = { kinds: string[]; review: boolean; all: { id: string; name: string }[] };
/** Which kinds are open, and whether staff look before everybody sees it. */
function Rules({ path, what, first }: { path: string; what: string; first: string }) {
  const q = useApi<Cfg>(path); const [t, setT] = useState<{ kinds: string[]; review: boolean } | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setT(null); });
  if (q.error) return <Off r={q} />; if (!q.data) return <Wait />;
  const now = t ?? { kinds: q.data.kinds, review: q.data.review }; const tick = (k: string, on: boolean) => setT({ ...now, kinds: on ? [...now.kinds, k] : now.kinds.filter(x => x !== k) });
  return <div className="mt"><label><input type="checkbox" checked={now.review} disabled={busy} onChange={e => setT({ ...now, review: e.target.checked })} /> {first}</label>
    <div className="row wrap mt" role="group" aria-label={`Kinds: ${what}`}>{q.data.all.map(k => <label key={k.id}><input type="checkbox" checked={now.kinds.includes(k.id)} disabled={busy} onChange={e => tick(k.id, e.target.checked)} /> {k.name}</label>)}</div>
    {say}<button className="btn mt" disabled={busy || !t || !now.kinds.length} onClick={() => void save(`Change the rules: ${what}.`, reason => api(path, { method: 'PUT', body: { ...now, reason } }))}>Save</button></div>;
}

const PARTS = [['street', 'Street reports'], ['walls', 'Town walls'], ['games', 'Games'], ['draws', 'Free draws'], ['decks', 'Study cards'], ['spins', 'Products that turn'], ['edited', 'May be edited'], ['words', 'Pictures in words'], ['camera', 'Files for the camera']] as const;
type Part = typeof PARTS[number][0]; const SHOW: Record<Part, () => React.ReactNode> = { street: Street, walls: Walls, games: Games, draws: Draws, decks: Decks, spins: Spins, edited: Edited, words: Words, camera: CameraFiles };
export function MadeByPeople() {
  const [p, setP] = useState<Part>('street'), Now = SHOW[p]; const { Card } = KIT;
  return <><Card><Pick v={p} set={setP} all={PARTS} label="What to look at" /></Card><Now key={p} /></>;
}

type Issue = { id: string; by: By; town: string; kind: string; words: string; place: string; photo: string | null; at: number; state: string; here: number; fixed: number; note: string | null };
const ISSUE = [['wait', 'Waiting for you'], ['open', 'Shown'], ['fixed', 'Repaired'], ['no', 'Not shown']] as const;
function Street() {
  const { Card } = KIT; const [s, setS] = useState<typeof ISSUE[number][0]>('wait'); const q = useApi<{ items: Issue[] }>(`/admin/street/issues?state=${s}`); const { busy, save, say } = useSave(q.reload);
  const decide = async (x: Issue, ok: boolean) => { const n = await note(`${ok ? 'Show' : 'Do not show'}: ${x.kind}, ${x.place}.`, ok ? 'Thank you. People of your town can see it now.' : ''); if (n) void save(x.kind, () => api(`/admin/street/issues/${x.id}`, { method: 'POST', body: { ok, note: n } })); };
  return <Card title="Street reports"><p className="muted">People tell their own town about a broken street light, a hole in the road or a water leak. Neighbours say “I see it too” or “It is repaired”. The name of who reported it is never shown.</p><SwitchHere k="streetIssues" />
    <Rules path="/admin/street/settings" what="street reports" first="Staff look at each report before the town sees it" /><div className="mt"><Pick v={s} set={setS} all={ISSUE} label="Which reports" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(x => <tr key={x.id}><td>{x.photo ? <Calm label="picture"><img src={src(x.photo)} alt={`${x.kind}, ${x.place}`} style={{ maxWidth: 160, maxHeight: 160 }} /></Calm> : null}</td>
      <td><b>{x.kind}</b>, {x.place}, {x.town}<div>{x.words}</div><div className="small muted">{byLine(x.by)}, {when(x.at)}. Seen by {x.here}, repaired say {x.fixed}.</div>{x.note ? <div className="small">Your note: {x.note}</div> : null}</td>
      <td className="r">{s !== 'open' && s !== 'fixed' ? <button className="btn sm" disabled={busy} onClick={() => void decide(x, true)}>Show it</button> : null} {s !== 'no' ? <button className="btn sm ghost" disabled={busy} onClick={() => void decide(x, false)}>{s === 'wait' ? 'Do not show' : 'Take it away'}</button> : null}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}

type Wall = { id: string; title: string; where: string; size: number; colours: string[]; ends: number; state: string; tiles: string; live: boolean };
type Box = { x: number; y: number; w: number; h: number };
/** The wall as it is. A corner is marked by drawing over it, or with the four numbers below. */
function WallPic({ w, box, set }: { w: Wall; box: Box | null; set: (b: Box) => void }) {
  const pic = useRef<HTMLCanvasElement>(null); const from = useRef<[number, number] | null>(null);
  useEffect(() => { const c = pic.current?.getContext('2d'); if (!c) return; c.fillStyle = '#FFFFFF'; c.fillRect(0, 0, w.size, w.size); for (let i = 0; i < w.tiles.length; i++) { const k = w.colours[w.tiles.charCodeAt(i) - 97]; if (k) { c.fillStyle = k; c.fillRect(i % w.size, Math.floor(i / w.size), 1, 1); } } }, [w]);
  const at = (e: React.PointerEvent): [number, number] => { const r = e.currentTarget.getBoundingClientRect(); const n = (v: number, l: number) => Math.max(0, Math.min(w.size - 1, Math.floor(v / l * w.size))); return [n(e.clientX - r.left, r.width), n(e.clientY - r.top, r.height)]; };
  const mark = (e: React.PointerEvent) => { const a = from.current; if (!a) return; const b = at(e); set({ x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]) + 1, h: Math.abs(a[1] - b[1]) + 1 }); };
  const pct = (n: number) => `${n / w.size * 100}%`;
  return <div style={{ position: 'relative', width: 'min(360px, 100%)', aspectRatio: '1', border: '1px solid var(--line, #dfe3ee)', touchAction: 'none', cursor: 'crosshair' }} onPointerDown={e => { from.current = at(e); mark(e); }} onPointerMove={mark} onPointerUp={() => { from.current = null; }} onPointerLeave={() => { from.current = null; }}>
    <canvas ref={pic} width={w.size} height={w.size} role="img" aria-label={`The wall ${w.title}`} style={{ width: '100%', height: '100%', imageRendering: 'pixelated', display: 'block' }} />
    {box ? <i aria-hidden="true" style={{ position: 'absolute', left: pct(box.x), top: pct(box.y), width: pct(box.w), height: pct(box.h), outline: '2px solid #E5484D', outlineOffset: 1, pointerEvents: 'none' }} /> : null}</div>;
}
function OneWall({ w, place, done }: { w: Wall; place: string; done: () => void }) {
  const [open, setOpen] = useState(false), [box, setBox] = useState<Box | null>(null), [all, setAll] = useState(false); const { busy, save, say } = useSave(() => { setBox(null); setAll(false); done(); }); const { Pill } = KIT;
  const put = (what: string, body: object) => save(what, reason => api(`/admin/walls/${w.id}`, { method: 'PUT', body: { ...body, reason } }));
  const num = (k: keyof Box, l: string) => <label key={k}>{l}<input type="number" min={k === 'w' || k === 'h' ? 1 : 0} max={w.size} value={box?.[k] ?? ''} disabled={busy} style={{ width: 80 }} onChange={e => setBox({ ...(box ?? { x: 0, y: 0, w: 1, h: 1 }), [k]: Math.max(k === 'w' || k === 'h' ? 1 : 0, Math.min(w.size, Number(e.target.value) || 0)) })} /></label>;
  const wipe = async () => { if (box && await sure(all ? 'Empty this corner, and take away every other tile of the people who drew in it?' : 'Empty this corner of the wall?')) void save(`Empty a corner of ${w.title}.`, reason => api(`/admin/walls/${w.id}/wipe`, { method: 'POST', body: { ...box, person: all, reason } })); };
  return <tr><td><b>{w.title}</b> <Pill tone={w.live ? 'mint' : 'gray'}>{w.state === 'off' ? 'Taken down' : w.live ? 'Open now' : 'In the gallery'}</Pill><div className="small muted">{place}. {w.size} by {w.size} tiles, {w.tiles.replaceAll('.', '').length} coloured. {w.live ? 'Ends' : 'Ended'} {when(w.ends)}.</div>
    {open ? <div className="mt"><WallPic w={w} box={box} set={setBox} /><div className="row wrap mt">{num('x', 'From the left')}{num('y', 'From the top')}{num('w', 'Wide')}{num('h', 'High')}</div>
      <label className="mt"><input type="checkbox" checked={all} disabled={busy} onChange={e => setAll(e.target.checked)} /> Also every other tile of the people who drew there</label><div className="mt"><button className="btn danger" disabled={busy || !box} onClick={() => void wipe()}>Empty this corner</button></div></div> : null}{say}</td>
    <td className="r"><button className="btn sm ghost" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close' : 'Look and clean'}</button> {w.live ? <button className="btn sm ghost" disabled={busy} onClick={() => void put(`End the wall ${w.title} now.`, { ends: Date.now() })}>End it now</button> : null} <button className="btn sm ghost" disabled={busy} onClick={() => void put(`${w.state === 'off' ? 'Put back' : 'Take down'} the wall ${w.title}.`, { state: w.state === 'off' ? 'open' : 'off' })}>{w.state === 'off' ? 'Put it back' : 'Take it down'}</button></td></tr>;
}
function Walls() {
  const { Card } = KIT; const q = useApi<{ items: Wall[]; colours: string[] }>('/admin/walls'), st = useApi<{ code: string; name: string }[]>('/geo/states'); const empty = { title: '', state: '', city: '', size: 48, days: 7 }; const [f, setF] = useState(empty); const { busy, save, say } = useSave(() => { q.reload(); setF(empty); });
  const place = (w: string) => { const [s, c] = w.split('|'); return !s ? 'For everybody' : [c ? c[0].toUpperCase() + c.slice(1) : '', st.data?.find(x => x.code === s)?.name ?? s].filter(Boolean).join(', '); };
  return <Card title="Town walls"><p className="muted">One big picture that a town paints together, tile by tile. Each person has a few tiles a day. A finished wall stays in the gallery, without the names of who painted it.</p><SwitchHere k="townWall" />
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : <><div className="grid mt" style={{ gap: 8, gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}><label>Name of a new wall<input value={f.title} maxLength={60} disabled={busy} placeholder="Pongal wall" onChange={e => setF({ ...f, title: e.target.value })} /></label>
      <label>State<select value={f.state} disabled={busy} onChange={e => setF({ ...f, state: e.target.value, city: e.target.value ? f.city : '' })}><option value="">All of India</option>{(st.data ?? []).map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></label>
      <label>Town (may be empty)<input value={f.city} maxLength={60} disabled={busy || !f.state} onChange={e => setF({ ...f, city: e.target.value })} /></label>
      <label>Tiles on each side<select value={f.size} disabled={busy} onChange={e => setF({ ...f, size: Number(e.target.value) })}>{[24, 32, 48, 64, 96, 120].map(n => <option key={n} value={n}>{n}</option>)}</select></label>
      <label>Days<input type="number" min={1} max={60} value={f.days} disabled={busy} onChange={e => setF({ ...f, days: Math.max(1, Math.min(60, Number(e.target.value) || 1)) })} /></label></div>
      {say}<button className="btn mt" disabled={busy || f.title.trim().length < 3} onClick={() => void save(`Open the wall ${f.title}.`, reason => api('/admin/walls', { method: 'POST', body: { ...f, title: f.title.trim(), city: f.city.trim(), reason } }))}>Open this wall</button> <a className="btn ghost mt" href="#/userapp?q=limits.wallTilesDay">Tiles a day</a>
      {q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(w => <OneWall key={w.id} w={w} place={place(w.where)} done={q.reload} />)}</tbody></table> : <p className="muted mt">No wall was opened yet.</p>}</>}</Card>;
}

type Made = { id: string; by: By; title: string; kind: string; hero: string; thing: string; bad: string; asks: { q: string; options: string[]; right: number }[]; plays: number; at: number; state: string; public: boolean; note: string | null };
const GAME = [['wait', 'Waiting for you'], ['open', 'Allowed or only for friends'], ['off', 'Not allowed']] as const; const KIND: Record<string, string> = { catch: 'Catch what falls', jump: 'Jump over it', tap: 'Tap fast', quiz: 'Quiz race' };
function Games() {
  const { Card } = KIT; const [s, setS] = useState<typeof GAME[number][0]>('wait'); const q = useApi<{ items: Made[] }>(`/admin/made-games?state=${s}`); const { busy, save, say } = useSave(q.reload);
  const decide = async (x: Made, ok: boolean) => { const n = await note(`${ok ? 'Allow for everybody' : 'Do not allow'}: ${x.title}.`, ok ? 'Your game is ready for everybody. Have fun.' : ''); if (n) void save(x.title, () => api(`/admin/made-games/${x.id}`, { method: 'POST', body: { ok, note: n } })); };
  const figure = (v: string) => v.startsWith('/') ? <Calm label="picture"><img src={src(v)} alt="A photo of the person as a figure" style={{ width: 64, height: 64, objectFit: 'cover' }} /></Calm> : <span className="chip">{v}</span>;
  return <Card title="Games people make"><p className="muted">A person makes a small game in a minute: catching, jumping, tapping, or a quiz of their own. They play it with friends in a chat. For everybody it needs your yes, while the first box is ticked.</p><SwitchHere k="gameMaker" />
    <Rules path="/admin/made-games/settings" what="games people make" first="Staff look at a game before everybody can play it" /><div className="mt"><Pick v={s} set={setS} all={GAME} label="Which games" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(x => <tr key={x.id}><td><b>{x.title}</b>, {KIND[x.kind] ?? x.kind}<div className="row wrap">{x.kind === 'quiz' ? null : <>{figure(x.hero)}{figure(x.thing)}{figure(x.bad)}</>}</div>
      {x.asks.length ? <ol className="small">{x.asks.map((a, i) => <li key={i}>{a.q} {a.options.map((o, j) => <span key={j}>{j ? ', ' : ''}{j === a.right ? <b>{o}</b> : o}</span>)}</li>)}</ol> : null}<div className="small muted">{byLine(x.by)}, {when(x.at)}. Played {x.plays} times.</div>{x.note ? <div className="small">Your note: {x.note}</div> : null}</td>
      <td className="r">{x.public ? null : <button className="btn sm" disabled={busy} onClick={() => void decide(x, true)}>Allow for everybody</button>} {s === 'off' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => void decide(x, false)}>Do not allow</button>}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}

type Draw = { id: string; by: By; prize: string; ends: number; n: number; state: string; number: number | null; why: string | null };
const DRAW = [['open', 'Running'], ['done', 'Finished'], ['off', 'Stopped']] as const;
function Draws() {
  const { Card } = KIT; const [s, setS] = useState<typeof DRAW[number][0]>('open'); const q = useApi<{ items: Draw[] }>(`/admin/draws?state=${s}`); const { busy, save, say } = useSave(q.reload);
  const stop = async (d: Draw) => { const n = await note(`Stop the draw of ${byLine(d.by)}: ${d.prize}. Nobody wins.`); if (n) void save(d.prize, () => api(`/admin/draws/${d.id}/stop`, { method: 'POST', body: { reason: n } })); };
  return <Card title="Free draws"><p className="muted">Somebody gives a thing away under a post. Entering is always free, the number comes from a code that was locked at the start, and each phone checks the result by itself. LoopVib does not handle the thing or money for it.</p><SwitchHere k="fairDraw" />
    <div className="mt"><Pick v={s} set={setS} all={DRAW} label="Which draws" /></div>{say}
    {q.error ? <Off r={q} /> : !q.data ? <Wait /> : q.data.items.length ? <table className="tbl mt"><tbody>{q.data.items.map(d => <tr key={d.id}><td><b>{d.prize}</b><div className="small muted">{byLine(d.by)}. {d.n} people. {d.state === 'open' ? 'Ends' : 'Ended'} {when(d.ends)}.{d.number ? ` Number ${d.number} won.` : ''}{d.why ? ` ${d.why}.` : ''}</div></td>
      <td className="r">{d.state === 'off' ? null : <button className="btn sm ghost" disabled={busy} onClick={() => void stop(d)}>Stop it</button>}</td></tr>)}</tbody></table> : <p className="muted mt">Nothing here.</p>}</Card>;
}
