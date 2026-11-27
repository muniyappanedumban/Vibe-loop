/* EM-03 Blueprint: server-driven screens. Draft a layout (JSON of allowlisted components), validate, save as a new
   version, preview for a user at a time, publish now / scheduled / to a % or named users (a different staff member
   must publish), restore an old version, archive. API: /admin/blueprint (routes_blueprint.py). Switch: features.blueprint. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Layout = { id: string; screen: string; platform: 'hush' | 'glow'; version: number; status: string; spec: unknown; note: string;
  rolloutPct: number; rolloutUsers: string[]; publishAt: number | null; createdBy: string; publishedBy: string | null; at: number };
const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const SAMPLE = JSON.stringify({ sections: [
  { id: 'hello', component: 'banner', props: { title: 'Welcome', tone: 'brand', action: { type: 'navigate', screen: 'Explore' } } },
  { id: 'feed', component: 'feed', props: { source: 'forYou', pageSize: 20 } }] }, null, 2);

export function Blueprint() {
  const { Card, Pill } = KIT;
  const [screen, setScreen] = useState('Home'); const [platform, setPlatform] = useState<'hush' | 'glow'>('glow');
  const okScreen = /^[A-Z][A-Za-z0-9]{1,40}$/.test(screen);
  const rows = useApi<Layout[]>(okScreen ? `/admin/blueprint?screen=${screen}&platform=${platform}` : null);
  const [spec, setSpec] = useState(SAMPLE); const [note, setNote] = useState('');
  const [pub, setPub] = useState({ pct: '100', users: '', at: '' });
  const [prev, setPrev] = useState({ userId: '', at: '' });
  const [msg, setMsg] = useState<string | null>(null);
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
        <p className="small">Components: header, banner, card, buttons, feed, carousel, empty, loading, error, spacer, divider. Buttons can only open an app screen or an https link.</p>
        <div className="row">
          <button className="btn sm ghost" disabled={!okScreen} onClick={() => go(async () => { await api('/admin/blueprint/validate', { method: 'POST', body: body() }); return 'Layout is valid'; })}>Check</button>
          <button className="btn sm prism" disabled={!okScreen} onClick={() => go(async () => `Saved draft v${(await api<Layout>('/admin/blueprint', { method: 'POST', body: body() })).version}. Another staff member publishes it.`)}>Save draft</button>
        </div>
      </Card>
      <Card title="Preview for a person">
        <div className="row">
          <input placeholder="User id" value={prev.userId} onChange={e => setPrev({ ...prev, userId: e.target.value.trim() })} />
          <input type="datetime-local" aria-label="At time" value={prev.at} onChange={e => setPrev({ ...prev, at: e.target.value })} />
          <button className="btn sm ghost" disabled={!okScreen || !prev.userId} onClick={() => go(async () => {
            const at = prev.at ? `&at=${new Date(prev.at).getTime()}` : '';
            const r = await api<{ layout: Layout | null }>(`/admin/blueprint/preview?screen=${screen}&platform=${platform}&userId=${encodeURIComponent(prev.userId)}${at}`);
            return r.layout ? `They would see v${r.layout.version}` : 'They would see the built-in screen (nothing published applies)';
          })}>Preview</button>
        </div>
      </Card>
      <Card title="Versions">
        <div className="row small">
          <label>Rollout % <input type="number" min={0} max={100} value={pub.pct} onChange={e => setPub({ ...pub, pct: e.target.value })} style={{ width: 70 }} /></label>
          <input placeholder="Also these user ids (comma-separated)" value={pub.users} onChange={e => setPub({ ...pub, users: e.target.value })} />
          <label>Publish at <input type="datetime-local" value={pub.at} onChange={e => setPub({ ...pub, at: e.target.value })} /></label>
        </div>
        <table><thead><tr><th>v</th><th>Status</th><th>Rollout</th><th>Publish at (IST)</th><th>Note</th><th></th></tr></thead><tbody>
          {(rows.data ?? []).map(x => (
            <tr key={x.id}>
              <td>{x.version}</td><td><Pill tone={tone(x.status)}>{x.status}</Pill></td>
              <td>{x.rolloutPct}%{x.rolloutUsers.length ? ` + ${x.rolloutUsers.length} people` : ''}</td><td>{when(x.publishAt)}</td><td>{x.note}</td>
              <td className="row">
                {['draft', 'scheduled'].includes(x.status) ? <button className="btn sm prism" onClick={() => go(async () => {
                  const r = await api<Layout>(`/admin/blueprint/${x.id}/publish`, { method: 'POST', body: { rolloutPct: Number(pub.pct), rolloutUsers: pub.users.split(',').map(s => s.trim()).filter(Boolean),
                    publishAt: pub.at ? new Date(pub.at).getTime() : null } });
                  return `v${r.version} is ${r.status}`;
                })}>Publish</button> : null}
                <button className="btn sm ghost" onClick={() => setSpec(JSON.stringify(x.spec, null, 2))}>Load</button>
                <button className="btn sm ghost" onClick={() => go(async () => `Restored as draft v${(await api<Layout>(`/admin/blueprint/${x.id}/restore`, { method: 'POST' })).version}`)}>Restore</button>
                {x.status !== 'archived' ? <button className="btn sm ghost" onClick={() => go(async () => { await api(`/admin/blueprint/${x.id}/archive`, { method: 'POST' }); return `v${x.version} archived`; })}>Archive</button> : null}
              </td>
            </tr>))}
          {rows.data && !rows.data.length ? <tr><td colSpan={6} className="small">No versions yet — the app shows its built-in screen.</td></tr> : null}
        </tbody></table>
      </Card>
    </div>
  );
}
