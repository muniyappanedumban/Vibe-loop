/* C/8: one quiet line under the campaign dates. It never changes or blocks them. */
import { api } from './api';
import { useLoad } from './ui';
import { holidaysBetween, holidaysOn, holidayText, type Holiday } from './holidayModel';

export function HolidayNote({ start, end, days }: { start: string; end?: string; days?: number }) {
  const q = useLoad(async () => { const c = await api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null);
    return holidaysOn(c?.features) ? api<{ items: Holiday[] }>('/holidays').then(r => r.items).catch(() => []) : []; }, []);
  const text = holidayText(holidaysBetween(q.data ?? [], start, end, days));
  return text ? <p className="muted small" role="status">{text}</p> : null;
}
