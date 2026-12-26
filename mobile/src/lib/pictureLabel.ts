// M23: what a screen reader says for the picture area of a post (one button, so this replaces everything drawn inside it).
// The author's own descriptions (media[].alt, when the server sends them) come first; words placed on the picture are said when the card draws them
// (not on swipe posts, videos or duets; place tags depend on a switch and the place is shown anyway).
// The caption is not repeated here: it is read as its own text under the picture.
import { factOf, wordsFor, type PicFact } from './pictureFacts';
type P = { by: string; text?: string; kind: string; mediaKind?: string | null; mediaUrl?: string | null; media?: { kind: string; url?: string | null; alt?: string | null }[] | null; canvas?: any; /** what is measured in a photo without words (pictureWords, OFF) */ pictures?: Record<string, PicFact> | null };
const clean = (s: unknown) => (typeof s === 'string' ? s.trim() : '');
export function pictureLabel(p: P, name: string): string {
  const items = p.media ?? []; const video = items.length ? items.every(m => m.kind === 'video') : p.mediaKind === 'video' || p.kind === 'motion';
  const mixed = items.some(m => m.kind === 'video') && !video;
  const what = items.length > 1 ? `${items.length} ${mixed ? 'photos and videos' : video ? 'videos' : 'photos'}` : video ? 'Video' : 'Photo';
  const who = p.by === 'me' ? `${what} by you` : clean(name) ? `${what} by ${clean(name)}` : what;
  const alts = (items.length ? items : video ? [] : [{ kind: 'image', url: p.mediaUrl, alt: '' }]).map((m, i) => { const a = clean(m.alt) || (m.kind === 'video' ? '' : wordsFor(factOf(p, m.url))); return a ? (items.length > 1 ? `${i + 1}: ${a}` : a) : ''; }).filter(Boolean);
  const words = [...(items.length < 2 && p.mediaKind !== 'video' && Array.isArray(p.canvas?.stickers) ? p.canvas.stickers.filter((s: any) => s?.kind === 'text' && s.tag == null && !s.photo).map((s: any) => clean(s.value)) : []), clean(p.canvas?.caption?.text)].filter(Boolean);
  return [who, ...alts, words.length ? `Words on it: ${words.join(', ')}` : ''].filter(Boolean).join('. ');
}
