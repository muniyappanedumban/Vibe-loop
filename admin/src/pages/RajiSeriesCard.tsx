// RAJI series posts (rajiSeries, OFF; owner 28 Dec): topic packs with their words, the daily limit, and how many series are in the queue. GET/PUT /admin/raji/series.
// The cards themselves are looked at in the "Pictures from words" lists above (a series is one row there, with its card count). The switch is in All switches.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Pack = { on: boolean; name: string; prompt: string; hero: string; title: string; swipe: string; closing: string; never: string[]; cards: number; items: number; rules: string; colour: string; ink: string };
type Cfg = { on: boolean; ready: boolean; perDay: number; maxCards: number; packs: Record<string, Pack>; jobs: Record<string, number>; note: string };

export default function RajiSeriesCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Cfg | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false), [open, setOpen] = useState('');
  const load = useCallback(async () => setD(await api<Cfg>('/admin/raji/series')), []);
  useEffect(() => { load().catch(e => setMsg((e as Error).message)); }, [load]);
  const save = async (body: Record<string, unknown>) => { setBusy(true); setMsg(''); try { await api('/admin/raji/series', { method: 'PUT', body }); await load(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const pack = (k: string, body: Record<string, unknown>) => save({ packs: { [k]: body } });
  const text = (k: string, field: keyof Pack, label: string, v: string, long = false) => <tr><td>{label}</td><td>{long
    ? <textarea aria-label={label} key={`${k}${field}${v}`} defaultValue={v} rows={3} style={{ width: '100%' }} disabled={busy} onBlur={e => e.target.value !== v && pack(k, { [field]: e.target.value })} />
    : <input aria-label={label} key={`${k}${field}${v}`} defaultValue={v} style={{ width: '100%' }} disabled={busy} onBlur={e => e.target.value !== v && pack(k, { [field]: e.target.value })} />}</td></tr>;
  const num = (label: string, v: number, put: (n: number) => void, min = 0) => <tr><td>{label}</td><td><input key={`${label}${v}`} className="narrow" type="number" min={min} aria-label={label} defaultValue={v} disabled={busy} onBlur={e => { const n = Number(e.target.value); if (Number.isFinite(n) && n !== v) put(n); }} /></td></tr>;
  return <Card title="Series posts by RAJI" extra={d ? <Pill tone={d.on ? (d.ready ? 'mint' : 'amber') : 'gray'}>{d.on ? (d.ready ? 'On' : 'Waits for the picture server') : 'Off'}</Pill> : null}>
    {d ? <><p className="muted">{d.note}</p>
      <table className="tbl"><tbody>
        {num('Series a person can ask for a day', d.perDay, n => save({ perDay: n }))}{num('Most cards in a series', d.maxCards, n => save({ maxCards: n }), 2)}
        <tr><td>In the queue</td><td>{Object.keys(d.jobs).length ? Object.entries(d.jobs).map(([k, n]) => `${k}: ${n}`).join(' · ') : 'none'}</td></tr>
      </tbody></table>
      <h4>Topics</h4>
      <table className="tbl"><tbody>{Object.entries(d.packs).map(([k, p]) => <tr key={k}><td><b>{p.name}</b><br /><span className="muted">{p.cards} cards, {p.items} items a card, title “{p.title}”</span></td>
        <td className="row" style={{ gap: 6 }}><button type="button" className="btn sm" aria-pressed={p.on} disabled={busy} onClick={() => pack(k, { on: !p.on })}>{p.on ? 'Turn off' : 'Turn on'}</button>
          <button type="button" className="btn sm" disabled={busy} onClick={() => setOpen(open === k ? '' : k)}>{open === k ? 'Close' : 'Words'}</button></td></tr>)}</tbody></table>
      {open && d.packs[open] ? <table className="tbl"><tbody>
        {text(open, 'name', 'Name', d.packs[open].name)}{text(open, 'prompt', 'What RAJI is asked ({n} = cards, {words} = the person’s words)', d.packs[open].prompt, true)}
        {text(open, 'rules', 'Text rules', d.packs[open].rules, true)}{text(open, 'hero', 'Drawing style', d.packs[open].hero)}{text(open, 'title', 'Title word (Day, Stop, Lesson)', d.packs[open].title)}
        {text(open, 'swipe', 'Swipe line', d.packs[open].swipe)}{text(open, 'closing', 'Closing card', d.packs[open].closing)}
        <tr><td>Never these words, with commas</td><td><input aria-label="Never these words" key={`${open}never${d.packs[open].never.join()}`} style={{ width: '100%' }} defaultValue={d.packs[open].never.join(', ')} disabled={busy} onBlur={e => e.target.value !== d.packs[open].never.join(', ') && pack(open, { never: e.target.value.split(',').map(x => x.trim()).filter(Boolean) })} /></td></tr>
        {num('Cards', d.packs[open].cards, n => pack(open, { cards: n }), 2)}{num('Items a card', d.packs[open].items, n => pack(open, { items: n }), 1)}
      </tbody></table> : null}
    </> : <p className="muted">{msg || 'Loading…'}</p>}
    {d && msg ? <p role="status">{msg}</p> : null}
  </Card>;
}
