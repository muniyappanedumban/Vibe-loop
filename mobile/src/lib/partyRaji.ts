// RAJI on the party page: short answers made on this phone from what is on the page. Nothing is sent anywhere and the party chat is not kept.
import { clock } from './partyClock';
import { count } from './plural';
export type Say = { id: string; userId: string; name: string; text: string; re?: { name: string; text: string } | null; at: number };

export function aboutVideo(v: { title?: string; next?: unknown[] }, pos: number, people: number): string {
  return [`You are watching “${v.title || 'a video'}”, ${clock(pos)} in.`, people > 1 ? `${people} people are in this party.` : 'You are the only one here so far.', v.next?.length ? `${v.next.length} more in Up next.` : ''].filter(Boolean).join(' ');
}
export function chatSoFar(says: Say[], me: string | null): string {
  if (!says.length) return 'Nobody has written anything yet.';
  const who = [...new Map(says.map(s => [s.userId, s.userId === me ? 'you' : s.name])).values()]; const ask = says.filter(s => s.text.includes('?') && s.userId !== me).slice(-2); const last = says[says.length - 1];
  const n = count(says.length, 'message', 'messages');
  return [`${n}, from ${who.slice(0, 4).join(', ')}${who.length > 4 ? ` and ${who.length - 4} more` : ''}.`, ...ask.map(s => `${s.name} asked: “${s.text}”`), ask[ask.length - 1] === last ? '' : `The last one, from ${last.userId === me ? 'you' : last.name}: “${last.text}”`].filter(Boolean).join(' ');
}
