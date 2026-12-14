// A video that can't load: after posting, the server makes the edited video and the post then shows another file; the address the phone has may be the old one.
// Asks for the post once per address and puts the new video in the feed's copy. Nothing changes when the address is the same or the post is gone.
type V = { id: string; mediaUrl?: string | null };
const asked = new Set<string>();
export const _forget = () => asked.clear();
/** The same post with the video the server shows now; null when there is nothing new. */
export function withVideo<P extends V>(p: P, now: V | null | undefined): P | null {
  if (!now || now.id !== p.id || !now.mediaUrl || now.mediaUrl === p.mediaUrl) return null;
  const n = now as any; return { ...p, mediaUrl: n.mediaUrl, media: n.media, edit: n.edit, durationSec: n.durationSec ?? (p as any).durationSec };
}
export async function freshVideo<P extends V>(p: P, get: (id: string) => Promise<V>, put: (f: (l: P[]) => P[]) => void): Promise<boolean> {
  const key = `${p.id} ${p.mediaUrl}`; if (asked.has(key)) return false; asked.add(key);
  let now: V; try { now = await get(p.id); } catch { asked.delete(key); return false; }
  if (!withVideo(p, now)) return false;
  put(l => l.map(x => (x.id === p.id ? withVideo(x, now) ?? x : x))); return true;
}
