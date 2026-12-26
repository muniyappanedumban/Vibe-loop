// Live engines: the chat, the trip and the ride. What the app has already, in the shape their pages read (g_road.js). Pure: tested in test/live27.road.test.ts.
export type Face = { name: string; hue: number; me?: boolean };
type Line = { id: string; from: string; kind: string; text?: string; plain?: string; enc?: unknown; deleted?: boolean; expiresAt?: number | null; sendAt?: number | null; sealedOnce?: boolean; failed?: string; automatic?: boolean };
type Room = { secretMode?: unknown; privateMode?: unknown; vanish?: unknown; fadeSec?: number | null; members?: { id: string; name: string; hue: number }[] };
/** A chat that is kept private, secret or that fades is not made into anything. */
export const mayLook = (c: Room): boolean => !c.secretMode && !c.privateMode && !c.vanish && !c.fadeSec;
/** The newest plain words of a chat: nothing that was taken back, that goes away, waits to be sent, or is seen once. */
export function plainLines(msgs: Line[], c: Room, me: Face, most: number): (Face & { text: string })[] {
  if (!mayLook(c)) return []; const who = new Map((c.members ?? []).map(m => [m.id, m]));
  return msgs.filter(m => m.kind === 'text' && !m.deleted && !m.expiresAt && !m.sendAt && !m.sealedOnce && !m.failed && !m.automatic).map(m => ({ m, text: String((m.enc ? m.plain : m.text) ?? '').replace(/\s+/g, ' ').trim() })).filter(x => x.text)
    .slice(-most).flatMap(({ m, text }) => { if (m.from === 'me') return [{ ...me, me: true, text }]; const p = who.get(m.from); return p ? [{ name: p.name, hue: p.hue ?? 215, text }] : []; });
}
/** The friends who are online for me now. `live` is what the live connection says; else the last time the server gave, as the friends page counts it. Nobody's time: nobody is guessed. */
export function onlineNow<F extends { id: string; name: string; hue?: number; lastSeen?: number | null }>(friends: F[], live: Record<string, { online: boolean }>, now: number): F[] {
  return friends.filter(f => f.lastSeen ? (live[f.id] ? live[f.id].online : now - f.lastSeen < 120_000) : false);
}
/** Minutes of the day (a day ends at 2 at night) as the clock says them. */
export const clockOf = (m: number): string => `${Math.floor((m % 1440) / 60)}:${String(m % 60).padStart(2, '0')}`;
/** "1080-1440" from the page: free hours in quarters of an hour, or null. */
export function hoursOf(v: unknown): { start: number; end: number } | null { const m = /^(\d{3,4})-(\d{3,4})$/.exec(String(v)); if (!m) return null; const start = +m[1], end = +m[2]; return start >= 960 && end <= 1560 && end - start >= 30 && start % 15 === 0 && end % 15 === 0 ? { start, end } : null; }
export type Step = { what: 'dinner' | 'film' | 'ride'; at: number };
/** "dinner:1140,film:1200" from the page: what fits into the common time. */
export function stepsOf(v: unknown): Step[] { return String(v).split(',').flatMap(x => { const m = /^(dinner|film|ride):(\d{3,4})$/.exec(x); return m && +m[2] >= 960 && +m[2] < 1560 ? [{ what: m[1] as Step['what'], at: +m[2] }] : []; }); }
/** The tasks of the plan with the evening's steps in front; steps that were put there before are replaced, everything else stays. */
export function withSteps(tasks: { id?: string; text: string }[], steps: Step[], word: (w: Step['what']) => string): { id?: string; text: string }[] {
  const names = (['dinner', 'film', 'ride'] as const).map(word), old = (t: string) => names.some(n => t.startsWith(n + ' ') && /^\d{1,2}:\d\d$/.test(t.slice(n.length + 1)));
  return [...steps.map(s => ({ text: `${word(s.what)} ${clockOf(s.at)}` })), ...tasks.filter(t => !old(t.text)).map(t => ({ id: t.id, text: t.text }))].slice(0, 30);
}
/** "0.412,0.633,1" from the page: where my finger is, 0 to 1. */
export function spotOf(v: unknown): { x: number; y: number; on: boolean } | null { const p = String(v).split(','); if (p.length !== 3) return null; const x = +p[0], y = +p[1]; return x >= 0 && x <= 1 && y >= 0 && y <= 1 ? { x, y, on: p[2] === '1' } : null; }
