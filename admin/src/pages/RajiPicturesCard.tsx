// RAJI pictures from words, and short videos from them (rajiPictures, rajiPictureClips; OFF). GET/PUT /admin/raji/pictures, POST …/test, the list of pictures to look at.
// Neither switch can be turned on before "Test the server" has passed; when the server stops answering the part says "Waits for the server" by itself.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { sure } from '../Ask';
import { codeWord } from '../plainWords';

type Cfg = { server: string; servers: string[]; ready: boolean; state: string; perDay: number; perMonth: Record<string, number>; perDayAll: number; waiting: number; people: boolean; refuse: string[]; test: { ok: boolean; say: string; at: number } | null;
  parts: { key: string; name: string; on: boolean; state: string }[]; jobs: Record<string, number>; tools: { name: string; ready: boolean; say: string; where: string }[]; note: string };
type Pic = { id: string; words: string; at: number; state: string; by: string; why: string | null; kind?: string; cards?: number };
const LISTS = [['checking', 'To look at'], ['done', 'Shown'], ['hidden', 'Not shown']] as const;

export default function RajiPicturesCard() {
  const { Card, Pill } = KIT; const [d, setD] = useState<Cfg | null>(null), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false), [list, setList] = useState<(typeof LISTS)[number][0]>('checking'), [items, setItems] = useState<Pic[]>([]), [seen, setSeen] = useState<Record<string, string | null>>({}), [why, setWhy] = useState('');
  const load = useCallback(async () => { setD(await api<Cfg>('/admin/raji/pictures')); setItems((await api<{ items: Pic[] }>(`/admin/raji/pictures/list?state=${list}`)).items); }, [list]);
  useEffect(() => { load().catch(e => setMsg((e as Error).message)); }, [load]);
  const run = async (f: () => Promise<string | void>) => { setBusy(true); setMsg(''); try { const m = await f(); await load(); if (m) setMsg(m); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const save = (body: Record<string, unknown>) => run(async () => { await api('/admin/raji/pictures', { method: 'PUT', body }); return 'Saved successfully.'; });
  const turn = (key: string, on: boolean) => run(async () => { const base = (await api<{ layers: Record<string, Record<string, unknown>> }>('/admin/config/layers')).layers.base ?? {};
    await api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...(base.features as Record<string, unknown> ?? {}), [key]: on } } }); return on ? 'Turned on' : 'Turned off'; });
  const say = async (p: Pic, what: 'show' | 'hide' | 'delete') => { if (what === 'delete' && !await sure('Delete this picture? It can’t be brought back.')) return; void run(async () => { await api(`/admin/raji/pictures/${p.id}`, { method: 'POST', body: { do: what, why } }); setWhy(''); }); };
  const num = (label: string, v: number, put: (n: number) => void) => <tr><td>{label}</td><td><input key={`${label}${v}`} className="narrow" type="number" min={0} aria-label={label} defaultValue={v} disabled={busy} onBlur={e => { const n = Number(e.target.value); if (Number.isInteger(n) && n >= 0 && n !== v) put(n); }} /></td></tr>;
  return <Card title="Pictures from words" extra={d ? <Pill tone={d.ready ? 'mint' : 'amber'}>{d.state}</Pill> : null}>
    {d ? <><p className="muted">{d.note}</p>
      <table className="tbl"><tbody>
        <tr><td>Our picture server</td><td><select aria-label="Our picture server" value={d.server} disabled={busy} onChange={e => save({ server: e.target.value })}><option value="">None: waits for the server</option>{d.servers.map(s => <option key={s} value={s}>{codeWord(s)}</option>)}</select></td></tr>
        <tr><td>Test</td><td className="row" style={{ gap: 8 }}><button type="button" className="btn sm" disabled={busy || !d.server} onClick={() => run(async () => (await api<{ say: string }>('/admin/raji/pictures/test', { method: 'POST' })).say)}>Test the server</button><span>{d.test ? `${d.test.say} (${new Date(d.test.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })})` : 'Not tested yet'}</span></td></tr>
        {d.parts.map(p => <tr key={p.key}><td>{p.name}</td><td className="row" style={{ gap: 8 }}><button type="button" className="btn sm" aria-pressed={p.on} disabled={busy || (!p.on && !d.ready)} onClick={() => turn(p.key, !p.on)}>{p.on ? 'Turn off' : 'Turn on for everyone'}</button><Pill tone={p.state === 'On' ? 'mint' : p.state === 'Off' ? 'gray' : 'amber'}>{p.state}</Pill><span className="muted">For one place, plan or person: the Switches page, {p.key}</span></td></tr>)}
        {num('Pictures a person can make a day', d.perDay, n => save({ perDay: n }))}{Object.entries(d.perMonth).map(([k, v]) => <FragmentRow key={k}>{num(`A month, plan ${k}`, v, n => save({ perMonth: { [k]: n } }))}</FragmentRow>)}
        {num('A day for everybody together (the cost stop)', d.perDayAll, n => save({ perDayAll: n }))}{num('Most pictures waiting at once', d.waiting, n => save({ waiting: Math.max(1, n) }))}
        <tr><td>Grown people in pictures (never real people, never children)</td><td><button type="button" className="btn sm" aria-pressed={d.people} disabled={busy} onClick={() => save({ people: !d.people })}>{d.people ? 'Allowed: stop it' : 'Not allowed: allow it'}</button></td></tr>
        <tr><td>More refused words, with commas</td><td><input key={d.refuse.join()} aria-label="More refused words" style={{ width: '100%' }} defaultValue={d.refuse.join(', ')} disabled={busy} onBlur={e => e.target.value !== d.refuse.join(', ') && save({ refuse: e.target.value.split(',').map(w => w.trim()).filter(Boolean) })} /></td></tr>
      </tbody></table>
      <h4>Also possible with programs LoopVib already has</h4>
      <table className="tbl"><tbody>{d.tools.map(t => <tr key={t.name}><td>{t.name}</td><td><Pill tone={t.ready ? 'mint' : 'amber'}>{t.say}</Pill></td><td className="muted">{t.where}</td></tr>)}</tbody></table>
      <h4>Pictures</h4>
      <div className="row" style={{ gap: 6 }}>{LISTS.map(([k, n]) => <button key={k} type="button" className={'chip' + (list === k ? ' on' : '')} disabled={busy} onClick={() => setList(k)}>{n}</button>)}<input aria-label="Why" placeholder="Why, when you hide or delete" value={why} maxLength={300} onChange={e => setWhy(e.target.value)} /></div>
      {items.length ? <table className="tbl"><tbody>{items.map(p => <tr key={p.id}><td>{p.id in seen ? seen[p.id] ? <img alt={p.words} src={`data:image/jpeg;base64,${seen[p.id]}`} style={{ maxWidth: 220, borderRadius: 8 }} /> : 'Gone' : <button type="button" className="btn sm" disabled={busy} onClick={() => run(async () => { const r = await api<{ jpg: string | null }>(`/admin/raji/pictures/${p.id}/image`); setSeen(s => ({ ...s, [p.id]: r.jpg })); })}>Look at it</button>}</td>
        <td>{p.words}{p.kind === 'series' ? ` · a series of ${p.cards} cards (the first is shown)` : ''}<br /><span className="muted">@{p.by}{p.why ? `, ${p.why}` : ''}</span></td><td className="row" style={{ gap: 6 }}>{p.state !== 'done' ? <button type="button" className="btn sm" disabled={busy || !seen[p.id]} onClick={() => say(p, 'show')}>Show it</button> : null}{p.state !== 'hidden' ? <button type="button" className="btn sm" disabled={busy || why.trim().length < 3} onClick={() => say(p, 'hide')}>Don’t show it</button> : null}<button type="button" className="btn sm" disabled={busy || why.trim().length < 3} onClick={() => say(p, 'delete')}>Delete</button></td></tr>)}</tbody></table> : <p className="muted">Nothing here.</p>}</> : null}
    {msg ? <p role="status">{msg}</p> : null}
  </Card>;
}
const FragmentRow = ({ children }: { children: React.ReactNode }) => <>{children}</>;
