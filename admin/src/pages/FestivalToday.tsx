/* The festival of the day in one line on the admin's first page (backend festival_more.py, switch festivalAdmin, OFF). Nothing on a quiet day, on any other day, or on another page. */
import { API_URL, useApi } from '../api';
export type Today = { on: boolean; name?: string; line?: string; accent?: string; ink?: string; pic?: string };
export function FestivalToday() {
  const d = useApi<Today>('/admin/festivals/today').data; if (!d?.on || !d.line) return null;
  return <div className="row" style={{ background: d.accent, color: d.ink, borderRadius: 14, padding: '6px 12px 6px 6px', marginBottom: 12 }}>{d.pic ? <img src={`${API_URL}/${d.pic}`} alt="" width={30} height={40} style={{ borderRadius: 10, objectFit: 'cover' }} /> : null}<b>{d.line}</b><span className="small" style={{ color: d.ink }}>{d.name}</span></div>;
}
