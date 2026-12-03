// M23: what a screen reader says for the picture area of a post (one button, so this replaces everything drawn inside it).
// The author's own descriptions (media[].alt, when the server sends them) come first; words placed on the picture are said when the card draws them
// (not on swipe posts, videos or duets; place tags depend on a switch and the place is shown anyway).
// The caption is not repeated here: it is read as its own text under the picture.
type P = { by: string; text?: string; kind: string; mediaKind?: string | null; media?: { kind: string; alt?: string | null }[] | null; canvas?: any };
const clean = (s: unknown) => (typeof s === 'string' ? s.trim() : '');
export function pictureLabel(p: P, name: string): string {
  const items = p.media ?? []; const video = items.length ? items.every(m => m.kind === 'video') : p.mediaKind === 'video' || p.kind === 'motion';
  const mixed = items.some(m => m.kind === 'video') && !video;
  const what = items.length > 1 ? `${items.length} ${mixed ? 'photos and videos' : video ? 'videos' : 'photos'}` : video ? 'Video' : 'Photo';
  const who = p.by === 'me' ? `${what} by you` : clean(name) ? `${what} by ${clean(name)}` : what;
  const alts = items.map((m, i) => (clean(m.alt) ? (items.length > 1 ? `${i + 1}: ${clean(m.alt)}` : clean(m.alt)) : '')).filter(Boolean);
  const words = [...(items.length < 2 && p.mediaKind !== 'video' && Array.isArray(p.canvas?.stickers) ? p.canvas.stickers.filter((s: any) => s?.kind === 'text' && s.tag == null && !s.photo).map((s: any) => clean(s.value)) : []), clean(p.canvas?.caption?.text)].filter(Boolean);
  return [who, ...alts, words.length ? `Words on it: ${words.join(', ')}` : ''].filter(Boolean).join('. ');
}
