/* Zones: which states, districts and PIN codes each one covers, on a simple map, with what overlaps. Earlier lists can be put back.
   GET/PUT /admin/zones, GET /admin/zones/history. Settings per zone stay in their own layer. */
import { Many, PickBox } from './BulkBar';
import { ReviewSave } from './ReviewSave';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { ZoneMap } from './ZoneMap';
import { ZoneHeat } from './ZoneHeat';
import { MovePlaces, ZoneTry } from './ZoneTry';
import { PLACE, code, stateZone, zoneWarnings, type Zone, type Zones as List } from '../zones';
import { codeWord } from '../plainWords';

type Past = { at: number; by: string; zones: Record<string, Zone> };
const LEVELS = ['region', 'zone', 'city', 'town', 'local_area'];
const list = (s: string) => [...new Set(s.split(/[,\n]/).map(x => x.trim()).filter(Boolean))];
const when = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

/** The review list leaves out the country list: every zone is inside India. */
const forReview = (zs: [string, Record<string, unknown>][]) => Object.fromEntries(zs.map(([k, { countries: _c, ...z }]) => [k, z]));
export function Zones() {
  const { Card, Pill } = KIT;
  const [saved, setSaved] = useState(''); const [tag, setTag] = useState(''); const [zs, setZs] = useState<List | null>(null); const [names, setNames] = useState<Record<string, string>>({}); const [past, setPast] = useState<Past[]>([]);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [at, setAt] = useState<string | null>(null); const [nk, setNk] = useState(''); const [moves, setMoves] = useState(false);
  const load = useCallback(async () => { try {
    const h = await api<{ tag: string; items: Past[]; moves?: boolean }>('/admin/zones/history'); setPast(h.items); setTag(h.tag); setMoves(h.moves === true);      // first: a change in between is refused, never overwritten
    const z = Object.entries(await api<Record<string, Zone>>('/admin/zones')); setZs(z); setSaved(JSON.stringify(z));
    setNames(Object.fromEntries((await api<{ code: string; name: string }[]>('/geo/states')).map(s => [code(s.code), s.name])));
  } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!zs) return <Card title="Zones"><p className="muted" role="status">{msg ?? 'Loading…'}</p></Card>;
  const dirty = JSON.stringify(zs) !== saved; const warn = zoneWarnings(zs, names);
  const set = (i: number, p: Partial<Zone>) => setZs(zs.map((x, j) => (j === i ? [x[0], { ...x[1], ...p }] : x)));
  const up = (i: number) => { const n = [...zs]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; setZs(n); };
  const save = async () => { setBusy(true); setMsg(null); try { await api('/admin/zones?was=' + tag, { method: 'PUT', body: Object.fromEntries(zs) }); await load(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const move = (state: string, key: string) => setZs(zs.map(([k, z]) => { const rest = (z.states ?? []).filter(s => code(s) !== state); return [k, k === key ? { ...z, states: [...rest, state] } : z.states ? { ...z, states: rest } : z]; }));
  const hue = (k: string) => `hsl(${205 + Math.max(0, zs.findIndex(x => x[0] === k)) * 37 % 90} 70% 88%)`      /* blues to violets only: no green (owner) */;
  return <><ZoneHeat /><ZoneMap zs={zs} setShapes={(k, sh) => setZs(zs.map(x => (x[0] === k ? [x[0], { ...x[1], shapes: sh.length ? sh : undefined }] : x)))} />
  <div className="grid g2-1">
    <Card title="Zones" extra={<Pill tone={dirty ? 'amber' : 'gray'}>{dirty ? 'Unsaved' : 'Saved successfully.'}</Pill>}>
      <p className="muted small">A PIN code decides first, then the district, the state and the country. If two zones cover the same place, the higher one wins.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <Many ids={zs.map(x => x[0])} name={k => zs.find(x => x[0] === k)?.[1].name || k} done={() => undefined} acts={[
        ...LEVELS.map(l => ({ key: l, name: `Level: ${l.replace('_', ' ')}`, plain: true, note: 'Nothing is live before you press Save zones.', no: (k: string) => (zs.find(x => x[0] === k)?.[1].level ?? 'region') === l ? 'Already so' : null, many: async (ids: string[]) => { setZs(zs.map(x => (ids.includes(x[0]) ? [x[0], { ...x[1], level: l }] : x))); return { done: ids }; } })),
        { key: 'out', name: 'Remove', danger: true, plain: true, note: 'Nothing is live before you press Save zones. Discard, or an earlier version, brings them back.', many: async ids => { setZs(zs.filter(x => !ids.includes(x[0]))); return { done: ids }; } }]}>{pk => zs.map(([k, z], i) => <div key={k} className="zrow">
        <div className="row">{pk.on ? <PickBox p={pk} id={k} name={k} /> : null}<code className="zk">{k}</code><input aria-label={`${k} name`} value={z.name ?? ''} onChange={e => set(i, { name: e.target.value })} />
          <select aria-label={`${k} level`} value={z.level ?? 'region'} onChange={e => set(i, { level: e.target.value })}>{LEVELS.map(l => <option key={l} value={l}>{l.replace('_', ' ')}</option>)}</select>
          <select aria-label={`${k} is part of`} value={z.parent ?? ''} onChange={e => set(i, { parent: e.target.value || undefined })}><option value="">Part of nothing</option>{zs.filter(x => x[0] !== k).map(x => <option key={x[0]} value={x[0]}>Part of {x[0]}</option>)}</select>
          <button className="btn sm ghost" disabled={!i} aria-label={`Move ${k} up`} onClick={() => up(i)}>Up</button>
          <a className="link small" href={'#/navigation?layer=zone:' + k}>Settings</a>
          <button className="btn sm danger" aria-label={`Remove ${k}`} onClick={() => setZs(zs.filter((_, j) => j !== i))}>Remove</button></div>
        {(['states', 'districts', 'pins'] as const).map(f => <label key={f} className="small">{{ states: 'States (short codes, for example TN)', districts: 'Districts (for example TN:salem)', pins: 'PIN codes' }[f]}
          <input key={JSON.stringify(z[f] ?? [])} defaultValue={(z[f] ?? []).join(', ')} onBlur={e => { const v = list(e.target.value); const n = f === 'states' ? v.map(x => x.toUpperCase()) : v; if (n.join() !== (z[f] ?? []).join()) set(i, { [f]: n }); }} /></label>)}
      </div>)}</Many>
      <form className="row mt" onSubmit={e => { e.preventDefault(); const k = nk.trim().toUpperCase(); if (/^[A-Z0-9_-]{1,30}$/.test(k) && !zs.some(x => x[0] === k)) { setZs([[k, { name: k, countries: [] }], ...zs]); setNk(''); } else setMsg('A new zone needs its own short name: letters, digits, - or _'); }}>
        <input aria-label="New zone" placeholder="NEW-ZONE" value={nk} onChange={e => setNk(e.target.value)} maxLength={30} /><button className="btn sm ghost" disabled={!nk.trim()}>Add zone</button></form>
      {moves ? <ZoneTry zs={zs} dirty={dirty} /> : null}
      <ReviewSave was={forReview(JSON.parse(saved))} now={forReview(zs)} dirty={dirty} busy={busy} msg="Every save is kept in the history." onDiscard={() => setZs(JSON.parse(saved))} onSave={save} label="Save zones" />
    </Card>
    <div>
      <Card title="States by zone"><p className="muted small">The zone each state gets. Pick a state to move it. A dashed border means no zone lists it.</p>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(9, minmax(0, 1fr))', gap: 3 }}>{Object.entries(PLACE).map(([s, [r, c]]) => { const z = stateZone(zs, s); return <button key={s} type="button" aria-pressed={at === s} aria-label={`${names[s] ?? s}: ${z.key}`} title={`${names[s] ?? s}: ${z.key}`} onClick={() => setAt(at === s ? null : s)}
          style={{ gridRow: r + 1, gridColumn: c, background: hue(z.key), color: '#1a1a2e', border: at === s ? '2px solid #1a1a2e' : z.listed ? '1px solid transparent' : '1px dashed #555', borderRadius: 6, padding: '6px 0', fontSize: 11, overflow: 'hidden' }}><b>{s}</b><br /><small>{z.key.slice(0, 6)}</small></button>; })}</div>
        {at ? <label className="small">{names[at] ?? at} belongs to <select value={stateZone(zs, at).listed ? stateZone(zs, at).key : ''} onChange={e => move(at, e.target.value)}><option value="">no zone</option>{zs.map(([k]) => <option key={k} value={k}>{codeWord(k)}</option>)}</select></label> : null}</Card>
      {moves ? <MovePlaces zs={zs} onMove={setZs} /> : null}
      <Card title="Overlaps and gaps">{warn.length ? <ul className="small">{warn.map(w => <li key={w}>{w}</li>)}</ul> : <p className="muted">None found.</p>}</Card>
      <Card title="Earlier versions">{past.length ? past.map(p => <div key={p.at} className="row small"><span className="grow">Until {when(p.at)}, changed by {p.by}: {Object.keys(p.zones).length} zones</span>
        <button className="btn sm ghost" onClick={() => { setZs(Object.entries(p.zones)); setMsg('Loaded. Check it, then save.'); }}>Use this</button></div>) : <p className="muted">No earlier versions yet.</p>}</Card>
    </div>
  </div></>;
}
