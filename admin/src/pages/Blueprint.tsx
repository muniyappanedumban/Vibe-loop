/* EM-03 Blueprint: server-driven screens. Draft a layout (JSON of allowlisted components), validate, save as a new
   version, preview for a user at a time, publish now / scheduled / to a % or named users (a different staff member
   must publish), restore an old version, archive, phone preview, last-known-good + emergency rollback, internal testers,
   export/import between environments. API: /admin/blueprint (routes_blueprint.py). Switch: features.blueprint. */
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { istToMs } from '../schedules';
import { api, useApi } from '../api';

type Layout = { id: string; screen: string; platform: 'hush' | 'glow'; version: number; status: string; spec: unknown; note: string;
  rolloutPct: number; rolloutUsers: string[]; publishAt: number | null; createdBy: string; publishedBy: string | null; at: number };
const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const SAMPLE = JSON.stringify({ sections: [
  { id: 'hello', component: 'banner', props: { title: 'Welcome', tone: 'brand', action: { type: 'navigate', screen: 'Explore' } } },
  { id: 'feed', component: 'feed', props: { source: 'forYou', pageSize: 20 } }] }, null, 2);

type Section = { id: string; component: string; props?: Record<string, unknown>; visible?: boolean };
/** EM-03-020 visual preview: a phone-sized outline of the draft, one block per section in order, before saving.
 *  It shows structure and text only (no images or remote data are loaded here). */
function PhonePreview({ spec, platform }: { spec: string; platform: 'hush' | 'glow' }) {
  let doc: { sections?: Section[]; title?: string; theme?: { background?: string } } = {};
  try { doc = JSON.parse(spec); } catch { return <p className="small">Fix the JSON to see the preview.</p>; }
  const bg = /^#[0-9A-Fa-f]{6}$/.test(doc.theme?.background ?? '') ? doc.theme!.background! : platform === 'hush' ? '#F2F7F7' : '#FFFFFF';
  const label = (x: Section) => { const p = x.props ?? {}; const t = p.title ?? p.body ?? p.text ?? p.label ?? p.source ?? p.handle ?? p.topic ?? '';
    return typeof t === 'string' ? t.slice(0, 60) : ''; };
  return (
    <div aria-label="Phone preview" style={{ width: 240, minHeight: 420, border: '8px solid #222', borderRadius: 28, padding: 10, background: bg, overflow: 'hidden' }}>
      {doc.title ? <div style={{ fontWeight: 700, marginBottom: 8 }}>{doc.title}</div> : null}
      {(doc.sections ?? []).map(x => (
        <div key={x.id} style={{ opacity: x.visible === false ? 0.35 : 1, border: '1px dashed #999', borderRadius: 8, padding: 6, marginBottom: 6, fontSize: 12 }}>
          <b>{x.component}</b>{x.visible === false ? ' (hidden)' : ''}<div>{label(x)}</div>
        </div>))}
    </div>
  );
}

export function Blueprint() {
  const { Card, Pill } = KIT;
  const [screen, setScreen] = useState('Home'); const [platform, setPlatform] = useState<'hush' | 'glow'>('glow');
  const okScreen = /^[A-Z][A-Za-z0-9]{1,40}$/.test(screen);
  const rows = useApi<Layout[]>(okScreen ? `/admin/blueprint?screen=${screen}&platform=${platform}` : null);
  const [spec, setSpec] = useState(SAMPLE); const [note, setNote] = useState('');
  const [pub, setPub] = useState({ pct: '100', users: '', at: '' });
  const [prev, setPrev] = useState({ userId: '', at: '' });
  const [msg, setMsg] = useState<string | null>(null);
  const testers = useApi<{ users: string[] }>('/admin/blueprint/testers');
  const [testerText, setTesterText] = useState<string | null>(null); const [reason, setReason] = useState(''); const [importText, setImportText] = useState('');
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); rows.reload(); } catch (e) { setMsg((e as Error).message); } };
  const parsed = () => { try { return JSON.parse(spec); } catch { throw new Error('The layout is not valid JSON'); } };
  const body = () => ({ screen, platform, spec: parsed(), note });
  const tone = (s: string) => (s === 'published' ? 'green' : s === 'scheduled' ? 'violet' : s === 'archived' ? 'gray' : 'amber');
  return (
    <div className="grid">
      <Card title="Screen">
        <div className="row">
          <input aria-label="Screen name" value={screen} onChange={e => setScreen(e.target.value.trim())} placeholder="Screen (e.g. Home)" />
          <select aria-label="Side" value={platform} onChange={e => setPlatform(e.target.value as 'hush' | 'glow')}><option value="glow">Glow</option><option value="hush">Hush</option></select>
        </div>
        {!okScreen ? <p className="small">Screen names start with a capital letter (letters and digits only).</p> : null}
      </Card>
      <Card title="New version">
        {msg ? <p className="small" role="status">{msg}</p> : null}
        <textarea aria-label="Layout JSON" rows={14} spellCheck={false} style={{ fontFamily: 'monospace' }} value={spec} onChange={e => setSpec(e.target.value)} />
        <input placeholder="What changed (optional)" maxLength={200} value={note} onChange={e => setNote(e.target.value)} />
        <p className="small">Components: text, image, video, audio, header, banner, card, buttons, iconButton, fab, profileCard, contentCard, storyCard, reelCard, adCard / businessCard / jobCard (Glow only), feed, carousel, grid, list, searchBar, filters, tabs, footer, bottomSheet, dialog, toast, badge, progress, leadForm, expandable, helpWidget, empty, loading, skeleton, error, offline, spacer, divider. Screen keys: title, description, theme, access, errors, minAppVersion. Buttons only open an app screen or an https link.</p>
        <PhonePreview spec={spec} platform={platform} />
        <div className="row">
          <button className="btn sm ghost" disabled={!okScreen} onClick={() => go(async () => { await api('/admin/blueprint/validate', { method: 'POST', body: body() }); return 'Layout is valid'; })}>Check</button>
          <button className="btn sm prism" disabled={!okScreen} onClick={() => go(async () => `Saved draft v${(await api<Layout>('/admin/blueprint', { method: 'POST', body: body() })).version}. Another staff member publishes it.`)}>Save draft</button>
        </div>
      </Card>
      <Card title="Preview for a person">
        <div className="row">
          <input placeholder="User id" value={prev.userId} onChange={e => setPrev({ ...prev, userId: e.target.value.trim() })} />
          <input type="datetime-local" aria-label="At time (India)" value={prev.at} onChange={e => setPrev({ ...prev, at: e.target.value })} />
          <button className="btn sm ghost" disabled={!okScreen || !prev.userId} onClick={() => go(async () => {
            const at = prev.at ? `&at=${istToMs(prev.at)}` : '';
            const r = await api<{ layout: Layout | null }>(`/admin/blueprint/preview?screen=${screen}&platform=${platform}&userId=${encodeURIComponent(prev.userId)}${at}`);
            return r.layout ? `They would see v${r.layout.version}` : 'They would see the built-in screen (nothing published applies)';
          })}>Preview</button>
        </div>
      </Card>
      <Card title="Versions">
        <div className="row small">
          <label>Rollout % <input type="number" min={0} max={100} value={pub.pct} onChange={e => setPub({ ...pub, pct: e.target.value })} style={{ width: 70 }} /></label>
          <input placeholder="Also these user ids (comma-separated)" value={pub.users} onChange={e => setPub({ ...pub, users: e.target.value })} />
          <label>Publish at (India time) <input type="datetime-local" value={pub.at} onChange={e => setPub({ ...pub, at: e.target.value })} /></label>
        </div>
        <table><thead><tr><th>v</th><th>Status</th><th>Rollout</th><th>Publish at (IST)</th><th>Note</th><th></th></tr></thead><tbody>
          {(rows.data ?? []).map(x => (
            <tr key={x.id}>
              <td>{x.version}</td><td><Pill tone={tone(x.status)}>{x.status}</Pill></td>
              <td>{x.rolloutPct}%{x.rolloutUsers.length ? ` + ${x.rolloutUsers.length} people` : ''}</td><td>{when(x.publishAt)}</td><td>{x.note}</td>
              <td className="row">
                {['draft', 'scheduled'].includes(x.status) ? <button className="btn sm prism" onClick={() => go(async () => {
                  const r = await api<Layout>(`/admin/blueprint/${x.id}/publish`, { method: 'POST', body: { rolloutPct: Number(pub.pct), testers: pub.users === '@testers', rolloutUsers: pub.users === '@testers' ? [] : pub.users.split(',').map(s => s.trim()).filter(Boolean),
                    publishAt: istToMs(pub.at) } });
                  return `v${r.version} is ${r.status}`;
                })}>Publish</button> : null}
                <button className="btn sm ghost" onClick={() => setSpec(JSON.stringify(x.spec, null, 2))}>Load</button>
                <button className="btn sm ghost" onClick={() => go(async () => `Restored as draft v${(await api<Layout>(`/admin/blueprint/${x.id}/restore`, { method: 'POST' })).version}`)}>Restore</button>
                {x.status === 'published' && !x.note.startsWith('lkg') ? <button className="btn sm ghost" onClick={() => go(async () => { await api(`/admin/blueprint/${x.id}/mark-good`, { method: 'POST' }); return `v${x.version} is now last-known-good`; })}>Mark good</button> : null}
                {x.note.startsWith('lkg') ? <Pill tone="green">last-known-good</Pill> : null}
                {x.status !== 'archived' ? <button className="btn sm ghost" onClick={() => go(async () => { await api(`/admin/blueprint/${x.id}/archive`, { method: 'POST' }); return `v${x.version} archived`; })}>Archive</button> : null}
              </td>
            </tr>))}
          {rows.data && !rows.data.length ? <tr><td colSpan={6} className="small">No versions yet — the app shows its built-in screen.</td></tr> : null}
        </tbody></table>
      </Card>
      <Card title="Emergency rollback">
        <p className="small">Goes back at once to the last-known-good version (or the previous one), for everyone. One person can do this; the reason is audited.</p>
        <div className="row">
          <input placeholder="Reason (at least 5 characters)" maxLength={200} value={reason} onChange={e => setReason(e.target.value)} />
          <button className="btn sm danger" disabled={!okScreen || reason.trim().length < 5} onClick={() => go(async () => {
            if (!await sure(`Roll ${screen} (${platform}) back now for everyone?`)) return 'Cancelled';
            const r = await api<{ archived: number[]; lastKnownGood: number | null; liveForEveryoneNow: number | null }>(`/admin/blueprint/rollback?screen=${screen}&platform=${platform}&reason=${encodeURIComponent(reason.trim())}`, { method: 'POST' });
            setReason(''); return `Archived v${r.archived.join(', v') || '—'}; everyone now sees ${r.liveForEveryoneNow ? `v${r.liveForEveryoneNow}` : 'the built-in screen'}`;
          })}>Roll back now</button>
        </div>
      </Card>
      <Card title="Internal testers">
        <p className="small">Publish with Rollout 0% and “testers” to show a version only to these accounts.</p>
        <textarea aria-label="Tester user ids" rows={3} value={testerText ?? (testers.data?.users ?? []).join(', ')} onChange={e => setTesterText(e.target.value)} />
        <div className="row">
          <button className="btn sm ghost" onClick={() => go(async () => { const r = await api<{ users: string[] }>('/admin/blueprint/testers', { method: 'PUT', body: { users: (testerText ?? '').split(',').map(s => s.trim()).filter(Boolean) } }); setTesterText(null); testers.reload(); return `${r.users.length} testers saved`; })}>Save testers</button>
          <label className="small"><input type="checkbox" checked={pub.users === '@testers'} onChange={e => setPub({ ...pub, users: e.target.checked ? '@testers' : '' })} /> Next publish goes to testers</label>
        </div>
      </Card>
      <Card title="Move between environments">
        <p className="small">Export here, import on staging or production. The import becomes a new draft: it is checked again and another staff member publishes it.</p>
        <div className="row">
          <button className="btn sm ghost" disabled={!okScreen} onClick={() => go(async () => { const r = await api<unknown>(`/admin/blueprint/export?screen=${screen}&platform=${platform}`); setImportText(JSON.stringify(r, null, 2)); return 'Exported — copy the text below'; })}>Export</button>
          <button className="btn sm prism" disabled={!importText.trim()} onClick={() => go(async () => { let doc: unknown; try { doc = JSON.parse(importText); } catch { throw new Error('Not valid export text'); } return `Imported as draft v${(await api<Layout>('/admin/blueprint/import', { method: 'POST', body: doc })).version}`; })}>Import</button>
        </div>
        <textarea aria-label="Export or import text" rows={6} spellCheck={false} style={{ fontFamily: 'monospace' }} value={importText} onChange={e => setImportText(e.target.value)} />
      </Card>
    </div>
  );
}
