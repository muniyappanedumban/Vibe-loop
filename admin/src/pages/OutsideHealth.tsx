/* How each outside service is doing (switch integrationHealth, OFF: this card is not there). Only what the server measured: the last call that worked, the last that failed,
   the calls of today, the last message the service sent us. Never a key. GET /admin/integrations/health · PUT …/health/retry · POST /admin/integrations/{name}/test */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ago, stateOf, type Health, type Service } from '../outsideHealth';

const FIELDS: [keyof Health['retry'], string][] = [['tries', 'Try again after a failed call (times)'], ['fails', 'Failures in a row until the service is left alone'], ['restSec', 'Then left alone for (seconds)']];

export function OutsideHealth({ titles }: { titles: Record<string, string> }) {
  const { Card, Pill } = KIT; const r = useApi<Health>('/admin/integrations/health');
  const [all, setAll] = useState(false); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(''); const [edit, setEdit] = useState<Record<string, string>>({}); const [why, setWhy] = useState('');
  const d = r.data; if (!d) return null;      // switched off, or not for this person
  const now = Date.now(); const name = (s: Service) => titles[s.name] ?? s.name; const rows = d.items.filter(s => all || s.configured);
  const run = async (k: string, f: () => Promise<string>) => { setBusy(k); setMsg(''); try { setMsg(await f()); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(''); } };
  const test = (s: Service) => run(s.name, async () => `${name(s)}: ${(await api<{ message: string }>(`/admin/integrations/${encodeURIComponent(s.name)}/test`, { method: 'POST' })).message}`);
  const save = () => run('retry', async () => { await api('/admin/integrations/health/retry', { method: 'PUT', body: { ...d.retry, ...Object.fromEntries(Object.entries(edit).map(([k, v]) => [k, Number(v)])), reason: why.trim() } }); setEdit({}); setWhy(''); return 'Saved. Every server takes it over within a minute.'; });
  const wrong = FIELDS.some(([k]) => { const v = Number(edit[k] ?? d.retry[k]), [lo, hi] = d.limits[k]; return edit[k] === '' || !Number.isInteger(v) || v < lo || v > hi; });
  return <Card title="How the services are doing" extra={<button className="btn sm ghost" onClick={r.reload}>Refresh</button>}>
    <p className="muted small">Measured from real calls. A service without calls shows nothing until it is used or tested. Counts start again every day.</p>
    {rows.length ? <table className="stack"><thead><tr><th>Service</th><th>State</th><th>Last good call</th><th>Last failure</th><th>Today</th><th>Last message from them</th><th /></tr></thead><tbody>{rows.map(s => { const [tone, word] = stateOf(s); return <tr key={s.name}>
      <td><b>{name(s)}</b>{s.rotateDue ? <div className="small muted">The key is {s.keyAgeDays} days old. Change it.</div> : null}</td><td data-l="State"><Pill tone={tone}>{word}</Pill></td>
      <td data-l="Last good call" className="small">{ago(s.lastOk, now)}</td><td data-l="Last failure" className="small">{ago(s.lastFail, now)}</td>
      <td data-l="Today" className="small">{s.counted ? `${s.okToday} good, ${s.badToday} failed` : 'Only tests are counted'}</td>
      <td data-l="Last message from them" className="small">{s.hooks ? s.lastHook ? `${ago(s.lastHook, now)}, ${s.hooks24h} in 24 hours` : 'None in 90 days' : 'Sends none'}</td>
      <td className="r"><button className="btn sm ghost" disabled={!!busy || !s.configured} aria-label={`Test ${name(s)}`} onClick={() => void test(s)}>{busy === s.name ? 'Testing…' : 'Test'}</button></td></tr>; })}</tbody></table>
      : <p className="muted">No service has a key yet.</p>}
    <button type="button" className="linkbtn" aria-expanded={all} onClick={() => setAll(!all)}>{all ? 'Only services with a key' : 'Show services without a key too'}</button>
    <h4 className="mt">When a service doesn’t answer</h4>
    <div className="grid g3">{FIELDS.map(([k, l]) => <label key={k}>{l}<input type="number" min={d.limits[k][0]} max={d.limits[k][1]} value={edit[k] ?? String(d.retry[k])} onChange={e => setEdit({ ...edit, [k]: e.target.value })} /><small className="muted">{d.limits[k][0]} to {d.limits[k][1]}</small></label>)}</div>
    <p className="muted small">A call that could charge or send twice is never repeated.</p>
    <div className="row"><input aria-label="Why the numbers change" placeholder="Why (goes in the audit log)" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm" disabled={!!busy || wrong || !Object.keys(edit).length || why.trim().length < 3} onClick={() => void save()}>Save</button>{Object.keys(edit).length ? <button className="btn sm ghost" onClick={() => { setEdit({}); setWhy(''); }}>Cancel</button> : null}</div>
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
