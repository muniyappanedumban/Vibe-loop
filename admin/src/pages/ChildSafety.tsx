/* Child safety (vlq #355): launch gate, cases, evidence hold, the report made to the authority, and lists of known pictures (hashes).
   Staff file the report on the authority's own site; this page only records it. No picture is ever shown here. /admin/child-safety/* (child_safety.py). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { codeWord } from '../plainWords';

type Policy = { contact: string; agencyRegistered: boolean };
type Ready = { policy: Policy; launchReady: boolean; checks: { key: string; label: string; ok: boolean; count?: number }[] };
type Case = { id: string; kind: string; severity: string; title: string; status: string; userId: string | null; at: number; hold: { until: number; by: string } | null; reports: { agency: string; reference: string; by: string; at: number }[] };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const long = (s: string) => s.trim().length >= 3;

function CaseRow({ c, agencies, act, busy }: { c: Case; agencies: Record<string, string>; act: (path: string, body: unknown, done: string) => Promise<boolean>; busy: boolean }) {
  const [why, setWhy] = useState(''); const [agency, setAgency] = useState('ncrp'); const [ref, setRef] = useState(''); const [sure, setSure] = useState(false);
  const base = `/admin/child-safety/cases/${encodeURIComponent(c.id)}`;
  return <tr><td><b>{c.title}</b><br /><small className="muted">{when(c.at)} · <code>{c.id}</code>{c.userId ? <> · person <code>{c.userId}</code></> : null}</small></td>
    <td>{codeWord(c.status)}<br /><small>{c.hold ? `Evidence kept until ${when(c.hold.until)}` : 'Evidence is not on hold'}</small></td>
    <td className="small">{c.reports.length ? c.reports.map((x, i) => <div key={i}>{agencies[x.agency] ?? x.agency}: {x.reference} ({when(x.at)})</div>) : 'Not reported'}</td>
    <td><input aria-label={`Reason for ${c.id}`} placeholder="Reason (needed)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
      <div className="row" style={{ flexWrap: 'wrap' }}><button className="btn sm" disabled={busy || !long(why)} onClick={async () => { if (await act(`${base}/hold`, { reason: why.trim() }, 'The evidence is on hold for 90 days')) setWhy(''); }}>{c.hold ? 'Extend the hold' : 'Put evidence on hold'}</button></div>
      {c.hold ? <div className="mt"><select aria-label={`Authority for ${c.id}`} value={agency} onChange={e => setAgency(e.target.value)}>{Object.entries(agencies).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        <input aria-label={`Report number for ${c.id}`} placeholder="Report number from the authority" maxLength={80} value={ref} onChange={e => setRef(e.target.value)} />
        <label className="small"><input type="checkbox" checked={sure} onChange={e => setSure(e.target.checked)} /> I filed this report{c.userId ? '. The account will be suspended' : ''}</label>
        <button className="btn sm danger" disabled={busy || !sure || !long(ref) || !long(why)} onClick={async () => { if (await act(`${base}/report`, { agency, reference: ref.trim(), reason: why.trim() }, 'The report is recorded')) { setRef(''); setWhy(''); setSure(false); } }}>Record the report</button></div> : null}</td></tr>;
}

export function ChildSafety() {
  const { Card, Pill } = KIT; const rd = useApi<Ready>('/admin/child-safety/readiness'); const [at, setAt] = useState(0); const cs = useApi<{ items: Case[]; agencies: Record<string, string>; total: number; notReported: number }>(`/admin/child-safety/cases?offset=${at}`);
  const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [edit, setEdit] = useState<Partial<Policy>>({}); const [why, setWhy] = useState(''); const pol = { contact: '', agencyRegistered: false, ...rd.data?.policy, ...edit }; const [drill, setDrill] = useState('');
  const [hs, setHs] = useState({ text: '', source: '', reason: '' }); const hashes = hs.text.split(/\s+/).filter(Boolean);
  const run = async (fn: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await fn()); rd.reload(); cs.reload(); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const act = (path: string, body: unknown, done: string) => run(async () => { await api(path, { method: 'POST', body }); return done; });
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Cases">
      <p className="note">File the report on the authority’s own site first, then record its number here. Nothing is sent from this page.</p>
      {cs.error ? <Off r={cs} /> : !cs.data ? <p className="muted">Loading…</p> : !cs.data.items.length ? <p className="muted">No child-safety cases.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Case</th><th>Status</th><th>Reports</th><th>Act</th></tr></thead>
        <tbody>{cs.data.items.map(c => <CaseRow key={c.id} c={c} agencies={cs.data!.agencies} act={act} busy={busy} />)}</tbody></table></div>}
      {cs.data?.total ? <div className="row small"><span className="muted">{cs.data.total} cases, {cs.data.notReported} not reported yet. These come first.</span>{at ? <button className="btn sm ghost" onClick={() => setAt(at - 200)}>Back</button> : null}{at + 200 < cs.data.total ? <button className="btn sm ghost" onClick={() => setAt(at + 200)}>Next 200</button> : null}</div> : null}
    </Card>
    <Card title="Ready for the public launch?" extra={rd.data ? <Pill tone={rd.data.launchReady ? 'mint' : 'red'}>{rd.data.launchReady ? 'Ready' : 'Not ready'}</Pill> : null}>
      {rd.error ? <Off r={rd} /> : <ul className="small">{(rd.data?.checks ?? []).map(c => <li key={c.key}><b>{c.ok ? 'Done' : 'Missing'}:</b> {c.label}{c.count != null ? ` (${c.count})` : ''}</li>)}</ul>}
      <div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Who files reports" placeholder="Who files reports (name or role)" maxLength={120} value={pol.contact} onChange={e => setEdit({ ...edit, contact: e.target.value })} />
        <label className="small"><input type="checkbox" checked={pol.agencyRegistered} onChange={e => setEdit({ ...edit, agencyRegistered: e.target.checked })} /> Our account with the authority is registered</label>
        <input aria-label="Reason for the change" placeholder="Reason (needed)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm" disabled={busy || !rd.data || !long(why)} onClick={() => run(async () => { await api('/admin/child-safety/policy', { method: 'PUT', body: { ...pol, reason: why.trim() } }); setEdit({}); setWhy(''); return 'Saved successfully.'; })}>Save</button></div>
      <div className="row mt"><input aria-label="Reason for the drill" placeholder="What was tried in the drill" maxLength={300} value={drill} onChange={e => setDrill(e.target.value)} />
        <button className="btn sm ghost" disabled={busy || !long(drill)} onClick={async () => { if (await act('/admin/child-safety/drill', { reason: drill.trim() }, 'The drill is recorded')) setDrill(''); }}>The drill was done</button></div>
    </Card>
    <Card title="Add a list of known pictures">
      <p className="small muted">One SHA-256 code per line, from an authority or a vendor. Codes that aren’t valid are skipped.</p>
      <textarea aria-label="SHA-256 codes" rows={5} style={{ width: '100%' }} value={hs.text} onChange={e => setHs({ ...hs, text: e.target.value })} />
      <div className="row"><input aria-label="Where the list is from" placeholder="Where the list is from" maxLength={60} value={hs.source} onChange={e => setHs({ ...hs, source: e.target.value })} />
        <input aria-label="Reason for the list" placeholder="Reason (needed)" maxLength={300} value={hs.reason} onChange={e => setHs({ ...hs, reason: e.target.value })} />
        <button className="btn sm" disabled={busy || !hashes.length || !long(hs.reason) || hs.source.trim().length < 2} onClick={() => run(async () => {
          const t = { added: 0, alreadyPresent: 0, invalid: 0 };      // 10,000 at a time: a request holds at most 1 MB. After a failure the same list can be sent again
          for (let i = 0; i < hashes.length; i += 10000) { const r = await api<typeof t>('/admin/child-safety/hashes/import', { method: 'POST', body: { hashes: hashes.slice(i, i + 10000), source: hs.source.trim(), reason: hs.reason.trim() } }); t.added += r.added; t.alreadyPresent += r.alreadyPresent; t.invalid += r.invalid; }
          setHs({ text: '', source: '', reason: '' }); return `${t.added} added, ${t.alreadyPresent} already there, ${t.invalid} not valid`; })}>Add {hashes.length || ''}</button></div>
    </Card>
  </div>;
}
