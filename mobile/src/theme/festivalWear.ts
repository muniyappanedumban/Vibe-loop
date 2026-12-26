// Festivals that dress the app: kept on the phone (the settings bring it), put on at start, changed only when nobody is in the middle of something.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { AppState } from 'react-native';
import { a11yPrefs, myColors, relook } from './appearance';
import { chosenDesign } from './designs';
import { festColors, mayDress, pickFestival, whiteOn, type Festival, type Festivals } from './festivalLook';
import { setFestival, skyColors } from './skyline';
const KEY = 'vl.festival';
let kept: Festivals | null = null, worn = '', born = 0, listening = false, plain = false, holds = 0;
const plainNow = () => plain || holds > 0;
const look = () => { const f = pickFestival(kept); return f ? f.id + JSON.stringify(f.theme) : ''; };
export async function loadFestival() { born = Date.now(); try { kept = JSON.parse((await AsyncStorage.getItem(KEY)) || 'null'); } catch { kept = null; } }
/** Called by the one function that dresses the tokens (index.ts), before it does: the festival of this moment, or none. */
export function wearFestival(sky: boolean) {
  const f = pickFestival(kept), a = a11yPrefs(), m = myColors(), all = { contrast: a.contrast, safe: a.colours === 'safe', design: !sky && chosenDesign() !== null }; worn = look();
  setFestival(f && !plainNow() ? { glow: mayDress({ ...all, own: !!m.glow }) ? f : null, hush: mayDress({ ...all, own: !!m.hush }) ? f : null } : null);
}
/** Grounds with fixed white words on them (PRISM, AQUA) take the festival's day pair in every look; without Skyline the accents are laid over the usual theme too. */
export function paintFestival(C: any, CC: any, PRISM: any, AQUA: any, dark: { social: boolean; chat: boolean }, sky = false) {
  const f = pickFestival(kept); if (!f || plainNow()) return;
  if (skyColors('glow', 'light').fest) { if (Array.isArray(PRISM)) { const [a, b] = whiteOn(f); PRISM[0] = a; PRISM[1] = PRISM[2] = b; } const g = festColors(f, dark.social); if (!sky) Object.assign(C, { violet: g.accent, pink: g.accent2, violetSoft: g.surface2, bg: g.bg, surface: g.surface, ink: g.ink, inkSoft: g.inkSoft, line: g.line, danger: g.danger }); }
  if (skyColors('hush', 'light').fest) { [AQUA[0], AQUA[1]] = whiteOn(f, true); const h = festColors(f, dark.chat, true); if (!sky) Object.assign(CC, { teal: h.accent, aqua: h.accent2, tealSoft: h.surface2, bg: h.bg, surface: h.surface, ink: h.ink, inkSoft: h.inkSoft, line: h.line }); }
}
/** The festival worn at this moment, also before the settings came and before sign-in: for the opening picture. None on a plain page and none when the person's own look goes first. */
export const wornFestival = (side: 'glow' | 'hush' = 'glow'): Festival | null => (!plainNow() && skyColors(side, 'light').fest ? pickFestival(kept) : null);
/** The full address of a scene's still picture: beside the live engine's page on our own server. */
export const festPic = (pic: string) => `${String(require('../lib/api').useSession.getState().apiUrl).replace(/\/$/, '')}/${pic}`;
let icons = false;
/** A borrowed festival icon goes back when its festival is over, also after the switch went off. */
function watchIcon() { if (icons) return; icons = true; const R = require('../lib/festivalIcon').returnIcon; void R('active'); AppState.addEventListener('change', v => { if (v === 'active' || v === 'background') void R(v); }); }
const change = () => { if (look() === worn) return; try { const { quiet } = require('../lib/guard'), { Keyboard } = require('react-native'), { canRelook } = require('./liveSheet'); if (quiet() || Keyboard.isVisible?.() || !canRelook()) return; relook(); } catch {} };
/** Pages about money, safety and sign-in always keep LoopVib's own colours. Called while such a page (or the one after it) is drawn, before its content; nothing happens on a day without a festival. */
export function plainPage(on: boolean) { const over = !!worn && !kept; if (plain === on && !over) return; const was = plainNow(); plain = on; if (worn && (over || plainNow() !== was)) redress(); }
const redress = () => { try { require('./liveSheet').relookTokens(); } catch {} };
/** The payment sheet keeps LoopVib's own colours wherever it opens. Give it back before the page under it is drawn again. */
export function holdPlain(): () => void {
  const was = plainNow(); holds++; if (worn && !was) redress(); let mine = true;
  return () => { if (!mine) return; mine = false; holds--; if (worn && !plainNow()) redress(); };
}
/** New settings came. Just after the start the look changes at once; later it waits until the app was away for a minute, so nothing written is lost.
 *  Switched off: the usual look is back with the next page that opens (plainPage) or at the next return to the app, whichever comes first. */
export async function syncFestival(on: boolean, f?: Festivals | null) {
  const next = on && f ? f : null; if (JSON.stringify(next) !== JSON.stringify(kept)) { kept = next; await (next ? AsyncStorage.setItem(KEY, JSON.stringify(next)) : AsyncStorage.removeItem(KEY)).catch(() => {}); }
  for (const p of [next?.now, next?.next].flatMap(f => (f ? [f.pic, ...(Array.isArray(f.things) ? f.things : [])] : []))) if (p) try { const { Image } = require('react-native'); Image.prefetch(festPic(p))?.catch?.(() => {}); } catch {}      // tomorrow's too, so it is there at midnight
  watchIcon(); if (Date.now() - born < 15_000) change();
  if (listening || !(next || worn)) return; listening = true; let left = 0;
  AppState.addEventListener('change', v => { if (v !== 'active') { left = left || Date.now(); return; } const away = left ? Date.now() - left : 0; left = 0; if (away > 60_000 || !kept) change(); });
}
/** The person chose something on the festival page: they are looking, so it shows at once. */
export async function wearNow(f?: Festivals | null) { await syncFestival(!!f, f); change(); }
