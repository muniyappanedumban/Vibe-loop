// The starter list for small shops (owner 21 Dec, next phase idea 59; server next_shop.py, switch kiranaCatalogue OFF). Names and units only, never prices.
import { noted } from '../noted';
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type Line = { name: string; unit: string; kind: string };
export const linesOf = (s: string): Line[] => s.split('\n').map(x => x.split('|').map(y => y.trim())).filter(x => x[0] && x[0].length >= 2).map(([name, unit = '', kind = '']) => ({ name: name.slice(0, 80), unit: unit.slice(0, 20), kind: kind.slice(0, 40) }));
export const textOf = (l: Line[]) => l.map(x => [x.name, x.unit, x.kind].filter((y, i) => y || i === 0).join(' | ')).join('\n');

export function ShopStarter() {
  const { Card } = KIT; const q = useApi<{ items: Line[]; v: number }>('/admin/shop/starter-list');
  const [text, setText] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (q.data) setText(textOf(q.data.items)); }, [q.data]);
  if (q.error) return <Card title="Starter list for small shops"><Off r={q} /></Card>;
  if (!q.data) return <Card title="Starter list for small shops"><p className="muted">Loading…</p></Card>;
  const items = linesOf(text);
  const save = async () => {
    const reason = await noted('Save the starter list.\nWhy? (3 characters or more; kept in the activity record)');
    if (reason === null || reason.trim().length < 3) { setMsg('Not saved: write a reason.'); return; }
    setBusy(true);
    try { await api('/admin/shop/starter-list', { method: 'PUT', body: { items, was: q.data!.v, reason: reason.trim() } }); setMsg('Saved successfully.'); q.reload(); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); q.reload(); } finally { setBusy(false); }
  };
  return <Card title="Starter list for small shops">
    <p className="muted">One item a line: name | unit | kind. No prices: each shop writes its own. Shown only where the switch “Starter list for small shops” is on.</p>
    <textarea aria-label="Starter list" rows={12} style={{ width: '100%' }} value={text} onChange={e => setText(e.target.value)} />
    <p className="muted">{items.length} items{items.length > 500 ? ' (500 at most)' : ''}</p>
    <button className="btn sm" disabled={busy || items.length > 500} onClick={save}>Save</button>{msg ? <p role="status">{msg}</p> : null}
  </Card>;
}
