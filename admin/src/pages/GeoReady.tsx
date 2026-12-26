/* Is the list of Indian places complete? One member of staff says how many districts and PIN codes the official list has, a second one confirms it,
   and the server compares. GET /admin/geo/ready, POST /admin/geo/declared, POST /admin/geo/declared/approve (config; audited). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { readCounts } from '../geoCounts';
import { keyInWords } from '../plainWords';

type Miss = { kind: string; what?: string; state?: string; have?: number; declared?: number; others?: number };
type Ready = { ready: boolean; missing: Miss[]; declared: { source: string; licence: string; reason: string; at: number; approvedAt?: number } | null; waitsForSecond: boolean };
const say = (m: Miss) => m.kind === 'not_declared' ? 'Nobody has said and confirmed how many places the official list has'
  : m.kind === 'demo' ? `${m.have} starter rows are still there` : m.kind === 'states' ? 'The confirmed list does not have every state'
  : m.kind === 'counts_elsewhere' ? `One part of the app still uses the old list: ${keyInWords(m.what ?? '')}`
  : `${m.state}: ${m.have} ${m.kind === 'pincodes' ? 'PIN codes' : m.kind} of ${m.declared ?? 'an unknown number'}${m.others ? `, and ${m.others} older ones` : ''}`;

export function GeoReady({ codes }: { codes: string[] }) {
  const { Card, Pill, ApiErr } = KIT; const r = useApi<Ready>('/admin/geo/ready'); const [f, setF] = useState({ text: '', source: '', licence: '', reason: '' }); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (path: string, done: string, body?: unknown) => { setBusy(true); setMsg(''); try { await api(path, { method: 'POST', body }); setMsg(done); setF({ text: '', source: '', licence: '', reason: '' }); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const send = () => { const states = readCounts(f.text, codes); if (typeof states === 'string') return setMsg(states); void go('/admin/geo/declared', 'Saved. A second member of staff has to confirm it.', { states, source: f.source.trim(), licence: f.licence.trim(), reason: f.reason.trim() }); };
  const d = r.data; if (r.error) return <ApiErr msg={r.error} off={r.off} retry={r.reload} />;
  return <Card title="Is the list complete?" extra={d ? <Pill tone={d.ready ? 'green' : 'amber'}>{d.ready ? 'complete' : 'not yet'}</Pill> : null}>
    {!d ? <p className="muted">Loading…</p> : <>
      {d.missing.length ? <ul className="small">{d.missing.slice(0, 12).map((m, i) => <li key={i}>{say(m)}</li>)}{d.missing.length > 12 ? <li>and {d.missing.length - 12} more</li> : null}</ul> : null}
      {d.declared ? <p className="small muted">Official list: {d.declared.source}. Licence: {d.declared.licence}.</p> : null}
      {d.waitsForSecond ? <button className="btn sm prism" disabled={busy} onClick={() => go('/admin/geo/declared/approve', 'Confirmed')}>Confirm these numbers</button> : null}
      <details className="mt"><summary>Enter the numbers of the official list</summary>
        <p className="muted small">One line for each state and union territory: code, districts, PIN codes. For example KA,31,1354</p>
        <textarea aria-label="Numbers for each state" rows={6} style={{ width: '100%', fontFamily: 'monospace' }} value={f.text} onChange={e => setF({ ...f, text: e.target.value })} />
        <div className="row mt">{([['source', 'Where the list is from', 200], ['licence', 'Its licence', 200], ['reason', 'Why now (10 letters or more)', 300]] as const).map(([k, p, n]) => <input key={k} aria-label={p} placeholder={p} maxLength={n} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} />)}
          <button className="btn sm" disabled={busy || !f.text.trim() || f.source.trim().length < 5 || f.licence.trim().length < 5 || f.reason.trim().length < 10} onClick={send}>Save</button></div></details></>}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </Card>;
}
