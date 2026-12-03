/* Where server alerts are sent (ENT-09): one https address (Slack, Teams, Discord or any receiver). GET/PUT /admin/ops/alert-sink, POST …/test.
   OFF until staff switch it on. The saved address is a secret: the server only ever shows its start. */
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Sink = { enabled: boolean; webhookUrl: string; minSeverity: string };
export function AlertDelivery() {
  const { Card, Gate, Toggle } = KIT; const r = useApi<Sink>('/admin/ops/alert-sink'); const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('ops.write');
  const [url, setUrl] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await fn()); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const put = (body: Partial<Sink>) => go(async () => { await api('/admin/ops/alert-sink', { method: 'PUT', body }); if ('webhookUrl' in body) setUrl(''); return 'Saved'; });
  return <Gate rs={[r]}>{() => { const s = r.data!; return <Card title="Send alerts" extra={<Toggle label="Send alerts" on={s.enabled} disabled={busy || !can || (!s.enabled && !s.webhookUrl)} onClick={() => put({ enabled: !s.enabled })} />}>
    <p className="small">{s.webhookUrl ? <>Sent to <code>{s.webhookUrl}</code></> : 'No address yet. Add one to switch this on.'}</p>
    {can ? <div className="row"><input type="password" autoComplete="off" aria-label="Address alerts are sent to" placeholder="https://…" value={url} maxLength={500} onChange={e => setUrl(e.target.value)} />
      <button className="btn sm" disabled={busy || !url.trim().startsWith('https://')} onClick={() => put({ webhookUrl: url.trim() })}>Save address</button>
      <select aria-label="Which alerts" value={s.minSeverity} disabled={busy} onChange={e => put({ minSeverity: e.target.value })}><option value="low">Every alert</option><option value="medium">Medium and high</option><option value="high">Only high</option></select>
      {s.webhookUrl ? <><button className="btn sm ghost" disabled={busy} onClick={() => go(async () => (await api<{ ok: boolean }>('/admin/ops/alert-sink/test', { method: 'POST' })).ok ? 'The test arrived' : 'The test did not arrive: check the address')}>Send a test</button>
        <button className="btn sm ghost" disabled={busy} onClick={async () => await sure('Remove the address? Alerts stop being sent.') && put({ webhookUrl: '', enabled: false })}>Remove</button></> : null}</div> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>; }}</Gate>;
}
