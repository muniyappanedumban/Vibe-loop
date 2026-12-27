/* Design library (owner 14 Dec 2026): every ready-made design, twelve at a time, each with its own show/hide switch. New ones arrive as data on
   the server and are shown unless hidden here. GET and PUT /admin/maker/templates. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { SavedFilterBar } from './SavedFilterBar';
import { SwitchHere } from '../TurnOn';

type Step = (string | number)[];
type Item = { id: string; set: string; name: string; look: string; ops: Step[]; on: boolean };
type Sets = Record<string, { name: string; w: number; h: number; fields: { key: string; label: string; hint?: string }[] }>;
type View = { items: Item[]; total: number; all: number; hidden: number; next: number | null; page: number; sets: Sets; setsOff?: string[] };
const PEN = { bg: '#fffaf0', ink: '#3b2300', soft: '#6b5638', accent: '#c2410c', onAccent: '#ffffff' } as Record<string, string>;      // one colour set is enough to see the arrangement; people pick their own

/** The design with its field names in place of words: where things go, not the person's finished picture. */
export function Preview({ item, set }: { item: Item; set: Sets[string] }) {
  const label = (k: unknown) => set.fields.find(f => f.key === k)?.label ?? String(k);
  return <svg viewBox={`0 0 ${set.w} ${set.h}`} role="img" aria-label={item.name} style={{ width: '100%', height: 190, opacity: item.on ? 1 : 0.4 }}>{item.ops.map((o, i) => {
    const n = (j: number) => Number(o[j]) || 0; const c = (j: number) => PEN[String(o[j])] ?? 'none';
    if (o[0] === 'r') return <rect key={i} x={n(1)} y={n(2)} width={n(3)} height={n(4)} fill={c(5)} rx={n(6)} opacity={n(7)} />;
    if (o[0] === 'c') return <circle key={i} cx={n(1)} cy={n(2)} r={n(3)} fill={c(4)} opacity={n(5)} />;
    if (o[0] === 'p') return <path key={i} d={String(o[1])} fill={c(2)} stroke={c(3)} strokeWidth={n(4)} opacity={n(5)} strokeLinecap="round" strokeLinejoin="round" />;
    if (o[0] === 'f') return <rect key={i} x={n(1)} y={n(2)} width={n(3)} height={n(4)} fill="#9aa7c7" />;
    const words = label(o[1]); const size = Math.min(n(6), n(4) / Math.max(4, words.length) / 0.6); const a = o[9] === 'm' ? 'middle' : o[9] === 'e' ? 'end' : 'start';
    return <text key={i} x={n(2) + (a === 'middle' ? n(4) / 2 : a === 'end' ? n(4) : 0)} y={n(3) + (o[10] === 'm' ? n(5) / 2 + size * 0.35 : o[10] === 'b' ? n(5) - size * 0.3 : size)} fontSize={size} fontWeight={n(8) || 400} textAnchor={a} fill={c(7)}>{words}</text>;
  })}</svg>;
}

export function DesignLibraryCard() {
  const { Card, Toggle, Gate } = KIT;
  const [kind, setKind] = useState(''); const [q, setQ] = useState(''); const [find, setFind] = useState(''); const [start, setStart] = useState(0); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const r = useApi<View>(`/admin/maker/templates?start=${start}${kind ? `&kind=${kind}` : ''}${find ? `&q=${encodeURIComponent(find)}` : ''}`);
  const show = async (ids: string[], on: boolean, what: string) => {
    if (busy) return; setBusy(true); setMsg('');
    try { await api('/admin/maker/templates', { method: 'PUT', body: { ids, on } }); setMsg(`${what}: ${on ? 'shown' : 'hidden'}`); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  const kindOn = async (set: string, on: boolean, name: string) => {      // a whole kind on or off; each design's own switch is kept
    if (busy) return; setBusy(true); setMsg('');
    try { await api('/admin/maker/sets', { method: 'PUT', body: { set, on } }); setMsg(`${name}: ${on ? 'on' : 'off'} for everyone`); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  return <Card title="Ready-made designs">
    <form className="row" style={{ flexWrap: 'wrap' }} onSubmit={e => { e.preventDefault(); setStart(0); setFind(q.trim()); }}>
      <select aria-label="Kind" value={kind} onChange={e => { setKind(e.target.value); setStart(0); }}><option value="">All kinds</option>{Object.entries(r.data?.sets ?? {}).map(([k, s]) => <option key={k} value={k}>{s.name}</option>)}</select>
      <input aria-label="Search designs" placeholder="Search: diwali, tea, school" maxLength={60} value={q} onChange={e => setQ(e.target.value)} /><button className="btn sm ghost">Search</button></form>
    <SavedFilterBar table="designs" f={{ kind: [kind, setKind], q: [find, v => { setQ(v); setFind(v); }] }} then={() => setStart(0)} />
    {msg ? <p className="note" role="status">{msg}</p> : null}
    <Gate rs={[r]}>{() => { const d = r.data!; return <>
      <p className="note">{d.all} designs, {d.hidden} hidden. {d.total ? `Showing ${start + 1} to ${start + d.items.length} of ${d.total}.` : 'Nothing found.'} A hidden design cannot be chosen by anyone; designs people saved earlier stay theirs.</p>
      <p style={{ margin: '4px 0 8px' }}><SwitchHere k={'heroPosters'} /> <small style={{ opacity: 0.7 }}>Hero poster and Hero story: the person's own photo in a film-poster scene with a drawn crew; ten kinds of person. Needs the Design library.</small></p>
    <p style={{ margin: '4px 0 8px' }}><SwitchHere k={'designToProfile'} /> <small style={{ opacity: 0.7 }}>A design as my profile picture (square) or my cover (cover size); sent only when Save is tapped on the profile page.</small></p>
      <div className="row" style={{ flexWrap: 'wrap', gap: 12, marginBottom: 10 }}>{Object.entries(d.sets).map(([k, st]) => { const on = !(d.setsOff ?? []).includes(k);
        return <span key={k} className="row" style={{ gap: 6 }}><Toggle on={on} disabled={busy} label={`${st.name} on for everyone`} onClick={() => kindOn(k, !on, st.name)} />{st.name}</span>; })}</div>
      <div className="row" style={{ marginBottom: 10 }}><button className="btn sm ghost" disabled={busy || !d.items.length} onClick={() => show(d.items.map(x => x.id), false, 'These designs')}>Hide these {d.items.length}</button>
        <button className="btn sm ghost" disabled={busy || !d.items.length} onClick={() => show(d.items.map(x => x.id), true, 'These designs')}>Show these {d.items.length}</button></div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 14 }}>{d.items.map(x => <div key={x.id}><Preview item={x} set={d.sets[x.set]} />
        <div className="row" style={{ justifyContent: 'space-between' }}><span><b>{x.name}</b><br /><span className="note">{d.sets[x.set].name}</span></span><Toggle on={x.on} disabled={busy} label={`Show ${x.name}`} onClick={() => show([x.id], !x.on, x.name)} /></div></div>)}</div>
      <div className="row mt"><button className="btn sm ghost" disabled={start === 0} onClick={() => setStart(Math.max(0, start - d.page))}>Back</button><button className="btn sm ghost" disabled={d.next == null} onClick={() => setStart(d.next ?? start)}>Next {d.page}</button></div>
    </>; }}</Gate>
  </Card>;
}
