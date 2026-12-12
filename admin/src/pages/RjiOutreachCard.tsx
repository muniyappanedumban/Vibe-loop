// RJI Outreach (features.rjiOutreach, OFF). Limits and the audit trail; a person's drafts are never sent from here.
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Cfg = { draftsPerDay: number; sendsPerDay: number; perBusinessDays: number; queueMax: number; autoScan: boolean; fromHour: number; toHour: number };
type Log = { actor: string; action: string; detail: string; at: number | null };
const NUMS: Array<[keyof Cfg, string]> = [['draftsPerDay', 'Drafts a person gets in a day'], ['sendsPerDay', 'Offers a person can send in a day'], ['perBusinessDays', 'Days before a business can get another offer'],
  ['queueMax', 'Drafts that can wait'], ['fromHour', 'Sending starts (hour, India time)'], ['toHour', 'Sending ends (hour, India time)']];

export default function RjiOutreachCard() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<{ settings: Cfg; on: boolean; optedOut: number; people: number } | null>(null); const [log, setLog] = useState<Log[]>([]); const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setD(await api('/admin/rji/outreach')); setLog((await api<{ items: Log[] }>('/admin/rji/outreach/log')).items); } catch { setD(null); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return null;
  const c = d.settings; const set = (k: keyof Cfg, v: number | boolean) => setD({ ...d, settings: { ...c, [k]: v } });
  const save = async () => { try { await api('/admin/rji/outreach', { method: 'PUT', body: c }); setMsg('Saved'); await load(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title="Outreach: offers to businesses with a gap on their page" extra={<Pill tone="gray">switch: rjiOutreach</Pill>}>
    <p><Pill tone={d.on ? 'mint' : 'gray'}>{d.on ? 'Switch on' : 'Switch off'}</Pill> {d.people} people have it on. {d.optedOut} businesses said stop. Only public business pages on VibeLoop; nothing is sent until the person approves it; the free server model only.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>{NUMS.map(([k, label]) => <label key={k}>{label} <input type="number" value={c[k] as number} onChange={e => set(k, Number(e.target.value))} style={{ width: 80 }} /></label>)}
      <label><input type="checkbox" checked={c.autoScan} onChange={e => set('autoScan', e.target.checked)} /> Hourly drafts for people who asked</label>
      <button type="button" className="btn sm" onClick={save}>Save</button></div>
    {msg ? <p>{msg}</p> : null}
    {log.length ? <table className="tbl"><thead><tr><th>When</th><th>Who</th><th>What</th><th>Detail</th></tr></thead>
      <tbody>{log.map((l, i) => <tr key={i}><td>{l.at ? new Date(l.at).toLocaleString('en-IN') : ''}</td><td>{l.actor}</td><td>{l.action.replace('rji.outreach.', '')}</td><td>{l.detail}</td></tr>)}</tbody></table> : <p className="muted">Nothing in the log yet.</p>}
  </Card>;
}
