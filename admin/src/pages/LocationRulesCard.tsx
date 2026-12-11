/* Where a feature is narrowed (location_rules.py). Narrow only: a rule can turn a feature off for a place, never on. The first level
   with a rule for the place decides, in this order: country, state, district, area (PIN), radius. An unknown place matches no rule.
   Saving sends the rule for a second admin to approve; nothing changes until they do. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Mode = 'on' | 'off';
type Level = Record<string, Mode>;
type Circle = { lat: number; lng: number; km: number; value: Mode };
export type Rule = { country?: Level; state?: Level; district?: Level; area?: Level; radius?: Circle[] };
type Place = { code: string; name: string };
type District = { id: string; name: string };
type Effective = { value: boolean; decidedBy: string; place: Record<string, unknown> };

export function LocationRulesCard({ k, off, reason, run }: { k: string; off: boolean; reason: string; run: (f: () => Promise<unknown>, done: string) => Promise<unknown> }) {
  const { Card } = KIT;
  const base = `/admin/features/where/${encodeURIComponent(k)}`;
  const [rule, setRule] = useState<Rule>({});
  const [version, setVersion] = useState<string | undefined>(undefined);
  const [states, setStates] = useState<Place[]>([]);
  const [stateQ, setStateQ] = useState('');
  const [st, setSt] = useState('');
  const [dists, setDists] = useState<District[]>([]);
  const [distQ, setDistQ] = useState('');
  const [pin, setPin] = useState('');
  const [circle, setCircle] = useState({ lat: '', lng: '', km: '', value: 'off' as Mode });
  const [eff, setEff] = useState({ state: '', district: '', pin: '', uid: '' });
  const [shown, setShown] = useState<Effective | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api<{ rule: Rule; version: string }>(base).then(r => { setRule(r.rule ?? {}); setVersion(r.version); }).catch(() => setRule({}));
    api<Place[]>('/geo/states').then(setStates).catch(() => setStates([]));
  }, [base]);
  useEffect(() => {
    if (!st) { setDists([]); return; }
    api<District[]>(`/geo/states/${encodeURIComponent(st)}/districts`).then(setDists).catch(() => setDists([]));
  }, [st]);

  const put = (lvl: 'state' | 'district' | 'area', code: string, value: Mode | 'clear') => setRule(r => {
    const m: Level = { ...(r[lvl] ?? {}) };
    if (value === 'clear') delete m[code]; else m[code] = value;
    return { ...r, [lvl]: m };
  });
  const level = (lvl: 'state' | 'district' | 'area', code: string) => (rule[lvl] ?? {})[code];
  const pick = (lvl: 'state' | 'district' | 'area', code: string, label: string) => (
    <span key={code} className="row" style={{ gap: 4 }}>{label}
      <button className={`btn sm ${level(lvl, code) === 'off' ? '' : 'ghost'}`} disabled={off} onClick={() => put(lvl, code, 'off')}>Off here</button>
      <button className={`btn sm ${level(lvl, code) === 'on' ? '' : 'ghost'}`} disabled={off} onClick={() => put(lvl, code, 'on')}>On here</button>
      <button className="btn sm ghost" disabled={off || level(lvl, code) === undefined} onClick={() => put(lvl, code, 'clear')}>Clear</button>
    </span>);
  const chosen = (lvl: 'state' | 'district' | 'area') => Object.keys(rule[lvl] ?? {});
  const addCircle = () => {
    const c = { lat: Number(circle.lat), lng: Number(circle.lng), km: Number(circle.km), value: circle.value };
    if (![c.lat, c.lng, c.km].every(Number.isFinite) || c.km <= 0) { setErr('Give the centre (lat, lng) and a radius in km above 0.'); return; }
    setRule(r => ({ ...r, radius: [...(r.radius ?? []), c] })); setCircle({ lat: '', lng: '', km: '', value: 'off' }); setErr(null);
  };
  const look = async () => {
    setErr(null); setShown(null);
    const q = new URLSearchParams({ state: eff.state, district: eff.district, pin: eff.pin });
    const path = eff.uid ? `${base}/people/${encodeURIComponent(eff.uid)}/effective` : `${base}/effective`;
    try { setShown(await api<Effective>(`${path}?${q.toString()}`)); } catch (e) { setErr(e instanceof Error ? e.message : 'Could not look that up.'); }
  };
  const shownStates = states.filter(s => `${s.code} ${s.name}`.toLowerCase().includes(stateQ.toLowerCase())).slice(0, 40);
  const shownDists = dists.filter(d => d.name.toLowerCase().includes(distQ.toLowerCase())).slice(0, 40);

  return <Card title="Where (location rules)">
    <p className="muted small">Narrows this feature for places. It can only switch the feature off for a place, never on. The first level with a rule for the place decides, in this order: country, state, district, PIN, radius. A place nobody has declared matches no rule. Saving waits for a second admin.</p>
    <p className="small">Country: India (IN) {(rule.country ?? {}).IN ? `is ${(rule.country ?? {}).IN}` : 'no rule'} <button className="btn sm ghost" disabled={off} onClick={() => setRule(r => ({ ...r, country: { IN: 'off' } }))}>Off in India</button> <button className="btn sm ghost" disabled={off} onClick={() => setRule(r => ({ ...r, country: {} }))}>Clear</button></p>
    <div className="row"><label className="small">Find a state <input value={stateQ} onChange={e => setStateQ(e.target.value)} placeholder="KA or Karnataka" /></label></div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>{shownStates.map(s => pick('state', s.code, `${s.name} (${s.code})`))}</div>
    <div className="row"><label className="small">District in <select value={st} onChange={e => { setSt(e.target.value); setDistQ(''); }}><option value="">pick a state</option>{states.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}</select></label>
      <label className="small">Find a district <input value={distQ} onChange={e => setDistQ(e.target.value)} disabled={!st} /></label></div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>{shownDists.map(d => pick('district', d.id, `${d.name} (${d.id})`))}</div>
    <div className="row"><label className="small">PIN code <input value={pin} onChange={e => setPin(e.target.value.replace(/\D/g, '').slice(0, 6))} placeholder="560001" /></label>
      <button className="btn sm ghost" disabled={off || !/^[1-9]\d{5}$/.test(pin)} onClick={() => { put('area', pin, 'off'); setPin(''); }}>Off in this PIN</button></div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>{chosen('area').map(c => pick('area', c, `PIN ${c}`))}</div>
    <div className="row"><label className="small">Centre lat <input value={circle.lat} onChange={e => setCircle({ ...circle, lat: e.target.value })} style={{ width: 90 }} /></label>
      <label className="small">lng <input value={circle.lng} onChange={e => setCircle({ ...circle, lng: e.target.value })} style={{ width: 90 }} /></label>
      <label className="small">radius km <input value={circle.km} onChange={e => setCircle({ ...circle, km: e.target.value })} style={{ width: 70 }} /></label>
      <label className="small"><select value={circle.value} onChange={e => setCircle({ ...circle, value: e.target.value as Mode })}><option value="off">off inside</option><option value="on">on inside</option></select></label>
      <button className="btn sm ghost" disabled={off} onClick={addCircle}>Add circle</button></div>
    <p className="muted small">Emergency and rule changes: "Takes effect on every server at the next request (shared cache). A single local dev server without Redis can lag up to CONFIG_CACHE_TTL_SEC."</p>
    <p className="muted small">{(rule.radius ?? []).length} circle(s) on this feature. A circle only matches a person who chose a point; no device location is read.</p>
    <div className="row mt"><button className="btn sm" disabled={off || !reason} onClick={() => run(() => api(base, { method: 'PUT', body: { reason, version, ...rule } }), 'Sent for a second admin')}>Ask for these places</button>
      <button className="btn sm ghost" disabled={off} onClick={() => setRule({})}>Clear all places</button></div>

    <h4 className="mt">Look up the effective decision</h4>
    <div className="row"><label className="small">State <input value={eff.state} onChange={e => setEff({ ...eff, state: e.target.value.toUpperCase() })} style={{ width: 70 }} /></label>
      <label className="small">District id <input value={eff.district} onChange={e => setEff({ ...eff, district: e.target.value })} placeholder="KA:bengaluru-urban" /></label>
      <label className="small">PIN <input value={eff.pin} onChange={e => setEff({ ...eff, pin: e.target.value })} style={{ width: 90 }} /></label>
      <label className="small">Person's id (optional) <input value={eff.uid} onChange={e => setEff({ ...eff, uid: e.target.value })} /></label>
      <button className="btn sm ghost" onClick={look}>Look up</button></div>
    {eff.uid ? <p className="muted small">A lookup for a person is logged.</p> : null}
    {shown ? <p className="small">{k}: {shown.value ? 'on' : 'off'} for this place (decided by {shown.decidedBy}).</p> : null}
    {err ? <p className="small" style={{ color: 'var(--danger, #b00)' }}>{err}</p> : null}
  </Card>;
}
