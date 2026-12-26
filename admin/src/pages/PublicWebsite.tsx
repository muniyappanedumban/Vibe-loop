/* Public website switches (owner 28 Nov: "entire website admin OFF"). Server: site_settings.py. Privacy, terms and account deletion always stay up. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { SECTION_NAMES } from '../publicWebsite';
import { BusinessPagesCard } from './BusinessPagesCard';
import { CalmTopics } from './ListDesks';

type Site = { enabled: boolean; message: string; sections: Record<string, boolean>; sectionKeys: string[]; history: { at: number; by: string; enabled: boolean }[] };
export function PublicWebsite() {
  const { Card, Pill, Toggle } = KIT;
  const [s, setS] = useState<Site | null>(null); const [note, setNote] = useState(''); const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [sure, setSure] = useState(false);
  const took = (r: Site) => { setS(r); setNote(r.message); setErr(null); };
  const load = useCallback(() => { api<Site>('/admin/site/settings').then(took).catch(e => setErr((e as Error).message)); }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<Site>, ok: string) => { setBusy(true); setMsg(null); try { took(await f()); setMsg(ok); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); setSure(false); } };
  const put = (body: object, ok = 'Saved successfully.') => run(() => api<Site>('/admin/site/settings', { method: 'PUT', body }), ok);
  if (err) return <Card title="Public website"><p className="small">{err}</p><button className="btn sm" onClick={load}>Try again</button></Card>;
  if (!s) return <p className="loading">Loading…</p>;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Public website" extra={<Pill tone={s.enabled ? 'mint' : 'red'}>{s.enabled ? 'On' : 'Off'}</Pill>}>
      <p className="muted small">Off: every page shows only the notice below. Privacy, terms and account deletion always stay up. A change can take 30 seconds to show.</p>
      <textarea aria-label="Notice while the website is off" maxLength={300} rows={2} value={note} onChange={e => setNote(e.target.value)} />
      <div className="row"><button className="btn sm" disabled={busy || !note.trim() || note.trim() === s.message} onClick={() => put({ message: note.trim() })}>Save notice</button>
        {s.enabled ? (sure ? <><button className="btn sm danger" disabled={busy} onClick={() => put({ enabled: false }, 'The website is off')}>Yes, turn the whole website off</button><button className="btn sm ghost" onClick={() => setSure(false)}>Keep it on</button></>
          : <button className="btn sm danger" onClick={() => setSure(true)}>Turn the website off</button>) : <button className="btn sm prism" disabled={busy} onClick={() => put({ enabled: true }, 'The website is on')}>Turn the website on</button>}</div>
    </Card>
    <Card title="Sections"><table className="tbl"><tbody>{s.sectionKeys.map(k => <tr key={k}><td>{SECTION_NAMES[k] ?? k}</td>
      <td><Toggle label={SECTION_NAMES[k] ?? k} on={s.sections[k]} disabled={busy} onClick={() => put({ sections: { [k]: !s.sections[k] } })} /></td></tr>)}</tbody></table></Card>
    <BusinessPagesCard />
    <CalmTopics />
    <Card title="Earlier versions">{s.history.length ? <><p className="small">Last changed by {s.history[0].by}, {new Date(s.history[0].at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}.</p>
      <button className="btn sm" disabled={busy} onClick={() => run(() => api<Site>('/admin/site/rollback', { method: 'POST' }), 'The version before is back')}>Undo the last change</button></> : <p className="muted small">No changes yet.</p>}</Card>
  </div>;
}
