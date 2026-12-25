/* Finance: disputes holding media unlocks "under review" (oldest wait shown; rows needing a decision come first), and the
   line picker a part refund needs. API: /admin/money/disputes, …/lines, /admin/money/orders/{id}/media-lines. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';

export type MediaLine = { line: string; name: string; amount: number };
type Dispute = { id: string; orderId: string | null; amount: number; status: string; reason: string; pausedLines: string[]; pausedSince: number | null; pausedHours: number | null; needsLines: boolean };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const age = (h: number | null) => h == null ? '—' : h < 48 ? `${h} h` : `${Math.floor(h / 24)} days`;

export function LinePicker({ lines, value, onChange }: { lines: MediaLine[]; value: string; onChange: (v: string) => void }) {
  return <select value={value} onChange={e => onChange(e.target.value)} aria-label="Which purchase this refund pays back">
    <option value="">Which purchase does this pay back?</option>
    {lines.map(l => <option key={l.line} value={l.line}>{l.name} · {rs(l.amount)}</option>)}
    <option value="other">Something else on this order (no unlock is taken back)</option>
  </select>;
}

export function DisputeReview() {
  const { Card, ApiErr } = KIT; const d = useApi<Dispute[]>('/admin/money/disputes');
  const [pick, setPick] = useState<Record<string, string[]>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const save = async (x: Dispute, lines: string[]) => { setBusy(true); setMsg(null);
    try { await api(`/admin/money/disputes/${encodeURIComponent(x.id)}/lines`, { method: 'POST', body: { lines } }); setMsg('Saved. The other purchases on this order work again.'); d.reload(); }
    catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); } };
  if (d.error) return <ApiErr msg={d.error} off={d.off} retry={d.reload} />;
  const rows = (d.data ?? []).filter(x => x.pausedLines.length);
  return <Card title={`Unlocks under review · ${rows.length}`}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {!rows.length ? <p className="empty">No paused unlocks.</p> : <table><thead><tr><th>Order</th><th>Dispute</th><th className="num">Amount</th><th>Paused for</th><th>Purchases paused</th></tr></thead><tbody>
      {rows.map(x => <tr key={x.id}><td className="mono">{x.orderId}</td><td>{codeWord(x.status)}<br /><small className="muted">{x.reason}</small></td><td className="num">{rs(x.amount)}</td><td><b>{age(x.pausedHours)}</b></td>
        <td>{x.pausedLines.map(l => { const on = (pick[x.id] ?? []).includes(l); return <div key={l}>{x.needsLines
            ? <label><input type="checkbox" checked={on} onChange={() => setPick({ ...pick, [x.id]: on ? pick[x.id].filter(v => v !== l) : [...(pick[x.id] ?? []), l] })} /> charged back: <span className="mono">{l}</span></label>
            : <span className="mono">{l}</span>}</div>; })}
          {x.needsLines ? <button className="btn sm prism" disabled={busy || !(pick[x.id] ?? []).length} onClick={() => save(x, pick[x.id])}>Confirm what was charged back</button> : <small className="muted">Waiting for the bank.</small>}
          {x.needsLines ? <button className="btn sm ghost" disabled={busy || !!(pick[x.id] ?? []).length} onClick={() => save(x, [])}>None of these: release all</button> : null}</td></tr>)}
    </tbody></table>}
  </Card>;
}
