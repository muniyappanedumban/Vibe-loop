// RAJI Outreach (features.rjiOutreach, OFF). Limits and the audit trail; a person's drafts are never sent from here.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';

type Cfg = { draftsPerDay: number; sendsPerDay: number; perBusinessDays: number; queueMax: number; autoScan: boolean; fromHour: number; toHour: number; followUpDays: number; regions: string[]; modules: { drafts: boolean; followUps: boolean } };
type Log = { actor: string; action: string; detail: string; at: number | null };
const NUMS: Array<[keyof Cfg, string]> = [['draftsPerDay', 'Drafts a person gets in a day'], ['sendsPerDay', 'Offers a person can send in a day'], ['perBusinessDays', 'Days before a business can get another offer'],
  ['queueMax', 'Drafts that can wait'], ['fromHour', 'Sending starts (hour, India time)'], ['toHour', 'Sending ends (hour, India time)'], ['followUpDays', 'Days to wait before one follow-up']];

export default function RjiOutreachCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<{ settings: Cfg; on: boolean; accepting: number; people: number } | null>(null); const [uid, setUid] = useState(''); const [lim, setLim] = useState({ draftsPerDay: '', sendsPerDay: '', hold: false }); const [log, setLog] = useState<Log[]>([]); const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setD(await api('/admin/rji/outreach')); setLog((await api<{ items: Log[] }>('/admin/rji/outreach/log')).items); } catch { setD(null); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const c = d.settings; const set = (k: keyof Cfg, v: number | boolean | string[] | Cfg['modules']) => setD({ ...d, settings: { ...c, [k]: v } });
  const save = async () => { try { await api('/admin/rji/outreach', { method: 'PUT', body: c }); setMsg('Saved successfully.'); await load(); } catch (e) { setMsg((e as Error).message); } };
  const savePerson = async () => {
    const body: Record<string, number | boolean> = { hold: lim.hold }; if (lim.draftsPerDay !== '') body.draftsPerDay = Number(lim.draftsPerDay); if (lim.sendsPerDay !== '') body.sendsPerDay = Number(lim.sendsPerDay);
    try { await api(`/admin/rji/outreach/people/${encodeURIComponent(uid.trim())}`, { method: 'PUT', body }); setMsg('Saved for that person'); await load(); } catch (e) { setMsg((e as Error).message); }
  };
  return <Card title="Outreach: offers to businesses with a gap on their page"> <SwitchHere k={'rjiOutreach'} />
    <p><Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'Switch on' : 'Switch off'}</Pill> {d.people} people have it on. {d.accepting} businesses accept offers. Only businesses on LoopVib that said yes; nothing is sent until the person approves it; the free server model only.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>{NUMS.map(([k, label]) => <label key={k}>{label} <input type="number" value={c[k] as number} onChange={e => set(k, Number(e.target.value))} style={{ width: 80 }} /></label>)}
      <label><input type="checkbox" checked={c.autoScan} onChange={e => set('autoScan', e.target.checked)} /> Hourly drafts for people who asked</label>
      <label><input type="checkbox" checked={c.modules.drafts} onChange={e => set('modules', { ...c.modules, drafts: e.target.checked })} /> Module: drafts</label>
      <label><input type="checkbox" checked={c.modules.followUps} onChange={e => set('modules', { ...c.modules, followUps: e.target.checked })} /> Module: follow-ups</label>
      <label>States where it is open (comma separated, empty = all) <input value={c.regions.join(', ')} onChange={e => set('regions', e.target.value.split(',').map(x => x.trim()).filter(Boolean))} style={{ width: 260 }} /></label>
      <button type="button" className="btn sm" onClick={save}>Save</button></div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12, marginTop: 12 }}><b>One person</b>
      <label>User id <input value={uid} onChange={e => setUid(e.target.value)} style={{ width: 170 }} /></label>
      <label>Drafts a day <input type="number" value={lim.draftsPerDay} onChange={e => setLim({ ...lim, draftsPerDay: e.target.value })} style={{ width: 70 }} /></label>
      <label>Sends a day <input type="number" value={lim.sendsPerDay} onChange={e => setLim({ ...lim, sendsPerDay: e.target.value })} style={{ width: 70 }} /></label>
      <label><input type="checkbox" checked={lim.hold} onChange={e => setLim({ ...lim, hold: e.target.checked })} /> Hold Outreach for this person</label>
      <button type="button" className="btn sm" disabled={!uid.trim()} onClick={savePerson}>Save for this person</button></div>
    {msg ? <p>{msg}</p> : null}
    {log.length ? <table className="tbl"><thead><tr><th>When</th><th>Who</th><th>What</th><th>Detail</th></tr></thead>
      <tbody>{log.map((l, i) => <tr key={i}><td>{l.at ? new Date(l.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : ''}</td><td>{l.actor}</td><td>{l.action.replace('rji.outreach.', '')}</td><td>{l.detail}</td></tr>)}</tbody></table> : <p className="muted">Nothing in the log yet.</p>}
  </Card>;
}
