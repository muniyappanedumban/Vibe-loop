/* Media rights registry (rights perm). File a rights record for a library asset, see why it can't be approved yet,
   approve (another reviewer) / reject / suspend. Only APPROVED, in-term records make an asset selectable in the app.
   GET/POST/PUT /admin/rights/assets…, docs/media/ASSET_RIGHTS_POLICY.md */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { FilmSongs } from './FilmSongs';
import { RightsRules, type Rules } from './RightsRules';
import { codeWord } from '../plainWords';

type Asset = { id: string; type: string; refId: string | null; title: string; rightsHolder: string; source: string; license: { name: string; version: string; url: string };
  permissions: Record<string, boolean>; status: string; reviewer: string | null; reason: string; createdBy: string; at: number };
type Full = Asset & { problems: string[]; history: { action: string; by: string; at: number; detail: Record<string, unknown> }[] };
const TEMPLATE = { type: 'sound', refId: '', title: '', rightsHolder: '', source: 'open_license', licenseName: 'CC BY', licenseVersion: '4.0', licenseUrl: 'https://creativecommons.org/licenses/by/4.0/',
  evidenceRef: '', ownershipDeclaration: '', permissions: { commercial: true, edit: true, inApp: true, redistribute: false }, attribution: '', territory: 'WORLD',
  composition: { holder: '', license: 'CC BY 4.0' }, recording: { holder: '', license: 'CC BY 4.0' } };

export function RightsRegistry() {
  const { Card, Pill } = KIT;
  const [status, setStatus] = useState('PENDING_REVIEW'); const [msg, setMsg] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null);
  const list = useApi<{ counts: Record<string, number>; assets: Asset[]; settings: Rules }>(`/admin/rights/assets?status=${status}`);
  const one = useApi<Full>(open ? `/admin/rights/assets/${open}` : null);
  const [form, setForm] = useState(JSON.stringify(TEMPLATE, null, 2)); const [reason, setReason] = useState('');
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); list.reload(); one.reload(); } catch (e) { setMsg((e as Error).message); } };
  const tone = (s: string) => (s === 'APPROVED' ? 'green' : s === 'PENDING_REVIEW' ? 'amber' : 'red');
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <FilmSongs />
      <Card title="Rights records" extra={<div className="row">{['PENDING_REVIEW', 'APPROVED', 'SUSPENDED', 'REJECTED'].map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} aria-pressed={status === s} onClick={() => setStatus(s)}>{s.replace('_', ' ').toLowerCase()} {list.data?.counts[s] ?? 0}</button>)}</div>}>
        {!list.data ? <p className="muted">{list.error ?? 'Loading…'}</p> : !list.data.assets.length ? <p className="muted">Nothing here.</p> : (
          <table><thead><tr><th>Asset</th><th>Holder</th><th>Licence</th><th>Status</th><th /></tr></thead>
            <tbody>{list.data.assets.map(a => (
              <tr key={a.id}><td><b>{a.title}</b><div className="small muted">{codeWord(a.type)}{a.refId ? ` · ${a.refId}` : ''} · {a.source}</div></td><td>{a.rightsHolder}</td>
                <td className="small">{a.license.name} {a.license.version}</td><td><Pill tone={tone(a.status)}>{a.status}</Pill>{a.reason ? <div className="small muted">{a.reason}</div> : null}</td>
                <td><button className="btn sm ghost" onClick={() => setOpen(a.id)}>Open</button></td></tr>))}</tbody></table>)}
      </Card>
      {open && one.data ? (
        <Card title={one.data.title} extra={<Pill tone={tone(one.data.status)}>{one.data.status}</Pill>}>
          {one.data.problems.length ? <><p className="small"><b>Can't approve yet:</b></p><ul className="small">{one.data.problems.map(p => <li key={p}>{p}</li>)}</ul></> : <p className="small">All licence checks pass.</p>}
          <input placeholder="Reason (for reject / suspend)" value={reason} onChange={e => setReason(e.target.value)} />
          <div className="row mt">
            <button className="btn sm prism" disabled={!!one.data.problems.length} onClick={() => go(async () => { await api(`/admin/rights/assets/${open}/approve`, { method: 'POST', body: {} }); return 'Approved'; })}>Approve</button>
            <button className="btn sm ghost" disabled={reason.trim().length < 3} onClick={() => go(async () => { await api(`/admin/rights/assets/${open}/reject`, { method: 'POST', body: { reason } }); return 'Rejected'; })}>Reject</button>
            <button className="btn sm ghost" disabled={reason.trim().length < 3} onClick={() => go(async () => { await api(`/admin/rights/assets/${open}/suspend`, { method: 'POST', body: { reason } }); return 'Suspended'; })}>Suspend</button>
          </div>
          <p className="small muted mt">History</p>
          <ol className="small">{one.data.history.map((h, i) => <li key={i}>{new Date(h.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })} · {h.action} · {h.by}</li>)}</ol>
        </Card>) : null}
      {list.data ? <RightsRules rules={list.data.settings} reload={list.reload} /> : null}
      <Card title="File a rights record (code form)">
        <textarea rows={14} style={{ width: '100%', fontFamily: 'monospace' }} value={form} onChange={e => setForm(e.target.value)} />
        <div className="row mt"><button className="btn sm prism" onClick={() => go(async () => {
          let v: Record<string, unknown>; try { v = JSON.parse(form); } catch { return 'Not valid JSON'; }
          if (!v.refId) delete v.refId;
          const r = await api<{ id: string }>('/admin/rights/assets', { method: 'POST', body: v }); setOpen(r.id); setStatus('PENDING_REVIEW'); return 'Filed — another reviewer must approve it'; })}>File</button></div>
      </Card>
    </div>
  );
}
