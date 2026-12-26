// Pulse Score and Trust Horizon (features.pulseScore, features.trustHorizon; both OFF). The admin tunes the weights, the reach stages, the
// new-account cap and the hold level; staff can look up one post, freeze or unfreeze it with a reason, and read one account's risk number.
import { PersonBox } from './PersonBox';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';

type Stage = { name: string; minScore: number; factor: number };
type Cfg = { weights: Record<string, number>; halfLifeHours: number; stages: Stage[]; newAccountDays: number; newAccountMaxStage: string; reportPoints: number; reportCap: number; freezeRisk: number };
type PostInfo = { postId: string; score: number; parts: Record<string, number>; stage: string; frozen: boolean; newAccountCap: boolean; heldByAccount: boolean; freeze: { by: string; reason: string } | null };
type Horizon = { userId: string; risk: number; band: string; parts: { trustScore: number; openReports30d: number; reportPoints: number }; holdsPosts: boolean; note: string };

export default function PulseCard() {
  const { Card } = KIT;
  const [c, setC] = useState<Cfg | null>(null); const [msg, setMsg] = useState(''); const [pid, setPid] = useState(''); const [post, setPost] = useState<PostInfo | null>(null); const [reason, setReason] = useState('');
  const [uid, setUid] = useState(''); const [h, setH] = useState<Horizon | null>(null);
  const load = useCallback(async () => { try { setC(await api<Cfg>('/admin/pulse/config')); } catch { setC(null); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!c) return null;
  const run = async (f: () => Promise<void>) => { setMsg(''); try { await f(); } catch (e) { setMsg((e as Error).message); } };
  const save = () => run(async () => { const { weights, halfLifeHours, stages, newAccountDays, newAccountMaxStage, reportPoints, reportCap, freezeRisk } = c; setC(await api<Cfg>('/admin/pulse/config', { method: 'PUT', body: { weights, halfLifeHours, stages, newAccountDays, newAccountMaxStage, reportPoints, reportCap, freezeRisk } })); setMsg('Saved successfully.'); });
  const num = (label: string, v: number, on: (n: number) => void, w = 70) => <label>{label} <input type="number" value={v} onChange={e => on(Number(e.target.value))} style={{ width: w }} /></label>;
  return <Card title="Pulse Score and Trust Horizon"> <SwitchHere k={['pulseScore', 'trustHorizon']} />
    <p className="small muted">Every post gets a score from 0 to 100: how much people talk about it, whether they watch to the end, and how new it is. A higher score is shown more in For You and Trending.</p>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>{Object.entries(c.weights).map(([k, v]) => <span key={k}>{num(`Weight: ${k}`, v, n => setC({ ...c, weights: { ...c.weights, [k]: n } }))}</span>)}
      {num('Freshness half-life (hours)', c.halfLifeHours, n => setC({ ...c, halfLifeHours: n }))}</div>
    <table><thead><tr><th>Stage</th><th>From score</th><th>Ranking factor (0.5–1.5)</th></tr></thead>
      <tbody>{c.stages.map((s, i) => <tr key={s.name}><td>{s.name}</td>
        <td><input type="number" value={s.minScore} aria-label={`${s.name} from score`} onChange={e => setC({ ...c, stages: c.stages.map((x, j) => j === i ? { ...x, minScore: Number(e.target.value) } : x) })} style={{ width: 70 }} /></td>
        <td><input type="number" step="0.05" value={s.factor} aria-label={`${s.name} factor`} onChange={e => setC({ ...c, stages: c.stages.map((x, j) => j === i ? { ...x, factor: Number(e.target.value) } : x) })} style={{ width: 70 }} /></td></tr>)}</tbody></table>
    <div className="row" style={{ flexWrap: 'wrap', gap: 12 }}>{num('New account: days', c.newAccountDays, n => setC({ ...c, newAccountDays: n }))}
      <label>New account: highest stage <select value={c.newAccountMaxStage} onChange={e => setC({ ...c, newAccountMaxStage: e.target.value })}>{c.stages.map(s => <option key={s.name} value={s.name}>{s.name}</option>)}</select></label>
      {num('Risk points per open report', c.reportPoints, n => setC({ ...c, reportPoints: n }))}{num('Most points from reports', c.reportCap, n => setC({ ...c, reportCap: n }))}{num('Hold an account’s posts at risk', c.freezeRisk, n => setC({ ...c, freezeRisk: n }))}
      <button type="button" className="btn sm" onClick={save}>Save</button></div>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8, marginTop: 12 }}><b>One post</b> <input placeholder="post id" value={pid} onChange={e => setPid(e.target.value)} style={{ width: 180 }} aria-label="Post id" />
      <button type="button" className="btn sm ghost" disabled={!pid.trim()} onClick={() => run(async () => setPost(await api<PostInfo>(`/admin/pulse/posts/${encodeURIComponent(pid.trim())}`)))}>Look up</button>
      {post ? <span>score {post.score} · stage {post.stage}{post.newAccountCap ? ' · new-account cap' : ''}{post.heldByAccount ? ' · held by the account’s risk' : ''}{post.freeze ? ` · frozen by ${post.freeze.by}: ${post.freeze.reason}` : ''}</span> : null}</div>
    {post ? <div className="row" style={{ gap: 8 }}><input placeholder="reason (needed)" value={reason} onChange={e => setReason(e.target.value)} style={{ width: 280 }} aria-label="Reason" />
      <button type="button" className="btn sm" disabled={reason.trim().length < 5} onClick={() => run(async () => { await api(`/admin/pulse/posts/${encodeURIComponent(post.postId)}/freeze`, { method: 'POST', body: { frozen: !post.freeze, reason: reason.trim() } }); setReason(''); setPost(await api<PostInfo>(`/admin/pulse/posts/${encodeURIComponent(post.postId)}`)); })}>{post.freeze ? 'Unfreeze' : 'Freeze at the first stage'}</button></div> : null}
    <div className="row" style={{ flexWrap: 'wrap', gap: 8, marginTop: 12 }}><b>Trust Horizon (security staff)</b> <PersonBox placeholder="Name, @name or ID" value={uid} onChange={e => setUid(e.target.value)} style={{ width: 180 }} aria-label="User id" />
      <button type="button" className="btn sm ghost" disabled={!uid.trim()} onClick={() => run(async () => setH(await api<Horizon>(`/admin/trust-horizon/${encodeURIComponent(uid.trim())}`)))}>Read the risk number</button>
      {h ? <span>risk {h.risk} ({h.band}) · trust score {h.parts.trustScore} · {h.parts.openReports30d} open reports{h.holdsPosts ? ' · posts held at the first stage' : ''}</span> : null}</div>
    {h ? <p className="small muted">{h.note}</p> : null}
    {msg ? <p className="small">{msg}</p> : null}
  </Card>;
}
