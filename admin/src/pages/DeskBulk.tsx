/* Many rows at once in the desks of the shop: first the server says what may be done to each chosen row, then one thing is chosen, and each row goes to the desk's own address. */
import { inParts } from '../bulkRun';
import { useEffect, useState } from 'react';
import { api } from '../api';
import { deskMany, type DeskCard } from '../deskBulk';
import { filledIn, typedOf, type Field } from '../shopDesk';
import { BulkBar, type BulkAct, type Picked } from './BulkBar';

export function DeskBulk({ desk, p, done }: { desk: string; p: Picked; done: () => void }) {
  const [cards, setCards] = useState<DeskCard[] | null>(null), [err, setErr] = useState(''), [act, setAct] = useState(''), [field, setField] = useState(''), [typed, setTyped] = useState<string | boolean>(''); const key = p.ids.join('\n');
  useEffect(() => { setCards(null); setErr(''); setAct(''); if (!key) return; let live = true;
    const got: DeskCard[] = [];      // the server looks at 100 at a time
    const t = setTimeout(() => inParts(key.split('\n'), 100, async ids => { got.push(...(await api<{ items: DeskCard[] }>(`/admin/shop/desk-cards/${desk}`, { method: 'POST', body: { ids } })).items); return { done: ids }; }).then(() => { if (live) setCards(got); }, e => { if (live) setErr((e as Error).message); }), 400); return () => { live = false; clearTimeout(t); }; }, [desk, key]);
  if (!p.on) return null;
  const list = deskMany(cards ?? []), a = list.find(x => x.key === act), f: Field | undefined = a?.fields.find(x => x.key === field) ?? a?.fields[0], v = f ? typed === '' && f.kind === 'switch' ? false : typed : '';
  const mine = (id: string) => cards?.find(c => c.id === id)?.actions.find(x => x.key === act);
  const values = (id: string) => { const fs = mine(id)?.fields ?? []; if (!f) return { values: {}, problem: null }; return filledIn(fs, { [f.key]: v }); };      // the other fields of the row go back as they are
  const one: BulkAct[] = a ? [{ key: a.key, name: f ? `${a.name}: ${f.name}` : a.name, danger: a.danger, no: id => (!mine(id) ? 'Not possible for this one now' : f && !mine(id)!.fields?.some(x => x.key === f.key) ? 'It doesn’t have this' : values(id).problem),
    each: (id, reason) => api(`/admin/shop/desks/${desk}/${encodeURIComponent(id)}`, { method: 'POST', body: { action: a.key, reason, values: values(id).values } }) }] : [];
  return <BulkBar p={p} name={id => cards?.find(c => c.id === id)?.title ?? id} acts={one} done={done}>
    {!p.ids.length ? null : err ? <span className="small" role="alert">{err}</span> : !cards ? <span className="small muted">Looking…</span> : !list.length ? <span className="small muted">Nothing can be done to these together. Open them one by one.</span>
      : <select aria-label="What to do with them" value={act} onChange={e => { setAct(e.target.value); setField(''); setTyped(''); }}><option value="">What to do…</option>{list.map(x => <option key={x.key} value={x.key}>{x.name} ({x.n})</option>)}</select>}
    {a && a.fields.length > 1 ? <select aria-label="What to change" value={f?.key} onChange={e => { setField(e.target.value); setTyped(''); }}>{a.fields.map(x => <option key={x.key} value={x.key}>{x.name}</option>)}</select> : null}
    {f ? f.kind === 'switch' ? <label className="small"><input type="checkbox" checked={v === true} onChange={e => setTyped(e.target.checked)} /> {f.name}</label>
      : f.kind === 'choice' ? <select aria-label={f.name} value={String(typed === '' ? typedOf(f) : typed)} onChange={e => setTyped(e.target.value)}>{f.choices?.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
        : <input aria-label={f.name} placeholder={f.name} type={f.kind === 'date' ? 'date' : f.kind === 'time' ? 'time' : 'text'} value={String(typed)} onChange={e => setTyped(e.target.value)} /> : null}
  </BulkBar>;
}
