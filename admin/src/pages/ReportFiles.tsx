/** Save the reports of the open page as CSV, Excel or PDF (backend report_files.py, switch reportFiles, OFF). One button in the header for every page:
 *  it offers the reports the page has loaded, with the filters chosen there. While the switch is off, or no report is open, nothing is shown. */
import { useEffect, useState } from 'react';
import { downloadCsv, useApi, useShownPaths } from '../api';
import { reportsOf, type Report } from '../reportsOf';

const KINDS = [['csv', 'CSV'], ['xlsx', 'Excel'], ['pdf', 'PDF']] as const;
export function ReportFiles() {
  const paths = useShownPaths(); const all = useApi<{ on: boolean; reports: Report[] }>('/admin/export/reports'); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState(''); const [open, setOpen] = useState(false);
  const here = all.data?.on ? reportsOf(paths, all.data.reports) : []; const none = !here.length;
  useEffect(() => { if (none) { setOpen(false); setMsg(''); } }, [none]);
  if (none) return null;
  const save = async (r: Report & { q: string }, fmt: string) => {
    setBusy(r.name + fmt); setMsg('');
    try { const was = await downloadCsv(`/admin/export/reports/${r.name}?${r.q ? r.q + '&' : ''}fmt=${fmt}`, `${r.name}.${fmt}`); setMsg(was === 'later' ? `${r.title}: still being made. It will be under Files at the bottom.` : `${r.title}: saved.`); } catch (e) { setMsg((e as Error).message); } finally { setBusy(''); }
  };
  return <div className="repfiles" onKeyDown={e => { if (e.key === 'Escape') setOpen(false); }}>
    <button className="btn sm ghost" aria-expanded={open} aria-controls="repfiles" onClick={() => setOpen(o => !o)}>Save as file</button>
    {open ? <div id="repfiles" className="card repfiles-list" role="group" aria-label="Reports of this page">
      {here.map(r => <div key={r.name} className="row"><span className="grow">{r.title}</span>{KINDS.map(([k, n]) => <button key={k} className="btn sm ghost" disabled={!!busy} aria-label={`${r.title}, ${n}`} onClick={() => void save(r, k)}>{busy === r.name + k ? 'Making…' : n}</button>)}</div>)}
      <p className="small muted" role="status">{msg || 'With the filters chosen on this page. Each file is written in the action log.'}</p></div> : null}
  </div>;
}
