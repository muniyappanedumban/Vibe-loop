/* Ad zones and app installs on the Ads pricing page (register of 14 Dec: the server had both, no page did).
   Zones (ad_zone_rules.py, features.adZones): a place with its own rules: what may be shown there, when and how often. A zone is switched off, never deleted.
   Installs (installtrack.py, features.installTrack): what the apps' own servers reported, counts only. */
import { noted } from '../noted';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, ApiError } from '../api';
import { TurnOn } from '../TurnOn';
import { switchName } from '../plainWords';
import { areaText, bodyOf, CLASSES, dayStart, dayText, districtText, emptyZone, formOf, idFor, PLACES, STAGES, type ZoneForm, type ZoneRule } from '../adZoneForm';

type Named = { code: string; name: string }; type District = { id: string; name: string };
const LINE = { display: 'grid', gap: 4, margin: '10px 0', maxWidth: 520 } as const;      // the label above its box
const hidden = (e: unknown) => e instanceof ApiError && [403, 404, 405].includes(e.status);
const msgOf = (e: unknown) => e instanceof Error ? e.message : 'That did not work.';

export function AdZoneRules() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<{ on: boolean; zones: ZoneRule[] } | null>(null); const [states, setStates] = useState<Named[]>([]); const [gone, setGone] = useState(false);
  const [form, setForm] = useState<ZoneForm | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setD(await api('/admin/adzones')); } catch (e) { if (hidden(e)) setGone(true); else setMsg(msgOf(e)); } }, []);
  useEffect(() => { load(); api<Named[]>('/geo/states').then(setStates).catch(() => setStates([])); }, [load]);
  if (gone) return <Card title="Ad zones"><TurnOn k="adZones" title="Ad zones" /></Card>;
  const names = new Map(states.map(s => [s.code, s.name]));
  const send = async (f: ZoneForm, id: string, question: string) => {
    const b = bodyOf(f); if (typeof b === 'string') { setMsg(b); return; }
    const reason = (await noted(question))?.trim(); if (reason == null) return;
    if (reason.length < 10) { setMsg('Write a reason of at least 10 letters.'); return; }
    setBusy(true); setMsg(null);
    try { await api(`/admin/adzones/${encodeURIComponent(id)}`, { method: 'PUT', body: { ...b, reason } }); setForm(null); setMsg('Saved successfully.'); await load(); }
    catch (e) { setMsg(msgOf(e)); } finally { setBusy(false); }
  };
  return <Card title="Ad zones" extra={d ? <Pill tone={d.on ? 'mint' : 'amber'}>{d.on ? 'ON' : 'OFF'}</Pill> : undefined}>
    <p className="muted">A zone is a place with its own ad rules. People are placed by the state, district and PIN in their account, never by GPS. Inside a zone only the ads you allow are shown.</p>
    {d && !d.on ? <TurnOn k="adZones" title="Ad zones" /> : null}
    {d?.zones.length ? <table className="tbl"><thead><tr><th>Zone</th><th>Place</th><th>Days</th><th>Shown today</th><th>State</th><th /></tr></thead>
      <tbody>{d.zones.map(z => <tr key={z.id}><td>{z.name}</td><td>{areaText(z.area, names)}</td>
        <td>{z.from || z.to ? `${z.from ? dayText(z.from) : 'Now'} to ${z.to ? dayText(z.to - 1) : 'no end'}` : 'Always'}</td>
        <td>{z.shownToday.toLocaleString('en-IN')}{z.dailyImpressions ? ` of ${z.dailyImpressions.toLocaleString('en-IN')}` : ''}</td>
        <td><Pill tone={z.on ? 'mint' : 'muted'}>{z.on ? 'On' : 'Off'}</Pill></td>
        <td>{d.on ? <span className="row"><button className="btn sm ghost" disabled={busy} aria-label={`Change ${z.name}`} onClick={() => { setMsg(null); setForm(formOf(z)); }}>Change</button>
          <button className="btn sm ghost" disabled={busy} aria-label={`Turn ${z.name} ${z.on ? 'off' : 'on'}`} onClick={() => send({ ...formOf(z), on: !z.on }, z.id, `Why turn ${z.name} ${z.on ? 'off' : 'on'}? (at least 10 letters)`)}>Turn {z.on ? 'off' : 'on'}</button></span> : null}</td></tr>)}</tbody></table>
      : d?.on ? <p className="muted">No zones yet.</p> : null}
    {d?.on && !form ? <button className="btn sm" onClick={() => { setMsg(null); setForm(emptyZone()); }}>New zone</button> : null}
    {d?.on && form ? <ZoneEditor key={form.id || 'new'} f={form} set={setForm} states={states} names={names} busy={busy} close={() => { setForm(null); setMsg(null); }}
      save={() => send(form, form.id || idFor(form.name, d.zones.map(z => z.id)), form.id ? `Why change ${form.name}? (at least 10 letters)` : `Why make ${form.name.trim() || 'this zone'}? (at least 10 letters)`)} /> : null}
    {msg ? <p className="muted" role="status">{msg}</p> : null}
  </Card>;
}

function ZoneEditor({ f, set, states, names, busy, save, close }: { f: ZoneForm; set: (f: ZoneForm) => void; states: Named[]; names: Map<string, string>; busy: boolean; save: () => void; close: () => void }) {
  const { Toggle } = KIT;
  const [st, setSt] = useState(''); const [dists, setDists] = useState<District[]>([]); const [lost, setLost] = useState(false);
  useEffect(() => { let on = true; setDists([]); setLost(false); if (st) api<District[]>(`/geo/states/${encodeURIComponent(st)}/districts`).then(r => { if (on) setDists(r); }).catch(() => { if (on) setLost(true); }); return () => { on = false; }; }, [st]);
  const picked = f.area.states ?? [], pd = f.area.districts ?? [];
  const area = (k: 'states' | 'districts', v: string[]) => set({ ...f, area: { ...f.area, [k]: v } });
  const chip = (key: string, label: string, off: () => void) => <button key={key} type="button" className="btn sm ghost" aria-label={`Remove ${label}`} onClick={off}>{label} ×</button>;
  const text = (label: string, k: 'name' | 'pins' | 'advertisers' | 'products' | 'cap' | 'note', max: number) => <label style={LINE}>{label}<input value={f[k]} maxLength={max} onChange={e => set({ ...f, [k]: e.target.value })} /></label>;
  return <form className="mt" onSubmit={e => { e.preventDefault(); save(); }}>
    <h3>{f.id ? 'Change zone' : 'New zone'}</h3>{f.id ? null : <p className="muted small">A new zone is saved off. Turn it on when you are ready.</p>}
    {text('Name', 'name', 80)}
    <label style={LINE}>State<select value={st} onChange={e => setSt(e.target.value)}><option value="">Choose a state</option>{states.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></label>
    {st ? <div className="row"><button type="button" className="btn sm" disabled={picked.includes(st)} onClick={() => area('states', [...picked, st])}>Add all of {names.get(st)}</button>
      <select aria-label={`Add one district of ${names.get(st)}`} value="" onChange={e => { if (e.target.value && !pd.includes(e.target.value)) area('districts', [...pd, e.target.value]); }}><option value="">{lost ? 'The districts did not load. Choose the state again' : 'Or add one district'}</option>{dists.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select></div> : null}
    <div className="row">{picked.map(s => chip(s, names.get(s) ?? s, () => area('states', picked.filter(x => x !== s))))}{pd.map(x => chip(x, districtText(x), () => area('districts', pd.filter(y => y !== x))))}</div>
    {text('PIN codes, with commas between', 'pins', 14_000)}
    <div className="row"><label style={LINE}>First day<input type="date" value={f.from} onChange={e => set({ ...f, from: e.target.value })} /></label>
      <label style={LINE}>Last day<input type="date" value={f.to} onChange={e => set({ ...f, to: e.target.value })} /></label></div>
    <p className="muted small">Leave the days empty for always. Days are Indian time.</p>
    <p>Where ads may show. Choose none for all of them.</p>
    {PLACES.map(([k, l]) => { const is = f.placements.includes(k); return <div key={k} className="frow"><div className="grow">{l}</div><Toggle label={`Zone place: ${l}`} on={is} onClick={() => set({ ...f, placements: is ? f.placements.filter(x => x !== k) : [...f.placements, k] })} /></div>; })}
    {text('Most times shown in one day, all ads together (empty: no limit)', 'cap', 10)}
    <label style={LINE}>Kind<select value={f.mode} onChange={e => set({ ...f, mode: e.target.value === 'free' ? 'free' : 'paid' })}><option value="paid">Paid</option><option value="free">Free</option></select></label>
    {text('Only these advertisers: their IDs (empty: everybody)', 'advertisers', 20_000)}
    {text('Only these products: their IDs (empty: all)', 'products', 4000)}
    {text('Note', 'note', 300)}
    <div className="row"><button className="btn sm prism" disabled={busy}>Save</button><button type="button" className="btn sm ghost" onClick={close}>Cancel</button></div>
  </form>;
}

type Row = { stages: Record<string, number>; classes: Record<string, number>; [k: string]: unknown };
const BY: [string, string][] = [['product', 'App'], ['campaign', 'Campaign'], ['zone', 'Zone'], ['placement', 'Place']];
export function AdInstalls() {
  const { Card } = KIT;
  const [by, setBy] = useState('product'); const [days, setDays] = useState(28); const [rows, setRows] = useState<Row[] | null>(null); const [err, setErr] = useState<string | null>(null); const [gone, setGone] = useState(false);
  useEffect(() => { let on = true; setRows(null); setErr(null); const now = Date.now(), since = dayStart(dayText(now)) - (days - 1) * 86_400_000;
    api<{ measured: Row[] }>(`/admin/installtrack/report?since=${since}&until=${now}&by=${by}`).then(r => { if (on) setRows(r.measured); }).catch(e => { if (!on) return; if (hidden(e)) setGone(true); else setErr(msgOf(e)); });
    return () => { on = false; }; }, [by, days]);
  if (gone) return <Card title="App installs"><TurnOn k="installTrack" title="App installs from ads" /></Card>;
  const n = (v: number | undefined) => (v ?? 0).toLocaleString('en-IN');
  return <Card title="App installs">
    <p className="muted">Counts reported by each app’s own server. Nothing here is estimated. New ones arrive only while the switch “{switchName('installTrack')}” is on and the app’s product allows it.</p>
    <div className="row"><label>Group by <select value={by} onChange={e => setBy(e.target.value)}>{BY.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <label>Days <select value={days} onChange={e => setDays(Number(e.target.value))}>{[1, 7, 28, 90].map(x => <option key={x} value={x}>{x === 1 ? 'Today' : `${x} days`}</option>)}</select></label></div>
    {err ? <p className="muted" role="alert">{err}</p> : !rows ? <p className="muted">Loading…</p> : rows.length === 0 ? <p className="muted">No installs reported in these days.</p>
      : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>{BY.find(x => x[0] === by)![1]}</th>{STAGES.map(([k, l]) => <th key={k}>{l}</th>)}<th>Where the installs came from</th></tr></thead>
        <tbody>{rows.map(r => { const id = String(r[by]); return <tr key={id}><td>{id === 'none' ? 'Not given' : id}</td>{STAGES.map(([k]) => <td key={k}>{n(r.stages[k])}</td>)}
          <td>{CLASSES.filter(([k]) => r.classes[k]).map(([k, l]) => `${l}: ${n(r.classes[k])}`).join(' · ') || '—'}</td></tr>; })}</tbody></table></div>}
  </Card>;
}
