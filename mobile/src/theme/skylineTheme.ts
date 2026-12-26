// R190 Skyline in the global theme: while features.skyline is ON, the boot applies Skyline's colours through the existing
// applyTheme (light) and its `dark` slot (dark appearance), BEFORE any screen's styles load, so every screen not yet
// restyled shows Skyline too. Glass needs per-screen panels: the global fallback for glass is Skyline dark.
// The switch is saved on the phone (like the chosen design) and a change reloads the app once, as a new theme does.
import { Platform, DevSettings } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { mainOf, skyColors } from './skyline';
import { C as C0 } from './tokens';
import { inkOn } from '../lib/contrast';
import type { Theme, ModTheme } from './applyTheme';
import { AQUA, BUBBLE_THEMES } from '../chat/theme';
import { setMojiSky } from '../chat/bubblemoji';

import { loadLoopLook, syncLoopLook } from './loopLook';

const KEY = 'vl.skyline';

function mod(m: 'glow' | 'hush'): ModTheme {
  const l = skyColors(m, 'light'), d = skyColors(m, 'dark');
  return { preset: 'skyline', primary: l.accent, secondary: l.accent2, accent: l.accent, bg: l.bg, surface: l.surface, ink: l.ink, border: l.line, card: l.surface,
    gradient: [...l.gradient], navStyle: 'pill', radius: 'soft',
    dark: { bg: d.bg, surface: d.surface, ink: d.ink, border: d.line, card: d.surface, primary: d.accent } };
}

/** The theme applyTheme takes, built from the one Skyline token file. */
export const skylineTheme = (): Theme => ({ social: mod('glow'), chat: mod('hush'), hash: 'skyline-v1' });

/** What applyTheme leaves alone: the soft text colour for each module and mode, from Skyline. */
let skyGreen: { solid: string; soft: string } | null = null;
let skyGrad: [string, string] | null = null;
/** A dark navy hero gradient: Skyline's gradient while on; OFF = the colours as they were. */
export const skyHero = (colors: [string, string]): [string, string] => skyGrad ?? colors;
/** Screens with a hard-coded green or teal call this: while Skyline is on it gives the module's blue (owner: no green anywhere); OFF = the colour as it was. */
export const noGreen = (hex: string) => skyGreen?.solid ?? hex;
/** The same for a soft green fill. */
/** Letter avatars: a green hue (70 to 170) moves to the blue-violet side while Skyline is on; other hues stay. */
export const skyHue = (h: number) => { const x = ((h % 360) + 360) % 360; return skyGreen && x >= 70 && x <= 170 ? x + 140 : h; };
export const noGreenSoft = (hex: string) => skyGreen?.soft ?? hex;
/** For the few places outside React that word or draw something differently under Skyline. */
export const skylineOn = () => skyGrad !== null;
/** A fixed pale fill of the old designs (cream, mint): Skyline's quiet fill instead, so the theme's own ink stays readable on it in dark too. OFF = the colour as it was. */
export const skyTint = (hex: string) => skyGrad ? C0.violetSoft : hex;
/** Text and icons ON the spark colour (C.lime). Skyline's spark is the accent blue, so the dark ink of the old designs was hard to read there: white or navy by contrast. OFF = the colour as it was. */
export const onSpark = (ink: string) => skyGrad ? inkOn(C0.lime) : ink;
/** The spark colour ON a Skyline gradient hero was blue on blue: white there. OFF = the colour as it was. */
export const sparkOnHero = (hex: string) => skyGrad ? skyColors('glow', 'light').onAccent : hex;

export function skylineSoftInk(C: any, CC: any, dark: { social: boolean; chat: boolean }) {
  const g = skyColors('glow', dark.social ? 'dark' : 'light'), h = skyColors('hush', dark.chat ? 'dark' : 'light');
  C.inkSoft = g.inkSoft; CC.inkSoft = h.inkSoft; C.danger = g.danger;      // dark: the light mode's deep red was hard to see
  // "No green anywhere" (owner, via vibeloop1, 11 Dec): while Skyline is on, money and positive values use the module's blue,
  // and their soft fills the quiet fill; the meaning is carried by a + sign or arrow, never by colour alone. Old designs keep green.
  Object.assign(C, { money: g.accent, moneySoft: g.surface2, mint: g.accent, mintSoft: g.surface2 });
  if (dark.social) C.tangerine = g.accent;      // the navy label colour vanished on dark tags
  skyGreen = { solid: g.accent, soft: g.surface2 };
  const lg = skyColors('glow', 'light').gradient; skyGrad = [lg[0], lg[1]];      // white text sits on heroes: the light gradient keeps 4.5:1 in dark mode too
  if ('money' in CC) CC.money = h.accent;
  if ('moneySoft' in CC) CC.moneySoft = h.surface2;
  if ('sunSoft' in CC) CC.sunSoft = h.surface2;
  if ('tealSoft' in CC) CC.tealSoft = h.surface2;      // value boxes (Mood settings) looked dark green in dark
  // vl9 device check 13 Dec: the Hush pill, + button, sent bubbles and mic were the sea-teal AQUA pair, and CC.aqua/sun teal.
  if ('aqua' in CC) CC.aqua = h.accent;
  if ('aquaSoft' in CC) CC.aquaSoft = h.surface2;
  if ('sun' in CC) CC.sun = h.accent;
  setMojiSky({ solid: h.accent, soft: h.accent2 });      // BubbleMoji tick and its mint/lime bodies
  (AQUA as unknown as string[]).splice(0, 2, ...mainOf(h).grad);      // the array every Hush gradient reads, changed in place
  // Hush bubble/wallpaper gradients: 'night' and 'lime' were sea-green; 'lime' takes the Hush brand pair, 'night' a deep indigo.
  BUBBLE_THEMES.lime = [mainOf(h).grad[0], mainOf(h).grad[1]]; { const n = skyColors('hush', 'dark'); BUBBLE_THEMES.night = [n.bg, n.surface2]; } BUBBLE_THEMES.aqua = [g.accent, h.accent];   // a different blue pair from lime, so the two choices don't look the same      // dark Hush sets a teal-green sunSoft after applyTheme (tab vibeloop4)
}

/** Nothing saved yet (a new install, a new browser): assume the server's own default, which is ON since 12 Dec (owner). So a new
 *  person is not reloaded a few seconds after the first screen (it used to interrupt typing on sign-in; PR #554 E2E). An admin who
 *  switched Skyline off still wins: the first /app-config saves '0' and reloads once. */
export const SKYLINE_UNSAVED = true;
export const savedSkyline = (v: string | null): boolean => (v === null ? SKYLINE_UNSAVED : v === '1');
export async function loadSkyline(): Promise<boolean> {
  await loadLoopLook();      // which colours, corners and letters (features.loopLook, loopLetters)
  try { return savedSkyline(await AsyncStorage.getItem(KEY)); } catch { return SKYLINE_UNSAVED; }
}

let reloading = false;
async function startAgain() {
  if (Platform.OS === 'web') { (globalThis as any).location?.reload(); return; }
  try { await require('../lib/resumeScreen').keepForLookChange(); } catch {} try { const U = require('expo-updates'); await U.reloadAsync(); } catch { try { DevSettings.reload(); } catch { reloading = false; } }
}
/** The LoopVib look or letters were switched on or off, or the language needs another letter file: once again from the start. */
export async function syncLook(features: any, lang: string, from: string) {
  if (reloading || features?.skyline !== true || !(await syncLoopLook(features, lang, from)) || !(await require('./reloadGuard').mayReload())) return false;
  reloading = true; await startAgain(); return true;
}
/** Called when a new /app-config arrives: if the switch changed, keep it and reload once so the styles are built again. */
export async function syncSkyline(on: boolean) {
  if (reloading) return false;
  const was = await loadSkyline();
  if (was === on) return false;
  await AsyncStorage.setItem(KEY, on ? '1' : '0'); if (!(await require('./reloadGuard').mayReload())) return false; reloading = true;
  await startAgain();
  return true;
}
