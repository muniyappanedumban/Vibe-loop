/* Business name, document versions, policy drafts (backend/app/legal_drafts.py, legal_versions.py) and the limits for a price on reusing a post (content_licence.py). GET/PUT /admin/legal (a second finance person approves the name); GET /admin/privacy/consents/stats, PUT /admin/legal/versions. */
import { useState } from 'react';
import { KIT, useMay } from '../App';
import { ApprovalPending, api, useApi } from '../api';

type Stats = { versions: Record<string, string>; rows: { document: string; version: string; accepted: boolean; users: number }[] };
const DOC: Record<string, string> = { terms: 'Terms', privacy: 'Privacy policy', marketing: 'Marketing messages', voice: 'Voice features', face: 'My avatar from my photos' };
type Draft = { slug: string; title: string; made: boolean; version: number | null; published: boolean; needLawyer: boolean; asked: { version: number; by: string } | null; read: { version: number; lawyer: string; reference: string; by: string; at: number } | null; readNow: boolean };
type Limits = { leastPaise: number; mostPaise: number; count: Record<string, number>; money: string };
const STATE: Record<string, string> = { asked: 'waiting for the author', agreed: 'waiting for the payment between the two', active: 'agreed and begun', no: 'refused', cancelled: 'taken back' };
const say = (e: unknown) => e instanceof ApprovalPending ? `${e.message} Nothing has changed yet.` : e instanceof Error ? e.message : String(e);

export function LegalDesk() {
  const { Card, ApiErr } = KIT; const seeName = useMay()('config.read'); const name = useApi<{ businessName: string }>(seeName ? '/admin/legal' : null); const docs = useApi<Stats>('/admin/privacy/consents/stats'); const me = useApi<{ perms: string[] }>('/admin/me/permissions');
  const [nm, setNm] = useState<string | null>(null); const [ver, setVer] = useState<Record<string, string>>({}); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ at: 'name' | 'docs'; text: string } | null>(null);
  const can = (p: string) => !!me.data?.perms.includes(p);
  const run = async (at: 'name' | 'docs', f: () => Promise<unknown>) => { setBusy(true); setMsg(null); try { await f(); setMsg({ at, text: 'Saved successfully.' }); setNm(null); setVer({}); } catch (e) { setMsg({ at, text: say(e) }); } finally { setBusy(false); setSure(false); name.reload(); docs.reload(); } };
  const v = nm ?? name.data?.businessName ?? ''; const changed = Object.fromEntries(Object.entries(ver).filter(([k, x]) => x.trim() && x.trim() !== docs.data?.versions[k]).map(([k, x]) => [k, x.trim()]));
  return <div className="grid">
    {seeName ? <Card title="Business name"><p className="note">Shown on the legal, contact and complaint pages. A second finance person approves a change.</p>
      {name.error ? <ApiErr msg={name.error} off={name.off} retry={name.reload} /> : !name.data ? <p className="muted" role="status">Loading…</p> : <div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Registered business name" className="grow" maxLength={120} disabled={!can('finance.write')} value={v} onChange={e => setNm(e.target.value)} />
        {can('finance.write') ? <button className="btn sm" disabled={busy || v.trim().length < 2 || v.trim() === name.data.businessName} onClick={() => run('name', () => api('/admin/legal', { method: 'PUT', body: { businessName: v.trim() } }))}>Ask for the change</button> : null}</div>}
      {msg?.at === 'name' ? <p className="small" role="status">{msg.text}</p> : null}</Card> : null}
    <Card title="Document versions"><p className="note">With a new version of the Terms or the Privacy policy, people are asked again. Marketing and voice are their own choice.</p>
      {docs.error ? <ApiErr msg={docs.error} off={docs.off} retry={docs.reload} /> : !docs.data ? <p className="muted" role="status">Loading…</p> : <table><thead><tr><th>Document</th><th>Version</th><th className="num">Agreed to it</th><th className="num">Said no</th></tr></thead><tbody>
        {Object.entries(docs.data.versions).map(([k, cur]) => { const n = (a: boolean) => docs.data!.rows.find(r => r.document === k && r.version === cur && r.accepted === a)?.users ?? 0;
          return <tr key={k}><td>{DOC[k] ?? k}</td><td><input aria-label={`Version of ${DOC[k] ?? k}`} maxLength={20} disabled={!can('privacy.write')} value={ver[k] ?? cur} onChange={e => { setVer({ ...ver, [k]: e.target.value }); setSure(false); }} /></td><td className="num">{n(true)}</td><td className="num">{n(false)}</td></tr>; })}</tbody></table>}
      {Object.keys(changed).length ? sure ? <div className="banner mt" role="alertdialog" aria-label="Confirm"><p>New version of: {Object.keys(changed).map(k => DOC[k] ?? k).join(', ')}.{changed.terms || changed.privacy ? ' Everyone is asked again.' : ''}</p><div className="row"><button className="btn sm prism" disabled={busy} onClick={() => run('docs', () => api('/admin/legal/versions', { method: 'PUT', body: changed }))}>Yes, publish</button><button className="btn sm ghost" onClick={() => setSure(false)}>Back</button></div></div>
        : <button className="btn sm mt" onClick={() => setSure(true)}>Publish the new version</button> : null}
      {msg?.at === 'docs' ? <p className="small" role="status">{msg.text}</p> : null}</Card>
    <PolicyDrafts write={can('content.write')} lawyer={can('privacy.write')} />
    <ReuseLimits write={can('config.write')} />
  </div>;
}

/** Nothing here is shown to people before a second person approves it; the drafts of parts that are OFF also need a lawyer's reading, written down for exactly this version. */
function PolicyDrafts({ write, lawyer }: { write: boolean; lawyer: boolean }) {
  const { Card, ApiErr, Pill } = KIT; const list = useApi<{ items: Draft[] }>('/admin/legal/drafts'); const [open, setOpen] = useState<string | null>(null); const [who, setWho] = useState({ lawyer: '', reference: '' }); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setMsg(''); try { await f(); setMsg(done); setOpen(null); setWho({ lawyer: '', reference: '' }); } catch (e) { setMsg(say(e)); } finally { setBusy(false); list.reload(); } };
  const go = (d: Draft, what: 'publish-request' | 'approve' | 'read-by-lawyer', done: string, more = {}) => run(() => api(`/admin/legal/policies/${d.slug}/${what}`, { method: 'POST', body: { version: d.version, ...more } }), done);
  const items = list.data?.items ?? [];
  return <Card title="Policy drafts"><p className="note">Words for the lawyer. People see a page only after a second person approves it. A changed text must be read again.</p>
    {list.error ? <ApiErr msg={list.error} off={list.off} retry={list.reload} /> : !list.data ? <p className="muted" role="status">Loading…</p> : <table><thead><tr><th>Policy</th><th>People see it</th><th>Read by a lawyer</th><th>Next step</th></tr></thead><tbody>
      {items.map(d => { const waits = d.asked?.version === d.version;
        return <tr key={d.slug}><td>{d.made ? <a href={`#/pages?edit=${d.slug}`}>{d.title}</a> : d.title}{d.version ? <div className="small muted">Version {d.version}</div> : null}</td>
          <td><Pill tone={d.published ? 'mint' : 'gray'}>{d.published ? 'Shown' : 'Hidden'}</Pill></td>
          <td>{!d.needLawyer ? <span className="muted">Not asked for here</span> : d.readNow ? <>{d.read!.lawyer}<div className="small muted">{[new Date(d.read!.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' }), d.read!.reference].filter(Boolean).join(', ')}</div></> : d.read ? `No: the text changed after version ${d.read.version}` : 'No'}</td>
          <td>{!d.made ? 'Make the draft' : d.published ? 'None' : d.needLawyer && !d.readNow ? lawyer ? <button className="btn sm" disabled={busy} aria-expanded={open === d.slug} onClick={() => setOpen(open === d.slug ? null : d.slug)}>Write down who read it</button> : 'A lawyer reads it'
            : !write ? 'Waiting for staff' : waits ? <><button className="btn sm" disabled={busy} onClick={() => go(d, 'approve', 'Published')}>Approve and publish</button><div className="small muted">Asked by {d.asked!.by}</div></>
            : <button className="btn sm" disabled={busy} onClick={() => go(d, 'publish-request', 'A second person can approve it now')}>Ask to publish</button>}</td></tr>; })}</tbody></table>}
    {items.filter(d => d.slug === open).map(d => <div className="row mt" key={d.slug} style={{ flexWrap: 'wrap' }}><input aria-label={`Lawyer who read ${d.title}`} placeholder="Name of the lawyer" maxLength={120} value={who.lawyer} onChange={e => setWho({ ...who, lawyer: e.target.value })} />
      <input aria-label="Letter or e-mail it is written in" placeholder="Letter or e-mail it is written in" className="grow" maxLength={200} value={who.reference} onChange={e => setWho({ ...who, reference: e.target.value })} />
      <button className="btn sm" disabled={busy || who.lawyer.trim().length < 3} onClick={() => go(d, 'read-by-lawyer', 'Written down', { lawyer: who.lawyer.trim(), reference: who.reference.trim() })}>Version {d.version} of {d.title} was read</button></div>)}
    {write && items.some(d => !d.made) ? <button className="btn sm mt" disabled={busy} onClick={() => run(() => api('/admin/legal/drafts', { method: 'POST', body: {} }), 'Drafts made. They stay hidden.')}>Make the missing drafts</button> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}

const paise = (s: string) => /^\d{1,8}(\.\d{1,2})?$/.test(s.trim()) ? Math.round(Number(s) * 100) : null;
/** Switch contentLicencePaid. No price is set by us: with no most set, authors can only offer free permissions. */
function ReuseLimits({ write }: { write: boolean }) {
  const { Card, ApiErr } = KIT; const d = useApi<Limits>('/admin/licence-price'); const [f, setF] = useState<{ least?: string; most?: string; reason: string }>({ reason: '' }); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const least = f.least ?? String((d.data?.leastPaise ?? 0) / 100), most = f.most ?? String((d.data?.mostPaise ?? 0) / 100); const a = paise(least), b = paise(most); const bad = a === null || b === null ? 'Write amounts in rupees, like 500 or 499.50' : b && a > b ? 'The least is above the most' : '';
  const save = async () => { setBusy(true); setMsg(''); try { await api('/admin/licence-price', { method: 'PUT', body: { leastPaise: a, mostPaise: b, reason: f.reason.trim() } }); setMsg('Saved successfully.'); setF({ reason: '' }); d.reload(); } catch (e) { setMsg(say(e)); } finally { setBusy(false); } };
  return <Card title="Price for using a post"><p className="note">What an author may ask for the permission to use a post. With 0 as the most, only free permissions are possible. {d.data?.money}</p>
    {d.error ? <ApiErr msg={d.error} off={d.off} retry={d.reload} /> : !d.data ? <p className="muted" role="status">Loading…</p> : <><div className="row" style={{ flexWrap: 'wrap' }}>
      <label>Least (₹) <input inputMode="decimal" disabled={!write} value={least} onChange={e => setF({ ...f, least: e.target.value })} /></label><label>Most (₹) <input inputMode="decimal" disabled={!write} value={most} onChange={e => setF({ ...f, most: e.target.value })} /></label>
      {write ? <><input aria-label="Reason" className="grow" placeholder="Reason" maxLength={300} value={f.reason} onChange={e => setF({ ...f, reason: e.target.value })} /><button className="btn sm" disabled={busy || !!bad || f.reason.trim().length < 5 || (a === d.data.leastPaise && b === d.data.mostPaise)} onClick={save}>Save</button></> : null}</div>
      {bad ? <p className="small" role="alert">{bad}</p> : null}
      <p className="small muted">{Object.keys(d.data.count).length ? `Agreements: ${Object.entries(d.data.count).map(([k, n]) => `${n} ${STATE[k] ?? k}`).join(', ')}` : 'No agreements yet'}</p></>}
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card>;
}
