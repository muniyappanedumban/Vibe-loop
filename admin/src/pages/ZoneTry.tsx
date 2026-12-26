/* Zones page, moving places (zoneMoves, OFF): choose many places and one zone; then see what the unsaved list would change. Nothing is written here: saving and the earlier versions stay on the page.
   POST /admin/zones/try. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { diff, plainPath } from '../settingsDiff';
import { movePlaces, type Zone, type Zones } from '../zones';

type Pair = { from: string; to: string; accounts: number | null; was: unknown; now: unknown };
type Tried = { moved: { kind: 'states' | 'districts' | 'pins'; place: string; from: string; to: string }[]; movedAll: number; pairs: Pair[]; pairsAll: number; unknown: { kind: string; place: string }[];
  gone: { zone: string; settings: boolean; schedules: string[]; festivals: string[]; prices: number }[]; parents: boolean; least: number };
const KIND: Record<string, string> = { states: 'State', districts: 'District', pins: 'PIN code' };

export function MovePlaces({ zs, onMove }: { zs: Zones; onMove: (z: Zones) => void }) {
  const { Card } = KIT; const [text, setText] = useState(''); const [to, setTo] = useState(''); const [said, setSaid] = useState<string | null>(null);
  const go = () => { const r = movePlaces(zs, text, to); if (r.n) onMove(r.zs); setText(r.bad.join(', ')); setSaid([r.n ? `${r.n} ${r.n === 1 ? 'place is' : 'places are'} in ${to} now. Not saved yet.` : '', r.bad.length ? `Not read: ${r.bad.length}. They stay in the box.` : ''].filter(Boolean).join(' ') || 'Nothing to move.'); };
  return <Card title="Move places"><p className="muted small">States (TN), districts (TN:salem) or PIN codes, with a comma between. They leave the zone they are in.</p>
    <label className="small">Places<textarea rows={3} value={text} onChange={e => setText(e.target.value)} placeholder="TN, TN:salem, 641002" /></label>
    <label className="small">New zone <select value={to} onChange={e => setTo(e.target.value)}><option value="">Choose</option>{zs.map(([k, z]) => <option key={k} value={k}>{z.name || k}</option>)}</select></label>
    <div className="row mt"><button className="btn sm ghost" disabled={!text.trim() || !to} onClick={go}>Move them</button></div>
    {said ? <p className="small" role="status">{said}</p> : null}</Card>;
}

export function ZoneTry({ zs, dirty }: { zs: Zones; dirty: boolean }) {
  const [d, setD] = useState<Tried | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setD(null); setErr(null); }, [zs]);      // an answer is only for the list it was asked for
  if (!dirty) return null;
  const list: Record<string, Zone> = Object.fromEntries(zs); const name = (k: string) => list[k]?.name || k;
  const look = async () => { setBusy(true); setErr(null); try { setD(await api<Tried>('/admin/zones/try', { method: 'POST', body: { zones: list } })); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  const file = () => { if (!d) return; const cell = (s: string) => `"${(/^[=+\-@]/.test(s) ? "'" + s : s).replace(/"/g, '""')}"`; const rows = [['Kind', 'Place', 'Now', 'After'], ...d.moved.map(m => [KIND[m.kind], m.place, m.from, m.to]), ...d.unknown.map(u => [KIND[u.kind] ?? u.kind, u.place, 'Not in our list of places', ''])];
    const u = URL.createObjectURL(new Blob(['\ufeff' + rows.map(r => r.map(cell).join(',')).join('\r\n')], { type: 'text/csv;charset=utf-8' })); const a = document.createElement('a'); a.href = u; a.download = 'zones-what-changes.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); };
  return <div className="mt"><button className="btn sm ghost" disabled={busy} onClick={look}>{busy ? 'Looking…' : 'See what changes'}</button>
    {err ? <p className="small" role="alert">{err}</p> : null}
    {d ? <div role="region" aria-label="What changes" className="reviewbox">
      {!d.pairs.length && !d.gone.length ? <p className="small">No place changes its zone.</p> : null}
      {d.pairs.map(p => { const c = diff(p.was, p.now); return <div key={p.from + '>' + p.to} className="mt"><b>{p.from === p.to ? name(p.to) : `${name(p.from)} to ${name(p.to)}`}</b>
        <span className="small muted">{' '}{p.accounts === null ? `fewer than ${d.least} accounts` : p.accounts === 1 ? '1 account' : `${p.accounts.toLocaleString('en-IN')} accounts`}</span>
        {c.length ? <table><thead><tr><th>Setting</th><th>Now</th><th>After</th></tr></thead><tbody>{c.slice(0, 50).map(x => <tr key={x.path}><td title={x.path}>{plainPath(x.path)}</td><td className="muted">{x.a}</td><td><b>{x.b}</b></td></tr>)}</tbody></table> : <p className="small muted">The settings of both zones are the same.</p>}
        {c.length > 50 ? <p className="small muted">And {c.length - 50} more.</p> : null}</div>; })}
      {d.pairsAll > d.pairs.length ? <p className="small muted">And {d.pairsAll - d.pairs.length} more pairs of zones.</p> : null}
      {d.gone.map(g => <p key={g.zone} className="small"><b>{g.zone}</b> goes away. {[g.settings ? 'It has settings of its own' : '', g.prices ? `${g.prices} price rules name it` : '', g.schedules.length ? `planned switches: ${g.schedules.join(', ')}` : '', g.festivals.length ? `festivals: ${g.festivals.join(', ')}` : ''].filter(Boolean).join('; ') || 'Nothing else names it'}.</p>)}
      {d.unknown.length ? <p className="small">Not in our list of places: {d.unknown.slice(0, 12).map(u => u.place).join(', ')}{d.unknown.length > 12 ? ` and ${d.unknown.length - 12} more` : ''}. They reach nobody until the list has them.</p> : null}
      {d.movedAll ? <details><summary>{d.movedAll === 1 ? '1 place' : `${d.movedAll} places`} with a new zone</summary><table><thead><tr><th>Place</th><th>Now</th><th>After</th></tr></thead><tbody>{d.moved.slice(0, 100).map(m => <tr key={m.kind + m.place}><td>{KIND[m.kind]} {m.place}</td><td className="muted">{m.from}</td><td>{m.to}</td></tr>)}</tbody></table>{d.movedAll > 100 ? <p className="small muted">The file has {d.moved.length === d.movedAll ? 'all of them' : `the first ${d.moved.length}`}.</p> : null}</details> : null}
      {d.moved.length || d.unknown.length ? <button className="btn sm ghost mt" onClick={file}>Save as a file</button> : null}
      <p className="small muted">Prices with a zone rule keep to the exact zone. After saving, the list from before stands under Earlier versions.</p></div> : null}</div>;
}
