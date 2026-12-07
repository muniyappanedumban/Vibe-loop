/* Business name and document versions. GET/PUT /admin/legal (a second finance person approves the name); GET /admin/privacy/consents/stats, PUT /admin/legal/versions. */
import { useState } from 'react';
import { KIT } from '../App';
import { ApprovalPending, api, useApi } from '../api';

type Stats = { versions: Record<string, string>; rows: { document: string; version: string; accepted: boolean; users: number }[] };
const DOC: Record<string, string> = { terms: 'Terms', privacy: 'Privacy policy', marketing: 'Marketing messages', voice: 'Voice features' };
const say = (e: unknown) => e instanceof ApprovalPending ? `${e.message} Nothing has changed yet.` : e instanceof Error ? e.message : String(e);

export function LegalDesk() {
  const { Card, ApiErr } = KIT; const name = useApi<{ businessName: string }>('/admin/legal'); const docs = useApi<Stats>('/admin/privacy/consents/stats'); const me = useApi<{ perms: string[] }>('/admin/me/permissions');
  const [nm, setNm] = useState<string | null>(null); const [ver, setVer] = useState<Record<string, string>>({}); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ at: 'name' | 'docs'; text: string } | null>(null);
  const can = (p: string) => !!me.data?.perms.includes(p);
  const run = async (at: 'name' | 'docs', f: () => Promise<unknown>) => { setBusy(true); setMsg(null); try { await f(); setMsg({ at, text: 'Saved' }); setNm(null); setVer({}); } catch (e) { setMsg({ at, text: say(e) }); } finally { setBusy(false); setSure(false); name.reload(); docs.reload(); } };
  const v = nm ?? name.data?.businessName ?? ''; const changed = Object.fromEntries(Object.entries(ver).filter(([k, x]) => x.trim() && x.trim() !== docs.data?.versions[k]).map(([k, x]) => [k, x.trim()]));
  return <div className="grid">
    <Card title="Business name"><p className="note">Shown on the legal, contact and complaint pages. A second finance person approves a change.</p>
      {name.error ? <ApiErr msg={name.error} retry={name.reload} /> : !name.data ? <p className="muted" role="status">Loading…</p> : <div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Registered business name" className="grow" maxLength={120} disabled={!can('finance.write')} value={v} onChange={e => setNm(e.target.value)} />
        {can('finance.write') ? <button className="btn sm" disabled={busy || v.trim().length < 2 || v.trim() === name.data.businessName} onClick={() => run('name', () => api('/admin/legal', { method: 'PUT', body: { businessName: v.trim() } }))}>Ask for the change</button> : null}</div>}
      {msg?.at === 'name' ? <p className="small" role="status">{msg.text}</p> : null}</Card>
    <Card title="Document versions"><p className="note">With a new version of the Terms or the Privacy policy, people are asked again. Marketing and voice are their own choice.</p>
      {docs.error ? <ApiErr msg={docs.error} retry={docs.reload} /> : !docs.data ? <p className="muted" role="status">Loading…</p> : <table><thead><tr><th>Document</th><th>Version</th><th className="num">Agreed to it</th><th className="num">Said no</th></tr></thead><tbody>
        {Object.entries(docs.data.versions).map(([k, cur]) => { const n = (a: boolean) => docs.data!.rows.find(r => r.document === k && r.version === cur && r.accepted === a)?.users ?? 0;
          return <tr key={k}><td>{DOC[k] ?? k}</td><td><input aria-label={`Version of ${DOC[k] ?? k}`} maxLength={20} disabled={!can('privacy.write')} value={ver[k] ?? cur} onChange={e => { setVer({ ...ver, [k]: e.target.value }); setSure(false); }} /></td><td className="num">{n(true)}</td><td className="num">{n(false)}</td></tr>; })}</tbody></table>}
      {Object.keys(changed).length ? sure ? <div className="banner mt" role="alertdialog" aria-label="Confirm"><p>New version of: {Object.keys(changed).map(k => DOC[k] ?? k).join(', ')}.{changed.terms || changed.privacy ? ' Everyone is asked again.' : ''}</p><div className="row"><button className="btn sm prism" disabled={busy} onClick={() => run('docs', () => api('/admin/legal/versions', { method: 'PUT', body: changed }))}>Yes, publish</button><button className="btn sm ghost" onClick={() => setSure(false)}>Back</button></div></div>
        : <button className="btn sm mt" onClick={() => setSure(true)}>Publish the new version</button> : null}
      {msg?.at === 'docs' ? <p className="small" role="status">{msg.text}</p> : null}</Card>
  </div>;
}
