/* Child safety (vlq #355): launch gate, cases, evidence hold, authority report record, hash-list import. Public launch stays
   blocked until every check is green. Reports are filed by staff on the authority's own site; this page records them. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

export function ChildSafety() {
  const { Card, Pill } = KIT;
  const rd = useApi<any>('/admin/child-safety/readiness'); const cs = useApi<any>('/admin/child-safety/cases');
  const [msg, setMsg] = useState<string | null>(null); const [pol, setPol] = useState({ contact: '', agencyRegistered: false, reason: '' });
  const [hs, setHs] = useState({ text: '', source: '', reason: '' }); const [rep, setRep] = useState<Record<string, { agency: string; reference: string }>>({});
  const go = async (p: Promise<any>, ok: string) => { try { await p; setMsg(ok); rd.reload(); cs.reload(); } catch (e) { setMsg((e as Error).message); } };
  const ask = (q: string) => { const r = prompt(q); return r && r.trim().length >= 3 ? r.trim() : null; };
  return <div className="grid">
    {msg ? <p className="small">{msg}</p> : null}
    <Card title="Launch readiness">
      {rd.error ? <p className="muted">{rd.error}</p> : !rd.data ? <p className="muted">Loading…</p> : <>
        <p>{rd.data.launchReady ? <Pill tone="mint">Ready</Pill> : <Pill tone="red">Public launch blocked</Pill>}</p>
        <ul className="small">{rd.data.checks.map((c: any) => <li key={c.key}>{c.ok ? '✅' : '❌'} {c.label}{c.count != null ? ` (${c.count})` : ''}</li>)}</ul>
        <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
          <input placeholder="Reporting contact (role/name)" value={pol.contact} onChange={e => setPol({ ...pol, contact: e.target.value })} />
          <label className="small"><input type="checkbox" checked={pol.agencyRegistered} onChange={e => setPol({ ...pol, agencyRegistered: e.target.checked })} /> Authority account registered</label>
          <input placeholder="Reason (required)" value={pol.reason} onChange={e => setPol({ ...pol, reason: e.target.value })} />
          <button className="btn sm prism" disabled={pol.reason.trim().length < 3} onClick={() => go(api('/admin/child-safety/policy', { method: 'PUT', body: pol }), 'Saved')}>Save</button>
          <button className="btn sm ghost" onClick={() => { const r = ask('Reason: drill run end to end?'); if (r) go(api('/admin/child-safety/drill', { method: 'POST', body: { reason: r } }), 'Drill recorded'); }}>Mark drill done</button>
        </div></>}
    </Card>
    <Card title="Cases">
      {!cs.data?.items?.length ? <p className="muted">No child-safety cases.</p> : <table><thead><tr><th>Case</th><th>Status</th><th>Hold</th><th>Reports</th><th /></tr></thead><tbody>
        {cs.data.items.map((c: any) => { const r = rep[c.id] ?? { agency: 'ncrp', reference: '' }; return <tr key={c.id}>
          <td className="small"><code>{c.id}</code><br />{c.title}</td><td>{c.status}</td>
          <td className="small">{c.hold ? `until ${new Date(c.hold.until).toLocaleDateString('en-IN')}` : <button className="btn sm" onClick={() => { const x = ask('Reason for the evidence hold?'); if (x) go(api(`/admin/child-safety/cases/${c.id}/hold`, { method: 'POST', body: { reason: x } }), 'Evidence on hold'); }}>Hold evidence</button>}</td>
          <td className="small">{c.reports.map((x: any) => `${cs.data.agencies[x.agency]} · ${x.reference}`).join('; ') || '—'}</td>
          <td><select value={r.agency} onChange={e => setRep({ ...rep, [c.id]: { ...r, agency: e.target.value } })}>{Object.entries<string>(cs.data.agencies).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            <input placeholder="Report reference" value={r.reference} onChange={e => setRep({ ...rep, [c.id]: { ...r, reference: e.target.value } })} />
            <button className="btn sm prism" disabled={!c.hold || r.reference.trim().length < 3} onClick={() => { const x = ask('Reason?'); if (x) go(api(`/admin/child-safety/cases/${c.id}/report`, { method: 'POST', body: { ...r, reason: x } }), 'Report recorded'); }}>Record report</button></td></tr>; })}</tbody></table>}
    </Card>
    <Card title="Import a hash list">
      <p className="small muted">One SHA-256 per line, from a vendor or authority list. Invalid lines are skipped.</p>
      <textarea rows={5} style={{ width: '100%' }} value={hs.text} onChange={e => setHs({ ...hs, text: e.target.value })} />
      <div className="row mt" style={{ gap: 8 }}><input placeholder="Source" value={hs.source} onChange={e => setHs({ ...hs, source: e.target.value })} /><input placeholder="Reason (required)" value={hs.reason} onChange={e => setHs({ ...hs, reason: e.target.value })} />
        <button className="btn sm prism" disabled={!hs.text.trim() || hs.source.trim().length < 2 || hs.reason.trim().length < 3} onClick={() => go(api('/admin/child-safety/hashes/import', { method: 'POST', body: { hashes: hs.text.split(/\s+/).filter(Boolean), source: hs.source, reason: hs.reason } }).then((r: any) => setMsg(`Added ${r.added}, already there ${r.alreadyPresent}, invalid ${r.invalid}`)), 'Imported')}>Import</button></div>
    </Card>
  </div>;
}
