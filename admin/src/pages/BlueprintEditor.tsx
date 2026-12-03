/* Blueprint's visual editor (EM-02-005, EM-03-009..014): add, move, copy, hide, remove and fill in a screen's blocks without writing JSON.
   The blocks and their fields come from the server (GET /admin/blueprint/components), which also checks every layout again. */
import { useEffect, useRef, useState } from 'react';
import { useApi } from '../api';
import { add, copy, move, readLayout, remove, setProp, show, words, type Block, type Field, type Parts } from '../blueprintEdit';

type Action = { type: 'navigate' | 'url'; screen?: string; url?: string; params?: Record<string, string | number> };
type Btn = { label: string; action?: Action };
const HINT: Record<string, string> = { icon: 'icon name, e.g. heart', media: '/media/…', color: '#RRGGBB or token:name', ref: 'id', handle: '@handle' };

function ActionField({ name, value, set }: { name: string; value?: Action; set: (a?: Action) => void }) {
  return <span className="row"><select aria-label={`${name}: what it opens`} value={value?.type ?? ''} onChange={e => set(e.target.value === 'url' ? { type: 'url', url: 'https://' } : e.target.value ? { type: 'navigate', screen: '' } : undefined)}>
    <option value="">Opens nothing</option><option value="navigate">Opens an app screen</option><option value="url">Opens a web page</option></select>
    {value?.type === 'navigate' ? <input aria-label={`${name}: screen`} placeholder="Screen, e.g. Explore" value={value.screen ?? ''} onChange={e => set({ ...value, screen: e.target.value.trim() })} /> : null}
    {value?.type === 'url' ? <input aria-label={`${name}: web address`} placeholder="https://…" maxLength={300} value={value.url ?? ''} onChange={e => set({ ...value, url: e.target.value.trim() })} /> : null}</span>;
}

function Prop({ name, f, value, set }: { name: string; f: Field; value: unknown; set: (v: unknown) => void }) {
  const label = words(name) + (f.required ? ' (needed)' : ''); const text = typeof value === 'string' ? value : ''; const out = (v: string) => set(v === '' && !f.required ? undefined : v);
  if (f.type === 'enum') return <select aria-label={label} value={text} onChange={e => out(e.target.value)}><option value="">{f.required ? 'Choose…' : 'App default'}</option>{(f.extra as string[]).map(x => <option key={x} value={x}>{words(x)}</option>)}</select>;
  if (f.type === 'bool') return <select aria-label={label} value={value === undefined ? '' : String(value)} onChange={e => set(e.target.value === '' ? undefined : e.target.value === 'true')}><option value="">App default</option><option value="true">Yes</option><option value="false">No</option></select>;
  if (f.type === 'int') { const [min, max] = f.extra as [number, number]; return <input aria-label={label} type="number" min={min} max={max} placeholder={`${min}–${max}`} value={typeof value === 'number' ? value : ''} onChange={e => set(e.target.value === '' ? undefined : Math.round(Number(e.target.value)))} />; }
  if (f.type === 'action') return <ActionField name={label} value={value as Action | undefined} set={set} />;
  if (f.type === 'labels') return <textarea aria-label={label} rows={3} placeholder={`One per line, up to ${f.extra}`} value={((value as string[]) ?? []).join('\n')} onChange={e => set(e.target.value === '' ? undefined : e.target.value.split('\n'))} onBlur={() => { const v = ((value as string[]) ?? []).map(x => x.trim()).filter(Boolean); set(v.length ? v : undefined); }} />;
  if (f.type === 'buttons') { const bs = (value as Btn[]) ?? []; const put = (v: Btn[]) => set(v.length ? v : undefined); return <div>
    {bs.map((b, i) => <div key={i} className="row"><input aria-label={`Button ${i + 1}: text`} placeholder="Text" maxLength={30} value={b.label} onChange={e => put(bs.map((x, k) => (k === i ? { ...x, label: e.target.value } : x)))} />
      <ActionField name={`Button ${i + 1}`} value={b.action} set={a => put(bs.map((x, k) => (k === i ? { ...x, action: a } : x)))} /><button type="button" className="btn sm ghost" aria-label={`Remove button ${i + 1}`} onClick={() => put(bs.filter((_, k) => k !== i))}>Remove button</button></div>)}
    {bs.length < (f.extra as number) ? <button type="button" className="btn sm ghost" onClick={() => put([...bs, { label: '', action: { type: 'navigate', screen: '' } }])}>Add a button</button> : null}</div>; }
  const max = f.type === 'text' ? (f.extra as number) : 120;
  return max > 120 ? <textarea aria-label={label} rows={3} maxLength={max} value={text} onChange={e => out(e.target.value)} /> : <input aria-label={label} maxLength={max} placeholder={HINT[f.type] ?? ''} value={text} onChange={e => out(e.target.value)} />;
}

export function BlueprintEditor({ spec, onChange, platform }: { spec: string; onChange: (s: string) => void; platform: 'hush' | 'glow' }) {
  const r = useApi<Parts>('/admin/blueprint/components'); const [open, setOpen] = useState(''); const [pick, setPick] = useState('');
  const [gone, setGone] = useState<{ before: string; after: string; i: number; name: string } | null>(null);   // the last removal, until something else changes
  const box = useRef<HTMLDivElement>(null); const focus = useRef(-1);   // the block that gets the keyboard focus after a change
  useEffect(() => { if (focus.current < 0) return; const all = box.current?.querySelectorAll<HTMLElement>('[data-block]'); const i = focus.current; focus.current = -1;
    (all?.[Math.min(i, all.length - 1)] ?? box.current?.querySelector<HTMLElement>('select'))?.focus(); }, [spec]);
  if (!r.data) return <p className="small" role={r.error ? 'alert' : undefined}>{r.error ?? 'Loading…'}</p>;
  const parts = r.data; const layout = readLayout(spec, parts);
  if (!layout) return <p className="small" role="status">The text below isn’t a valid layout. Fix it to use the editor.</p>;
  const { doc, blocks } = layout; const text = (b: Block[]) => JSON.stringify({ ...doc, sections: b }, null, 2); const put = (b: Block[]) => onChange(text(b));
  const shift = (i: number, by: number) => { const j = i + by; if (j === 0 || j === blocks.length - 1) focus.current = j; put(move(blocks, i, by)); };   // at either end the pressed button switches off
  const take = (i: number, name: string) => { const after = text(remove(blocks, i)); setGone({ before: spec, after, i, name }); focus.current = i; onChange(after); };
  const kinds = Object.keys(parts).filter(k => platform === 'glow' || !parts[k].glowOnly).sort();
  return <div ref={box}>
    {blocks.map((b, i) => { const name = `${words(b.component ?? 'block')} (${b.id})`; return <div key={b.id ?? i} className="mt">
      <div className="row" style={{ flexWrap: 'wrap' }}><button type="button" className="btn sm ghost" data-block aria-expanded={open === b.id} onClick={() => setOpen(open === b.id ? '' : b.id)}>{name}{b.visible === false ? ', hidden' : ''}</button>
        <button type="button" className="btn sm ghost" disabled={i === 0} aria-label={`Move ${name} up`} onClick={() => shift(i, -1)}>Up</button>
        <button type="button" className="btn sm ghost" disabled={i === blocks.length - 1} aria-label={`Move ${name} down`} onClick={() => shift(i, 1)}>Down</button>
        <button type="button" className="btn sm ghost" aria-label={`${b.visible === false ? 'Show' : 'Hide'} ${name}`} onClick={() => put(show(blocks, i, b.visible === false))}>{b.visible === false ? 'Show' : 'Hide'}</button>
        <button type="button" className="btn sm ghost" disabled={blocks.length >= 30} aria-label={`Copy ${name}`} onClick={() => put(copy(blocks, i))}>Copy</button>
        <button type="button" className="btn sm ghost" aria-label={`Remove ${name}`} onClick={() => take(i, name)}>Remove</button></div>
      {open === b.id ? Object.entries((Object.hasOwn(parts, b.component) ? parts[b.component].props : undefined) ?? {}).map(([k, f]) => <div key={k} className="frow"><span className="small" style={{ minWidth: 130 }}>{words(k)}{f.required ? ' (needed)' : ''}</span><div className="grow"><Prop name={k} f={f} value={b.props?.[k]} set={v => put(setProp(blocks, i, k, v))} /></div></div>) : null}
    </div>; })}
    {gone && gone.after === spec ? <p className="small" role="status">{gone.name} removed. <button type="button" className="btn sm ghost" onClick={() => { focus.current = gone.i; onChange(gone.before); }}>Undo</button></p> : null}
    <div className="row mt"><select aria-label="Block to add" value={kinds.includes(pick) ? pick : ''} disabled={blocks.length >= 30} onChange={e => setPick(e.target.value)}><option value="">{blocks.length >= 30 ? 'A screen has at most 30 blocks' : 'Choose a block…'}</option>
      {kinds.map(k => <option key={k} value={k}>{words(k)}</option>)}</select>
      <button type="button" className="btn sm ghost" disabled={!kinds.includes(pick) || blocks.length >= 30} onClick={() => { const x = add(blocks, pick); focus.current = x.length - 1; put(x); setOpen(x[x.length - 1].id); }}>Add</button></div>
  </div>;
}
