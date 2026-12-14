// Live light / dark / glass (owner: the app must not restart on a look change). Pure: no React Native here, so it is tested in node.
// Two parts. (1) A module-level stylesheet is built through liveSheet(make): it is the same object for the life of the app,
// and rebuildSheets() fills it again from the tokens of the moment. (2) The tokens (C, CC, T, S, R ...) are plain objects that
// the boot code changes in place; keep() remembers them as shipped and restore() puts that back, so the look can be applied
// again from a clean start (dark back to light, a font scale not multiplied twice).
type Sheet = Record<string, any>;
const sheets: { o: Sheet; make: () => Sheet }[] = [];

/** `const s = liveSheet(() => StyleSheet.create({...}))`: reads the tokens now, and again on every look change. */
export function liveSheet<T extends Sheet>(make: () => T): T {
  const o = make(); sheets.push({ o, make });
  return o;
}
/** Fill every live sheet from the tokens as they are now. Keys the new build no longer has are removed. */
export function rebuildSheets(): number {
  for (const s of sheets) { const next = s.make(); for (const k of Object.keys(s.o)) if (!(k in next)) delete s.o[k]; Object.assign(s.o, next); }
  return sheets.length;
}
export const liveSheetCount = () => sheets.length;

const copy = (v: any): any => (Array.isArray(v) ? v.map(copy) : v && typeof v === 'object' ? Object.fromEntries(Object.keys(v).map(k => [k, copy(v[k])])) : v);
const kept: { o: any; was: any }[] = [];
/** Remember these token objects as they are (call once, before the first look is applied). */
export function keep(...objs: any[]) { for (const o of objs) if (o && !kept.some(k => k.o === o)) kept.push({ o, was: copy(o) }); }
/** Put every kept object back to what it was, in place (the object identity stays: every importer sees it). */
export function restore() {
  for (const { o, was } of kept) {
    if (Array.isArray(o)) { o.length = 0; for (const x of was) o.push(copy(x)); continue; }
    for (const k of Object.keys(o)) if (!(k in was)) delete o[k];
    for (const k of Object.keys(was)) o[k] = copy(was[k]);
  }
}
let again: (() => void) | null = null;
/** index.ts hands over the one function that dresses the tokens (the same one boot ran). */
export const setDresser = (f: () => void) => { again = f; };
export const canRelook = () => again !== null;
/** Apply the look of the moment without a restart: clean tokens, dress them, refill the sheets. The caller then bumps the theme version. */
export function relookTokens(): boolean {
  if (!again) return false;
  restore(); again(); rebuildSheets();
  return true;
}

// Where each page was scrolled to, by its route key, so a look change opens the page at the same place (the tree is redrawn).
const at: Record<string, number> = {}; let changed = 0;
export const noteScroll = (routeKey: string | undefined, y: number) => { if (routeKey) at[routeKey] = y; };
export const markLookChange = (now: number) => { changed = now; };
/** The place to go back to when a page is drawn again right after a look change (within 3 s); 0 otherwise. Pure. */
export const scrollAfterLook = (routeKey: string | undefined, now: number): number => (routeKey && changed && now - changed < 3000 ? at[routeKey] ?? 0 : 0);
