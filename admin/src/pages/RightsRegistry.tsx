/* Media rights registry (rights perm). File a rights record for a library asset, see why it can't be approved yet,
   approve (another reviewer) / reject / suspend. Only APPROVED, in-term records make an asset selectable in the app.
   GET/POST/PUT /admin/rights/assets…, docs/media/ASSET_RIGHTS_POLICY.md */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { FilmSongs } from './FilmSongs';
import { RightsRules, type Rules } from './RightsRules';
import { codeWord } from '../plainWords';
import { ReuseTerms } from './ListDesks';

type Asset = { id: string; type: string; refId: string | null; title: string; rightsHolder: string; source: string; license: { name: string; version: string; url: string };
  permissions: Record<string, boolean>; status: string; reviewer: string | null; reason: string; createdBy: string; at: number };
type Full = Asset & { problems: string[]; history: { action: string; by: string; at: number; detail: Record<string, unknown> }[] };
const KINDS: [string, string][] = [['sound', 'Sound or song'], ['preset', 'Photo or video look'], ['sticker', 'Sticker'], ['font', 'Font'], ['image', 'Picture'], ['video', 'Video'], ['other', 'Something else']];
const FROM: [string, string][] = [['own', 'We made it'], ['commissioned', 'Made for us, on our order'], ['licensed', 'We bought a licence'], ['open_license', 'Open licence (free to use)'], ['public_domain', 'Nobody owns it any more'], ['creator_upload', 'A creator uploaded it']];
const MAY: [string, string][] = [['inApp', 'Use inside the app'], ['commercial', 'Use for earning money'], ['edit', 'Change or cut it'], ['redistribute', 'Pass the file on']];
type New = { type: string; refId: string; title: string; rightsHolder: string; source: string; licenseName: string; licenseVersion: string; licenseUrl: string; evidenceRef: string; ownershipDeclaration: string; permissions: Record<string, boolean>; attribution: string; territory: string; composition: { holder: string; license: string }; recording: { holder: string; license: string } };
const EMPTY: New = { type: 'sound', refId: '', title: '', rightsHolder: '', source: 'open_license', licenseName: 'CC BY', licenseVersion: '4.0', licenseUrl: 'https://creativecommons.org/licenses/by/4.0/', evidenceRef: '', ownershipDeclaration: '',
  permissions: { inApp: true, commercial: true, edit: true, redistribute: false }, attribution: '', territory: 'WORLD', composition: { holder: '', license: 'CC BY 4.0' }, recording: { holder: '', license: 'CC BY 4.0' } };

export function RightsRegistry() {
  const { Card, Pill } = KIT;
  const [status, setStatus] = useState('PENDING_REVIEW'); const [msg, setMsg] = useState<string | null>(null); const [open, setOpen] = useState<string | null>(null);
  const list = useApi<{ counts: Record<string, number>; assets: Asset[]; settings: Rules }>(`/admin/rights/assets?status=${status}`);
  const one = useApi<Full>(open ? `/admin/rights/assets/${open}` : null);
  const [f, setF] = useState<New>(EMPTY); const put = (x: Partial<New>) => setF(v => ({ ...v, ...x })); const [reason, setReason] = useState('');
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); list.reload(); one.reload(); } catch (e) { setMsg((e as Error).message); } };
  const tone = (s: string) => (s === 'APPROVED' ? 'green' : s === 'PENDING_REVIEW' ? 'amber' : 'red');
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <FilmSongs />
      <Card title="Rights records" extra={<div className="row">{['PENDING_REVIEW', 'APPROVED', 'SUSPENDED', 'REJECTED'].map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} aria-pressed={status === s} onClick={() => setStatus(s)}>{codeWord(s.toLowerCase())} {list.data?.counts[s] ?? 0}</button>)}</div>}>
        {!list.data ? <p className="muted">{list.error ?? 'Loading…'}</p> : !list.data.assets.length ? <p className="muted">Nothing here.</p> : (
          <table><thead><tr><th>Asset</th><th>Holder</th><th>Licence</th><th>Status</th><th /></tr></thead>
            <tbody>{list.data.assets.map(a => (
              <tr key={a.id}><td><b>{a.title}</b><div className="small muted">{codeWord(a.type)}{a.refId ? ` · ${a.refId}` : ''} · {a.source}</div></td><td>{a.rightsHolder}</td>
                <td className="small">{a.license.name} {a.license.version}</td><td><Pill tone={tone(a.status)}>{a.status.toLowerCase()}</Pill>{a.reason ? <div className="small muted">{a.reason}</div> : null}</td>
                <td><button className="btn sm ghost" onClick={() => setOpen(a.id)}>Open</button></td></tr>))}</tbody></table>)}
      </Card>
      {open && one.data ? (
        <Card title={one.data.title} extra={<Pill tone={tone(one.data.status)}>{one.data.status.toLowerCase()}</Pill>}>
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
      <Card title="File a rights record">
        <p className="small muted">Write down who owns a sound, picture or font before it is used. Another reviewer has to approve it.</p>
        <form onSubmit={e => { e.preventDefault(); void go(async () => {
          const { refId, composition, recording, ...rest } = f; const r = await api<{ id: string }>('/admin/rights/assets', { method: 'POST', body: { ...rest, ...(refId.trim() ? { refId: refId.trim() } : {}), ...(f.type === 'sound' ? { composition, recording } : {}) } });
          setF(EMPTY); setOpen(r.id); setStatus('PENDING_REVIEW'); return 'Filed. Another reviewer must approve it.'; }); }}>
          <div className="grid g2" style={{ gap: 8 }}>
            <label className="small">What is it?<select value={f.type} onChange={e => put({ type: e.target.value })}>{KINDS.map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select></label>
            <label className="small">Name<input required maxLength={160} value={f.title} onChange={e => put({ title: e.target.value })} /></label>
            <label className="small">Who holds the rights?<input required maxLength={160} value={f.rightsHolder} onChange={e => put({ rightsHolder: e.target.value })} /></label>
            <label className="small">Where is it from?<select value={f.source} onChange={e => put({ source: e.target.value })}>{FROM.map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select></label>
            <label className="small">Licence<input required maxLength={80} value={f.licenseName} onChange={e => put({ licenseName: e.target.value })} /></label>
            <label className="small">Version<input maxLength={20} value={f.licenseVersion} onChange={e => put({ licenseVersion: e.target.value })} /></label>
            <label className="small">Link to the licence<input type="url" maxLength={300} value={f.licenseUrl} onChange={e => put({ licenseUrl: e.target.value })} /></label>
            <label className="small">Where the proof is kept<input maxLength={300} placeholder="Bill number, e-mail, folder" value={f.evidenceRef} onChange={e => put({ evidenceRef: e.target.value })} /></label>
            <label className="small">Credit line people see<input maxLength={300} value={f.attribution} onChange={e => put({ attribution: e.target.value })} /></label>
            <label className="small">Where it may be used<input maxLength={60} pattern="WORLD|[A-Z]{2}(,[A-Z]{2})*" title="WORLD, or countries with two letters: IN,LK" value={f.territory} onChange={e => put({ territory: e.target.value.toUpperCase() })} /></label>
            {f.type === 'sound' ? (['composition', 'recording'] as const).map(k => <div key={k} className="small"><b>{k === 'composition' ? 'The song itself (words and tune)' : 'This recording'}</b>
              <input required aria-label={`Who holds the ${k}`} placeholder="Who holds it" maxLength={160} value={f[k].holder} onChange={e => put({ [k]: { ...f[k], holder: e.target.value } })} />
              <input required aria-label={`Licence of the ${k}`} placeholder="Licence" maxLength={80} value={f[k].license} onChange={e => put({ [k]: { ...f[k], license: e.target.value } })} /></div>) : null}
            <label className="small">Which one in the app? (its ID, optional)<input maxLength={60} value={f.refId} onChange={e => put({ refId: e.target.value })} /></label>
          </div>
          {f.source === 'own' || f.source === 'commissioned' ? <label className="small">Our statement that it is ours<textarea rows={3} maxLength={4000} value={f.ownershipDeclaration} onChange={e => put({ ownershipDeclaration: e.target.value })} /></label> : null}
          <fieldset><legend className="small">What may we do with it?</legend><div className="row wrap">{MAY.map(([k, w]) => <label key={k} className="row small"><input type="checkbox" checked={f.permissions[k]} onChange={e => put({ permissions: { ...f.permissions, [k]: e.target.checked } })} /> {w}</label>)}</div></fieldset>
          <div className="row mt"><button className="btn sm prism" disabled={!f.title.trim() || !f.rightsHolder.trim()}>File</button></div></form>
      <ReuseTerms />
      </Card>
    </div>
  );
}
