/* UX 52: the files being made in the background, in one small list at the bottom of every admin page: "Being made", "Ready to download",
   "Try again". A file is kept an hour and only its maker can download it (admin_exports.py). Start one with exportLater(path, name). */
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, downloadCsv } from '../api';
import { Icon } from '../icons';
import { EXPORT_EVENT, anyWorking, exportLine, type ExportJob } from '../exportJobs';

/** Make an admin file in the background. The list at the bottom opens and says when it is ready. */
export async function exportLater(path: string, name: string): Promise<void> {
  await api('/admin/exports', { method: 'POST', body: { path, name } }); dispatchEvent(new Event(EXPORT_EVENT));
}

export function ExportTray() {
  const [jobs, setJobs] = useState<ExportJob[] | null>(null); const [open, setOpen] = useState(() => !matchMedia('(max-width: 640px)').matches); const [msg, setMsg] = useState('');
  const load = useCallback(() => api<ExportJob[]>('/admin/exports').then(setJobs, () => {}), []);
  useEffect(() => { void load(); const f = () => { setOpen(true); void load(); }; addEventListener(EXPORT_EVENT, f); return () => removeEventListener(EXPORT_EVENT, f); }, [load]);
  useEffect(() => { if (!anyWorking(jobs)) return; const t = setInterval(() => { if (!document.hidden) void load(); }, 3000); return () => clearInterval(t); }, [jobs, load]);
  /* The page gets room at its foot as high as this list, so its last buttons can always be scrolled above it. */
  const box = useRef<HTMLElement>(null), there = !!jobs?.length;
  useEffect(() => { const el = box.current, root = document.documentElement.style; if (!el) return; const o = new ResizeObserver(() => root.setProperty('--tray', `${el.offsetHeight}px`)); o.observe(el); return () => { o.disconnect(); root.removeProperty('--tray'); }; }, [there]);
  if (!jobs?.length) return null;
  const now = Date.now();
  const act = async (f: () => Promise<unknown>) => { setMsg(''); try { await f(); } catch (e) { setMsg((e as Error).message); } finally { void load(); } };
  return <aside ref={box} className="exporttray" aria-label="Files being made">
    <button className="exporttray__h" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="uploads" size={14} />Files ({jobs.length}){anyWorking(jobs) ? ' · being made' : ''}</button>
    {open ? <ul>{jobs.map(j => <li key={j.id} className={'exp ' + j.status}><div className="grow"><b>{j.name}</b><small role="status">{exportLine(j, now)}</small></div>
      {j.status === 'ready' ? <button className="btn sm prism" onClick={() => void act(() => downloadCsv(`/admin/exports/${j.id}/file`, j.name))}>Download</button> : null}
      {j.status === 'failed' && j.direct ? <button className="btn sm" onClick={() => void act(() => downloadCsv(j.path, j.name))}>Download now</button> : null}
      {j.status === 'failed' ? <button className="btn sm ghost" onClick={() => void act(async () => { await api(`/admin/exports/${j.id}`, { method: 'DELETE' }); await exportLater(j.path, j.name); })}>Try again</button> : null}
      {j.status !== 'working' ? <button className="iconbtn sm" aria-label={`Remove ${j.name}`} onClick={() => void act(() => api(`/admin/exports/${j.id}`, { method: 'DELETE' }))}><Icon name="x" size={12} /></button> : null}</li>)}</ul> : null}
    {msg ? <p className="small" role="alert">{msg}</p> : null}
  </aside>;
}
