/* The festival of the day in one line on the admin's first page (backend festival_more.py, switch festivalAdmin, OFF). Nothing on a quiet day or on any other day. Its accent also colours the frame of the other pages (festivalDress.ts); the button beside the line turns that off for this staff person. */
import { useSyncExternalStore } from 'react';
import { API_URL, getUser, useApi } from '../api';
import { festOff, onFestOff, setFestOff } from '../festivalDress';
export type Today = { on: boolean; name?: string; line?: string; accent?: string; ink?: string; pic?: string; endAt?: number };
export const useFestOff = () => useSyncExternalStore(onFestOff, () => festOff(getUser()?.id));
export function FestivalToday() {
  const d = useApi<Today>('/admin/festivals/today').data, off = useFestOff(); if (!d?.on || !d.line) return null;
  return <div className="row wrap" style={{ gap: 8, marginBottom: 12 }}><div className="row" style={{ flex: 1, minWidth: 220, background: d.accent, color: d.ink, borderRadius: 14, padding: '6px 12px 6px 6px' }}>{d.pic ? <img src={`${API_URL}/${d.pic}`} alt="" width={30} height={40} style={{ borderRadius: 10, objectFit: 'cover' }} /> : null}<b>{d.line}</b><span className="small" style={{ color: d.ink }}>{d.name}</span></div>
    <button type="button" className="btn sm ghost" onClick={() => setFestOff(getUser()?.id, !off)}>{off ? 'Use the festival’s colour for me' : 'Keep the usual colours for me'}</button></div>;
}
