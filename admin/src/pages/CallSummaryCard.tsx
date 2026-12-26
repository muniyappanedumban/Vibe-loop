/* Call summaries: which ways out are open, and how long a summary and its link live (backend call_summary.py). The switch is callSummaryShare, OFF. */
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { WAYS, sumProblem, type SumRules } from '../callSwitches';

export function CallSummaryCard() {
  const { Card } = KIT; const r = useApi<{ rules: SumRules }>('/admin/calls/summary'); const [t, setT] = useState<Partial<SumRules>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const was = r.data?.rules; if (!was) return r.error ? <Card title="Call summaries"><Off r={r} /></Card> : null;
  const now = { ...was, ...t }; const bad = sumProblem(now); const same = JSON.stringify(now) === JSON.stringify(was);
  const way = (k: string, on: boolean) => setT({ ...t, ways: WAYS.map(([x]) => x).filter(x => (x === k ? on : now.ways.includes(x))) });
  const save = async () => { const reason = await noted('Why change call summaries? (5 letters or more)'); if (reason === null) return; setBusy(true); setMsg(null);
    try { await api('/admin/calls/summary', { method: 'PUT', body: { rules: now, was, reason } }); setT({}); setMsg('Saved successfully.'); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Call summaries"><p className="muted small">Only people who said yes on a call have its summary. Each of them can say no to files and links. While Link is off, no link opens.</p>
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginBottom: 12 }}>{WAYS.map(([k, l]) => <label key={k} className="small" style={{ display: 'flex', gap: 6, alignItems: 'center' }}><input type="checkbox" checked={now.ways.includes(k)} onChange={e => way(k, e.target.checked)} />{l}</label>)}</div>
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginBottom: 12 }}>
      <label className="small">Keep a summary (days)<input type="number" min={1} max={365} style={{ width: 140, display: 'block' }} value={now.keepDays || ''} onChange={e => setT({ ...t, keepDays: Number(e.target.value) })} /></label>
      <label className="small">A link lives (days)<input type="number" min={1} max={30} style={{ width: 140, display: 'block' }} value={now.linkDays || ''} onChange={e => setT({ ...t, linkDays: Number(e.target.value) })} /></label></div>
    <button className="btn sm" disabled={busy || same || !!bad} onClick={() => void save()}>Save</button>{bad ? <p className="small" role="alert">{bad}</p> : msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
