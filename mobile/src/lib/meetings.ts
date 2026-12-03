// Official meetings (features.meetingPages, OFF): times are typed and shown in India time. No React here, so it can be tested alone.
export type Person = { userId: string; handle: string | null; name: string | null; role: 'host' | 'guest' | 'candidate'; response: 'pending' | 'accepted' | 'declined' | 'proposed'; proposedAt: number | null; attended: boolean | null; feedback?: { rating: number; notes: string; recommend: string } };
export type Item = { text: string; owner?: string | null; due?: string | null };
export type Meeting = { id: string; code: string; kind: string; title: string; agenda: string; startsAt: number; durationMin: number; mode: 'video' | 'in_person' | 'phone'; place: string;
  status: 'scheduled' | 'confirmed' | 'cancelled' | 'completed'; myRole: Person['role']; myResponse: Person['response']; recording: boolean; recordingAllowed: boolean; myRecordingConsent: boolean | null; minutes: string; actionItems: Item[]; participants: Person[] };
const MIN = 60_000, IST = 330 * MIN;

/** "25-12-2026" and "15:30" in India time → milliseconds; null when it isn't a real date and time. */
export function istTime(day: string, time: string): number | null {
  const d = /^\s*(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\s*$/.exec(day), t = /^\s*(\d{1,2}):(\d{2})\s*$/.exec(time);
  if (!d || !t || +t[1] > 23 || +t[2] > 59) return null;
  const at = Date.UTC(+d[3], +d[2] - 1, +d[1], +t[1], +t[2]), x = new Date(at);
  return x.getUTCDate() === +d[1] && x.getUTCMonth() === +d[2] - 1 ? at - IST : null;
}
export const istDay = (ms: number) => { const [y, m, d] = new Date(ms + IST).toISOString().slice(0, 10).split('-'); return `${d}-${m}-${y}`; };
export const handles = (s: string) => [...new Set(s.split(/[\s,]+/).map(x => x.replace(/^@/, '')).filter(Boolean))];
/** Only a web address opens: a place is the host's own words. */
export const link = (place: string): string | null => /^https:\/\/[^\s/]+\.[^\s]+$/i.test(place.trim()) ? place.trim() : null;
/** The same limits as the server (backend/app/routes_meetings.py). */
export const canJoin = (m: Meeting, now: number) => open(m) && m.myResponse !== 'declined' && now >= m.startsAt - 15 * MIN && now <= m.startsAt + m.durationMin * MIN;
export const open = (m: Meeting) => m.status === 'scheduled' || m.status === 'confirmed';
export const started = (m: Meeting, now: number) => m.status !== 'cancelled' && m.startsAt <= now;
export const over = (m: Meeting, now: number) => now > m.startsAt + m.durationMin * MIN;
export const soon = (at: number, now: number) => at >= now + 5 * MIN && at <= now + 365 * 1440 * MIN;
