// R72 (vibeloop4): the chat room's date chips and "Unread messages" line (features.chatDateChips, chatUnreadDivider; both OFF). Pure: test/roomMarks.test.ts.
import { date } from '../lib/locale';
export const dayKey = (at: number) => { const d = new Date(at); return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`; };
/** A chip goes above a message when it is the first shown, or its day differs from the message above it. */
export const chipAbove = (at: number, prevAt: number | undefined) => prevAt === undefined || dayKey(at) !== dayKey(prevAt);
/** The words of a chip: Today, Yesterday, or the date. */
export function dayWords(at: number, now: number, today: string, yesterday: string): string {
  if (dayKey(at) === dayKey(now)) return today; if (dayKey(at) === dayKey(now - 86_400_000)) return yesterday;
  return date(new Date(at), { day: 'numeric', month: 'short', ...(new Date(at).getFullYear() !== new Date(now).getFullYear() ? { year: 'numeric' } : {}) });
}
/** Which message the line goes above, fixed when the chat opens: the first of the last `unread` messages that someone else sent. */
export function firstUnread(msgs: { id: string; from: string }[], unread: number): string | null {
  if (!(unread > 0)) return null; const tail = msgs.slice(Math.max(0, msgs.length - unread));
  return tail.find(m => m.from !== 'me')?.id ?? null;
}
