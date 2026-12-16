// What the guide player decides, without drawing (server: shop_guides.py).
export type GuideScene = { kind: 'say' | 'do' | 'not'; words: string };
export type Guide = { id: string; lang: string; title: string; ask: string | null; answers: string[]; scenes: GuideScene[]; scene: string; seconds: number; must: boolean; before: string; seen: boolean };
export type Side = 'store' | 'driver' | 'buyer';

/** How long one scene stays, in ms: the guide's length shared out, never too short to read its words. */
export function sceneMs(g: Pick<Guide, 'seconds' | 'scenes'>, i: number): number {
  const n = Math.max(1, g.scenes.length); return Math.max(Math.round((g.seconds * 1000) / n), 2000 + (g.scenes[i]?.words.length ?? 0) * 45);
}
/** The server sends the right answer first. Here: where each one is shown, always the same for one guide, so nothing jumps when the page is drawn again. */
export function mixed(id: string, n: number): number[] {
  let h = 7; for (const c of id) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  const out = Array.from({ length: n }, (_, i) => i); for (let i = n - 1; i > 0; i--) { h = (h * 1103515245 + 12345) >>> 0; const j = (h >>> 8) % (i + 1); [out[i], out[j]] = [out[j], out[i]]; } return out;
}
/** What must be seen before the next step, the first one not seen yet, and the rest. */
export const mustLeft = (gs: Guide[]) => gs.filter(g => g.must && !g.seen);
export const after = (gs: Guide[], id: string): Guide | null => { const i = gs.findIndex(g => g.id === id); return mustLeft(gs).find(g => g.id !== id) ?? gs.slice(i + 1).find(g => !g.seen) ?? null; };
/** The phone's voice for a language of the app. */
export const voiceOf = (lang: string): string => (lang.includes('-') ? lang : `${lang}-IN`);
/** A step of the shop answered "see these guides first". */
export const guidesAsked = (e: any): boolean => e?.status === 409 && e?.body?.detail?.code === 'guides';
/** The opening picture: may it be shown now? `had`: what is kept on the phone, "day|how often". */
export function mayOpen(had: string | null, day: string, most: number): boolean { const [d, n] = (had ?? '').split('|'); return d !== day || (Number(n) || 0) < most; }
export function opened(had: string | null, day: string): string { const [d, n] = (had ?? '').split('|'); return `${day}|${d === day ? (Number(n) || 0) + 1 : 1}`; }
