// Magic looks (owner R150): one tap puts a ready look on a photo: a lens, a moving theme, our own drawings and a line of words that moves.
// Only parts that exist already (Lens, Theme, CanvasArt, layers), so the server and every viewer know them. Pure. Switch: features.magicLooks (off).
import { layerBody, MAX_TEXT, placeOk, type Anim, type ArtKey, type Layer, type ThemeKey } from './layers';
import { fillTokens, safeStyle, pickText, type Fill, type SfTemplate } from './smartFilters';

export const GROUPS = ['travel', 'outing', 'mood', 'season', 'place'] as const;
/** Looks by the kind of place (owner 27 Dec: by town or landmark, our own drawings, nothing downloaded). features.placeLooks, OFF; the town only from what the person typed. */
export const PLACE_GROUP: Group = 'place';
export type Group = (typeof GROUPS)[number];
export type Magic = { key: string; group: Group; lens: string; theme?: ThemeKey; art: ArtKey[]; anim: Anim; color: string };
const m = (group: Group, key: string, lens: string, art: ArtKey[], anim: Anim, color: string, theme?: ThemeKey): Magic => ({ key, group, lens, art, anim, color, theme });
export const MAGIC: readonly Magic[] = [
  m('travel', 'road', 'dusk', ['auto', 'sun'], 'rise', '#FFD24A'), m('travel', 'train', 'vintage', ['train'], 'type', '#FFFFFF', 'grain'),
  m('travel', 'hills', 'cool', ['hills', 'parrot'], 'fade', '#FFFFFF'), m('travel', 'beach', 'sunburst', ['palm', 'boat'], 'wave', '#FFFFFF'),
  m('outing', 'camp', 'midnight', ['tent', 'star'], 'fade', '#FFD24A', 'stars'), m('outing', 'picnic', 'matcha', ['kite', 'sun'], 'pop', '#FFFFFF'),
  m('outing', 'chaitime', 'chai', ['chai', 'cat'], 'rise', '#FFFFFF'), m('outing', 'friends', 'peach', ['elephant', 'parrot'], 'pop', '#FFFFFF', 'confetti'),
  m('mood', 'happy', 'citrus', ['sun', 'elephant'], 'wave', '#FFD24A'), m('mood', 'calm', 'lilac', ['lotus'], 'fade', '#FFFFFF'),
  m('mood', 'dreamy', 'aurora', ['star', 'cat'], 'fade', '#FFFFFF', 'stars'), m('mood', 'proud', 'rosegold', ['star'], 'pop', '#FFD24A', 'confetti'),
  m('season', 'firstrain', 'cool', ['rain'], 'fade', '#FFFFFF', 'rain'), m('season', 'lamps', 'diwali', ['diya'], 'rise', '#FFD24A', 'diyas'),
  m('season', 'harvest', 'pongal', ['kolam', 'sun'], 'rise', '#FFFFFF'), m('season', 'flowers', 'onam', ['marigold'], 'fade', '#FFFFFF', 'petals'),
  m('place', 'hillstation', 'cool', ['hills', 'bridge'], 'fade', '#FFFFFF'), m('place', 'seaside', 'ocean', ['lighthouse', 'boat'], 'wave', '#FFFFFF'), m('place', 'templetown', 'festival', ['gopuram', 'diya'], 'rise', '#FFD24A', 'diyas'),
  m('place', 'oldcity', 'vintage', ['arch', 'auto'], 'type', '#FFFFFF', 'grain'), m('place', 'teagarden', 'matcha', ['hills', 'rain'], 'fade', '#FFFFFF'), m('place', 'backwater', 'mint', ['houseboat', 'palm'], 'wave', '#FFFFFF'),
  m('place', 'desertfort', 'ember', ['fort', 'sun'], 'rise', '#FFD24A'), m('place', 'citynight', 'neon', ['auto', 'star'], 'pop', '#FFFFFF', 'stars'),
];
/** Drawings in the top corners, the words low in the middle, the place under them: faces stay free. */
export function magicLayers(k: Magic, words: string, place: string | null): Layer[] {
  const v = [...words.trim()].slice(0, MAX_TEXT).join('').trim(), p = [...(place ?? '').trim()].slice(0, MAX_TEXT).join('').trim();
  return [...(k.theme ? [{ kind: 'theme' as const, value: k.theme, x: 0.5, y: 0.5 }] : []),
    ...k.art.slice(0, 2).map((a, i): Layer => ({ kind: 'art', value: a, x: i ? 0.82 : 0.18, y: 0.08, anim: 'pop' })),
    ...(v ? [{ kind: 'text' as const, value: v, x: 0.5, y: 0.82, scale: 1.2, color: k.color, anim: k.anim, outline: true as const }] : []),
    ...(p && placeOk(p) ? [{ kind: 'text' as const, value: p, x: 0.5, y: 0.92, scale: 0.7, tag: 'place' as const }] : [])];
}
/** Is this piece still as the look placed it? The editor copies each piece and gives it an id, so it is compared by what it says and where it stands. */
export const placed = (l: Layer, by: readonly Layer[]): boolean => by.some(b => b === l || [...new Set([...Object.keys(b), ...Object.keys(l)])].every(k => k === 'id' || JSON.stringify((b as any)[k]) === JSON.stringify((l as any)[k])));
/** The look before goes (pieces the person has changed since are theirs and stay); null when the new one doesn't fit. */
export function swapLook(list: Layer[], before: readonly Layer[], next: Layer[], max: number): Layer[] | null {
  const mine = list.filter(l => !placed(l, before)), own = mine.some(l => l.kind === 'theme');   // one theme per picture: the person's own stays
  const out = [...mine, ...next.filter(l => !own || l.kind !== 'theme')];
  return out.length > max ? null : out;
}
/** What a person may keep as their own look: words, drawings and a theme; no place, picture, own font or hidden piece. */
export const ownPieces = (list: readonly Layer[]): Layer[] => list.filter(l => !l.hidden && !l.tag && (l.kind === 'text' || l.kind === 'art' || l.kind === 'theme') && l.value.trim()).slice(0, 8)
  .map(l => ({ kind: l.kind, value: l.value.trim(), x: l.x, y: l.y, scale: l.scale ?? 1, rot: l.rot ?? 0, color: l.color ?? '#FFFFFF', ...(l.anim ? { anim: l.anim } : {}), ...(l.align ? { align: l.align } : {}), ...(l.outline ? { outline: true as const } : {}) }));
const ANIM: Record<string, Anim | null> = { none: null, fade: 'fade', pop: 'pop', slide: 'rise', typewriter: 'type', pulse: 'wave' };
/** An admin's smart filter template as a text layer, or null when the phone has nothing to put in one of its blanks. */
export function templateLayer(t: SfTemplate, lang: string, f: Fill, teenPublic: boolean): Layer | null {
  const raw = pickText(t.text, lang), blanks = [...raw.matchAll(/\{(\w+)\}/g)].map(x => x[0]);
  if (teenPublic && (t.type === 'location' || blanks.some(b => /city|district|state/.test(b)))) return null;
  const st = safeStyle(t.style), fill = { ...f, hours: st.hours };
  if (blanks.some(b => !fillTokens(b, fill))) return null;
  const v = fillTokens(raw, fill); if (!v || [...v].length > MAX_TEXT) return null;
  return { kind: 'text', value: v, x: st.position!.x, y: st.position!.y, scale: Math.min(4, Math.max(0.3, st.size / 26)), rot: st.rotation, color: st.color!.slice(0, 7),
    anim: ANIM[st.animation] ?? null, align: st.align === 'left' || st.align === 'right' ? st.align : null, ...(t.type === 'location' && placeOk(v) ? { tag: 'place' as const } : {}) };
}
export const townOnly = (v: string) => v.replace(/[^\p{L}\p{M} .,\-'’‌‍]/gu, '');
/** A Zap: the person's own words take the place of the look's words; the town goes above them, because the words may take two lines. Both stand in the part of the photo that the camera's buttons leave free, also on a small phone. */
export function snapLayers(list: Layer[], words: string, town: string): Layer[] {
  const w = words.trim(), p = town.trim(), fit = (v: string, scale: number) => Math.min(scale, v.length > 20 ? 0.85 : 1.2);   // long words are smaller, so a small phone doesn't cut them off
  const shown = list.map(l => (l.kind === 'text' ? { ...l, y: 0.32, scale: fit(l.value, l.scale ?? 1) } : l)), look = list.find(l => l.kind === 'text');
  return [...(w ? shown.filter(l => l.kind !== 'text') : shown), ...(w ? [{ ...(look ?? { kind: 'text' as const, x: 0.5 }), y: 0.32, scale: fit(w, look?.scale ?? 1.2), tag: undefined, value: w }] : []),
    ...(p && placeOk(p) ? [{ kind: 'text' as const, value: p, x: 0.5, y: 0.27, scale: 0.7, tag: 'place' as const }] : [])];
}
/** Only what was chosen; nothing chosen sends no field at all (an older server never sees it). */
export function snapLook(lens: string, list: Layer[]): { look?: { lens: string | null; layers: Layer[] } } {
  const l = lens === 'none' ? null : lens; return l || list.length ? { look: { lens: l, layers: list.map(layerBody) } } : {};
}
