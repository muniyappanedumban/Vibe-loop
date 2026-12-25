/* The daily reconciliation: when it runs, and once now. GET/PUT /admin/money/recon/settings, POST /admin/money/recon/run-now. The server keeps the hour in UTC; people read and choose India time. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type S = { enabled: boolean; hourUtc: number; syncRefunds: boolean };
/** Hour in UTC → what the clock in India shows then (UTC + 5:30). */
export const india = (h: number) => `${String((h + 5) % 24).padStart(2, '0')}:30`;

export function ReconDaily({ ran }: { ran: () => void }) {
  const { Card, Gate, Toggle } = KIT; const r = useApi<S>('/admin/money/recon/settings'); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('finance.write');
  const go = async (f: () => Promise<unknown>, t: string) => { setBusy(true); setMsg(''); try { await f(); setMsg(t); r.reload(); } catch (e) { setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); } };
  const put = (b: Partial<S>) => go(() => api('/admin/money/recon/settings', { method: 'PUT', body: b }), 'Saved successfully.');
  return <Card title="Every day" extra={can ? <button className="btn sm" disabled={busy} onClick={() => go(async () => { await api('/admin/money/recon/run-now', { method: 'POST' }); ran(); }, 'Done. The result is in the list.')}>Run it now</button> : undefined}>
    <Gate rs={[r]}>{() => <div className="row" style={{ flexWrap: 'wrap' }}><Toggle label="Check the books every day" on={r.data!.enabled} disabled={busy || !can} onClick={() => put({ enabled: !r.data!.enabled })} /><span className="small">Check the books every day at</span>
      <select aria-label="Time in India" disabled={busy || !can} value={r.data!.hourUtc} onChange={e => put({ hourUtc: Number(e.target.value) })}>{Array.from({ length: 24 }, (_, i) => (i + 19) % 24).map(h => <option key={h} value={h}>{india(h)}</option>)}</select>
      <span className="row" style={{ flexWrap: 'nowrap' }}><Toggle label="First ask the payment provider about refunds still on their way" on={r.data!.syncRefunds} disabled={busy || !can} onClick={() => put({ syncRefunds: !r.data!.syncRefunds })} /><span className="small">First ask the payment company about refunds still on their way</span></span></div>}</Gate>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
