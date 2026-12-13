// R167 innovation modules (tab vibeloop7): the switches as the app reads them (=== true only) and pure helpers. The server asks the same switches and the person's own off.
const f = (features: unknown, k: string) => (features as Record<string, unknown> | undefined)?.[k] === true;
export const vibeIdOn = (features: unknown) => f(features, 'vibeId');
export const constellationOn = (features: unknown) => f(features, 'vibeConstellation');

export type StarNode = { id: string; kind: 'me' | 'interest' | 'person'; label?: string; person?: { id: string; name: string; handle: string } };
export type StarGraph = { nodes: StarNode[]; edges: { from: string; to: string }[]; moreMayExist?: boolean };
/** Interests with the people linked to each. */
export function stars(g: StarGraph): { id: string; label: string; people: NonNullable<StarNode['person']>[] }[] {
  const by = new Map(g.nodes.map(n => [n.id, n]));
  return g.nodes.filter(n => n.kind === 'interest').map(n => ({ id: n.id, label: n.label ?? '', people: g.edges.filter(e => e.from === n.id).map(e => by.get(e.to)?.person).filter((p): p is NonNullable<StarNode['person']> => !!p) }));
}
export const vibeTraceOn = (features: unknown) => f(features, 'vibeTrace');
export const vibeEchoOn = (features: unknown) => f(features, 'vibeEcho');
export const vibeArchiveOn = (features: unknown) => f(features, 'vibeArchive');
export const vibeCapsuleOn = (features: unknown) => f(features, 'vibeCapsule');
export const vibeFlowOn = (features: unknown) => f(features, 'vibeFlow');

/** The trace grouped by day (local date), newest first. */
export function byDay<T extends { at: number }>(items: T[]): { day: string; items: T[] }[] {
  const out: { day: string; items: T[] }[] = [];
  for (const x of [...items].sort((a, b) => b.at - a.at)) {
    const d = new Date(x.at); const day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    if (out.length && out[out.length - 1].day === day) out[out.length - 1].items.push(x); else out.push({ day, items: [x] });
  }
  return out;
}
/** The first step of the journey not done yet, or null when all are. */
export const nextStep = <T extends { done: boolean }>(steps: T[]): T | null => steps.find(s => !s.done) ?? null;
export const capsulePlaceOn = (features: unknown) => f(features, 'vibeCapsulePlace');
/** R167-08 place capsules: whether the phone is within `km` of the place it kept. Decided on the phone only; no position leaves it. */
export function within(a: { lat: number; lng: number }, b: { lat: number; lng: number }, km = 0.3): boolean {
  const r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLng = (b.lng - a.lng) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLng / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(h))) <= km;
}
export const vibeCircleOn = (features: unknown) => f(features, 'vibeCircle');
export const vibeLinkOn = (features: unknown) => f(features, 'vibeLink');
export const vibeRoomsOn = (features: unknown) => f(features, 'vibeRooms');
export const vibeSphereOn = (features: unknown) => f(features, 'vibeSphere');
export const vibeBridgeOn = (features: unknown) => f(features, 'vibeBridge');
export type RoomTheme = { id: string; name: string; mark: string | null; colours: { bg?: string; fg?: string }; rules: { slowModeSec: number; onlyAdminsPost: boolean; voiceRoom: boolean; stage: boolean } };
// R167-13: a link code is 10 letters and digits (no 0, 1, I, L, O, U: vibe_link.ALPHABET), shown in two halves
const linkCode = (s: string) => s.toUpperCase().replace(/[^2-9A-HJKMNP-TV-Z]/g, '');
export const showLinkCode = (code: string) => `${code.slice(0, 5)}-${code.slice(5)}`;
export const linkCodeReady = (typed: string) => linkCode(typed).length === 10;
