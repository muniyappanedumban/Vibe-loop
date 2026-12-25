// UX gap 17 (features.publishFinalCheck, OFF): what the last look before posting warns about. Pure, so node:test covers it.
// These are warnings shown before the one Post button; the composer's own checks (and the server's) still decide.
export type CheckIn = { mode: 'post' | 'thought' | 'story'; text: string; media: number; link?: string; linkOn?: boolean; schedAt?: number | null; now: number };
export type Warn = 'empty' | 'no_media' | 'bad_link' | 'too_soon';

/** A website a post may carry: https, a host with a dot, no spaces. */
export const linkLooksRight = (u: string): boolean => /^https:\/\/[^\s/?#]+\.[^\s/?#]{2,}(?:[/?#]\S*)?$/i.test(u.trim());

export function publishWarnings(c: CheckIn): Warn[] {
  const out: Warn[] = []; const words = c.text.trim().length > 0;
  if (!words && !c.media) out.push('empty');
  else if (c.mode === 'post' && !c.media) out.push('no_media');      // goes out as words only
  if (c.linkOn && (c.link ?? '').trim() && !linkLooksRight(c.link!)) out.push('bad_link');
  if (c.mode !== 'story' && c.schedAt != null && c.schedAt < c.now + 60_000) out.push('too_soon');
  return out;
}
/** Warnings that stop the button (the composer would refuse them anyway); the rest only inform. */
export const blocks = (w: Warn[]) => w.includes('empty') || w.includes('too_soon') || w.includes('bad_link');
