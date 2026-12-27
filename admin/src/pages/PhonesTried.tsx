/* Phones we tried: typed in by the person who held the phone. An empty list stays empty; nothing is filled in here. GET/POST/DELETE /admin/phones-tried, needs security. */
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Row = { id: string; phone: string; system: string; version: string; tried: string; result: 'works' | 'partly' | 'fails'; day: string; note: string; by: string };
type Data = { items: Row[]; newest: { version: string; phones: number; works: number; partly: number; fails: number } | null };
const SAYS = { works: 'Works', partly: 'Partly', fails: 'Does not work' } as const;
const EMPTY = { phone: '', system: '', version: '', tried: '', result: '' as '' | Row['result'], day: '', note: '' };

export function PhonesTriedPage() {
  const { Gate, Card } = KIT; const r = useApi<Data>('/admin/phones-tried'); const [f, setF] = useState(EMPTY); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [away, setAway] = useState<{ id: string; why: string } | null>(null);
  const put = (x: Partial<typeof f>) => setF(o => ({ ...o, ...x }));
  const run = async (go: () => Promise<unknown>, said: string) => { if (busy) return; setBusy(true); setMsg(''); try { await go(); setMsg(said); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const box = (k: 'phone' | 'system' | 'version' | 'tried' | 'note', label: string, hint: string, max: number) => <label>{label}<input value={f[k]} maxLength={max} placeholder={hint} onChange={e => put({ [k]: e.target.value })} /></label>;
  const full = f.phone.trim().length > 2 && f.system.trim().length > 1 && f.version.trim() && f.tried.trim().length > 4 && f.result && f.day && (f.result === 'works' || f.note.trim());
  return <>
    <Card title="Phones we tried" extra={<span className="muted small">Only what somebody tried on a real phone. No names, accounts or numbers of people.</span>}>
      <Gate rs={[r]}>{() => <>
        {r.data!.newest ? <p className="note">Version {r.data!.newest.version}: {r.data!.newest.phones} phones. {r.data!.newest.works} worked, {r.data!.newest.partly} partly, {r.data!.newest.fails} did not.</p> : null}
        {r.data!.items.length ? <Many ids={r.data!.items.map(x => x.id)} name={id => { const x = r.data!.items.find(y => y.id === id); return x ? `${x.phone}, version ${x.version}` : id; }} done={r.reload} acts={[{ key: 'away', name: 'Take away', danger: true, each: (id, reason) => api(`/admin/phones-tried/${encodeURIComponent(id)}`, { method: 'DELETE', body: { reason } }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Phone</th><th>Version</th><th>What was tried</th><th>Result</th><th>Day</th><th>By</th><th /></tr></thead><tbody>{r.data!.items.map(x => <tr key={x.id}><Pick p={pk} id={x.id} name={x.phone} />
          <td>{x.phone}<br /><small className="muted">{x.system}</small></td><td>{x.version}</td><td>{x.tried}{x.note ? <><br /><small className="muted">{x.note}</small></> : null}</td><td>{SAYS[x.result]}</td><td>{x.day.split('-').reverse().join('-')}</td><td>{x.by}</td>
          <td>{away?.id === x.id ? <><input aria-label="Reason" placeholder="Why it goes" value={away.why} maxLength={300} onChange={e => setAway({ id: x.id, why: e.target.value })} /><button className="btn sm" disabled={busy || away.why.trim().length < 5}
            onClick={() => run(() => api(`/admin/phones-tried/${encodeURIComponent(x.id)}`, { method: 'DELETE', body: { reason: away.why.trim() } }).then(() => setAway(null)), 'Taken away')}>Take away</button></> : <button className="btn sm ghost" onClick={() => setAway({ id: x.id, why: '' })}>Wrong line</button>}</td>
        </tr>)}</tbody></table>}</Many> : <p className="muted">No phone has been tried yet.</p>}
      </>}</Gate>
    </Card>
    <Card title="Add a phone">
      {box('phone', 'Phone', 'Make and model', 80)}{box('system', 'System', 'Android or iOS, and its version', 40)}{box('version', 'LoopVib version', 'As shown in Settings, About', 40)}{box('tried', 'What was tried', 'Sign in, a call, a photo', 500)}
      <label>Result<select value={f.result} onChange={e => put({ result: e.target.value as Row['result'] })}><option value="">Choose</option>{Object.entries(SAYS).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></label>
      <label>Day<input type="date" value={f.day} onChange={e => put({ day: e.target.value })} /></label>
      {box('note', f.result && f.result !== 'works' ? 'What went wrong' : 'Note (if needed)', '', 1000)}
      <button className="btn ink" disabled={busy || !full} onClick={() => run(() => api('/admin/phones-tried', { method: 'POST', body: f }).then(() => setF(EMPTY)), 'Saved successfully.')}>Save</button>
      {msg ? <p className="note">{msg}</p> : null}
    </Card>
  </>;
}
