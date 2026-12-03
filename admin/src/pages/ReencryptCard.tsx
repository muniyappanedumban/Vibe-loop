/* Owner only: moves all encrypted data to the new master key (GET/POST /admin/security/reencrypt). Everybody else gets a refusal, and no card. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Run = { state: 'idle' | 'running' | 'done' | 'failed' | 'stopped'; rotated?: number; unreadable?: number; rows?: number; previousKey: boolean; error?: string; at?: number };
const WORDS: Record<Run['state'], string> = { idle: 'Never run', running: 'Running', done: 'Finished', failed: 'Failed', stopped: 'Stopped before the end' };
const n = (x?: number) => (x ?? 0).toLocaleString('en-IN');

export function ReencryptCard() {
  const { Card, Pill } = KIT; const q = useApi<Run>('/admin/security/reencrypt'); const d = q.data; const { reload } = q;
  const [backup, setBackup] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const running = d?.state === 'running';
  useEffect(() => { if (!running) return; const t = setInterval(reload, 5000); return () => clearInterval(t); }, [running, reload]);
  if (!d) return null;
  const go = async () => { setBusy(true); setMsg('');
    try { await api('/admin/security/reencrypt', { method: 'POST' }); setBackup(false); reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return (
    <Card title="Move encrypted data to the new key" extra={<Pill tone={d.state === 'done' ? 'mint' : d.state === 'failed' || d.state === 'stopped' ? 'coral' : 'amber'}>{WORDS[d.state]}</Pill>}>
      {d.state !== 'idle' ? <p className="small">{n(d.rotated)} values moved in {n(d.rows)} rows · {n(d.unreadable)} can't be read with either key and were left as they are{d.error ? ` · ${d.error}` : ''}</p> : null}
      {d.previousKey ? <>
        <p className="small muted">Try it on staging first. Remove the old key from the server only after a finished run with 0 unreadable values.</p>
        <div className="row"><label className="small"><input type="checkbox" checked={backup} disabled={running} onChange={e => setBackup(e.target.checked)} /> I have a backup from today</label>
          <button className="btn sm" disabled={busy || running || !backup} onClick={go}>{d.state === 'failed' || d.state === 'stopped' ? 'Start again' : 'Start'}</button></div>
      </> : <p className="small muted">Nothing to do: the server has no previous key. This is only needed after the master key was changed.</p>}
      {msg ? <p className="small" role="alert">{msg}</p> : null}
    </Card>
  );
}
