// Small rules the screens share, without React, so each has a test.
/** One timer at a time: a new one replaces the one still running. */
export function oneTimer() {
  let t: ReturnType<typeof setTimeout> | undefined;
  return (f: () => void, ms: number) => { clearTimeout(t); t = setTimeout(f, ms); };
}
/** One clip in the feed has sound at a time. */
export function oneVoice() {
  let owner: symbol | null = null; let wants = false; const subs = new Set<() => void>(); const tell = () => subs.forEach(f => f());
  return {
    muted: (me: symbol) => owner !== me,
    set: (me: symbol, sound: boolean) => { owner = sound ? me : owner === me ? null : owner; wants = sound; tell(); },
    /** The person's last tap: sound on or off (vidFeedSound: the next card that plays follows it). */
    wants: () => wants, take: (me: symbol) => { if (owner !== me) { owner = me; tell(); } },
    silence: () => { owner = null; tell(); },
    join: (me: symbol, f: () => void) => { subs.add(f); return () => { subs.delete(f); if (owner === me) owner = null; }; },
  };
}
/** The person a notice offers to follow back: only for a new follower you don't follow and haven't asked yet. */
export const followBackId = (n: { kind?: string; params?: any }, following: string[], requested: string[]): string | null => {
  const id = n.kind === 'follow' ? n.params?.id : null;
  return id && !following.includes(id) && !requested.includes(id) ? id : null;
};
/** A place is a name: a position written as numbers (as the server's serial.COORDS) counts as no name. */
export const areaName = (s?: string | null) => (s && !/-?\d{1,3}\.\d+\s*,\s*-?\d{1,3}\.\d+/.test(s) ? s.trim() : '');
/** What a box shows after a reload: what the person typed stays; untouched text follows the server. `was`: what the server last gave. */
export const keepTyped = (now: string, was: string | undefined, next: string) => (was === undefined || now === was ? next : now);
