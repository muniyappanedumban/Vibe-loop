/* "Draw it here" in Make and send (switch makeSend, OFF): the first and second line of the form become a finished picture or a short film. Server: backend/app/make_pictures.py.
   What comes back is added to the form like any other file, so the checker sees exactly what people will see. */
import { useState } from 'react';
import { api, uploadFile } from '../api';
import { COLOURS, SHAPES, drawBody, fileOf, type Draw } from '../drawIt';
import type { Media } from '../makeSend';

type Run = (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>;
export function DrawIt({ kind, title, text, busy, run, add, library }: { kind: string; title: string; text: string; busy: boolean; run: Run; add: (m: Media) => void; library: Media | null }) {
  const film = kind === 'video'; const [open, setOpen] = useState(false); const [d, setD] = useState<Draw>({ size: 'wide', colour: 'sky', price: '', photo: null, sec: '6' }); const set = (x: Partial<Draw>) => setD(v => ({ ...v, ...x }));
  if (!open) return <button className="btn sm ghost" onClick={() => setOpen(true)}>{film ? 'Make the film here' : 'Draw it here'}</button>;
  const go = () => run(async () => { const r = await api<{ png?: string; mp4?: string }>('/admin/make/draw', { method: 'POST', body: drawBody(d, title, text, film) }); const u = await uploadFile(fileOf(r)); add({ url: u.url.split('?')[0], kind: film ? 'video' : 'image' }); }, film ? 'The film is ready and added' : 'The picture is ready and added');
  const pick = <T extends string>(now: T, all: readonly (readonly [T, string])[], on: (k: T) => void, label: string) => <div className="row wrap mt" role="group" aria-label={label}>{all.map(([k, n]) => <button key={k} className={now === k ? 'btn sm' : 'btn sm ghost'} aria-pressed={now === k} onClick={() => on(k)}>{n}</button>)}</div>;
  return <div className="mt"><p className="small">It uses your first line and second line. Nothing else is added.</p>
    {pick(d.size, SHAPES, size => set({ size }), 'Shape')}{pick(d.colour, COLOURS, colour => set({ colour }), 'Colour')}
    <div className="row wrap mt"><input aria-label="Price, if you want one" placeholder="Price, if you want one" maxLength={24} value={d.price} onChange={e => set({ price: e.target.value })} />
      {film ? <label className="small">Seconds <input aria-label="Seconds, 5 to 15" inputMode="numeric" style={{ width: 48 }} value={d.sec} onChange={e => set({ sec: e.target.value })} /></label> : null}</div>
    <div className="row wrap mt">{d.photo ? <><span className="small">Photo added</span><button className="btn sm ghost" onClick={() => set({ photo: null })}>Without it</button></> : <><label className="small">Photo, if you want one <input aria-label="Photo" type="file" accept="image/*" disabled={busy} onChange={e => { const x = e.target.files?.[0]; if (x) void run(async () => { const u = await uploadFile(x); set({ photo: u.url.split('?')[0] }); }, 'Photo added'); e.target.value = ''; }} /></label>
      {library?.kind === 'image' ? <button className="btn sm ghost" onClick={() => set({ photo: library.url.split('?')[0] })}>Use the picture that is added</button> : null}</>}</div>
    <div className="row mt"><button className="btn sm" disabled={busy || title.trim().length < 2} onClick={() => void go()}>{busy ? 'Working…' : film ? 'Make the film' : 'Draw it'}</button><button className="btn sm ghost" onClick={() => setOpen(false)}>Close</button></div>
    {title.trim().length < 2 ? <p className="small muted">Write the first line first.</p> : null}</div>;
}
