// Videos page looks (owner 21 Dec; features.videoLooks, OFF = today). The admin picks the default (cfg.videoLook.look, A-D) and whether each
// person may pick their own (cfg.videoLook.perPerson; the pick lives on this phone, gone at sign-out). Each look fixes the same six faults:
// sound in the rail (never under Hands-free), one More, counts centred, name row then caption, no stray label, 8-pt spacing.
import { latin } from './festLetters';
import { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { TextStyle, ViewStyle } from 'react-native';
import { useConfig } from './config';
import { onLeave } from './accountScope';

export type LookKey = 'A' | 'B' | 'C' | 'D';
export const LOOKS: { key: LookKey; name: string }[] = [{ key: 'A', name: 'Clean' }, { key: 'B', name: 'Glass' }, { key: 'C', name: 'Bold minimal' }, { key: 'D', name: 'Cinematic' }];
const KEY = 'vl.videoLook';
onLeave(() => { AsyncStorage.removeItem(KEY).catch(() => {}); });
let mine: LookKey | null = null; const subs = new Set<() => void>();
AsyncStorage.getItem(KEY).then(v => { if (v && /^[ABCD]$/.test(v)) { mine = v as LookKey; subs.forEach(f => f()); } }).catch(() => {});
export function pickLook(k: LookKey) { mine = k; AsyncStorage.setItem(KEY, k).catch(() => {}); subs.forEach(f => f()); }

export type LookStyle = { key: LookKey; rail: ViewStyle; btn: ViewStyle; icon: number; count: TextStyle; follow: ViewStyle; followText: TextStyle; info: ViewStyle; handle: TextStyle; text?: TextStyle; ground?: string };
const glass: ViewStyle = { backgroundColor: 'rgba(255,255,255,0.16)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.28)' };
export function lookStyle(k: LookKey): LookStyle {
  const base: LookStyle = { key: k, rail: { gap: 16, right: 8 }, btn: { width: 48, height: 48, borderRadius: 24, backgroundColor: 'rgba(255,255,255,0.14)' }, icon: 24,
    count: { fontSize: 12, fontWeight: '600', textAlign: 'center', minWidth: 48 }, follow: { minHeight: 32, borderRadius: 16, borderWidth: 1.5, borderColor: '#fff', paddingHorizontal: 14, justifyContent: 'center' },
    followText: { color: '#fff', fontWeight: '700', fontSize: 13 }, info: { left: 16, right: 84, gap: 8 }, handle: { fontSize: 15, fontWeight: '700' } };
  if (k === 'B') return { ...base, rail: { ...base.rail, right: 10, gap: 10, paddingVertical: 12, width: 64, borderRadius: 32, ...glass, backgroundColor: 'rgba(255,255,255,0.10)' }, btn: { ...base.btn, ...glass } };
  if (k === 'C') return { ...base, btn: { width: 48, height: 48, backgroundColor: 'transparent' }, icon: 30, follow: { ...base.follow, borderWidth: 0, borderRadius: 8, backgroundColor: '#fff' }, followText: { ...base.followText, color: '#05070F' }, handle: { fontSize: 17, fontWeight: '800', letterSpacing: -0.2 } };
  if (k === 'D') return { ...base, info: { left: 12, right: 84, gap: 8, padding: 16, borderRadius: 20, backgroundColor: 'rgba(10,14,30,0.72)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.10)' }, follow: { ...base.follow, borderWidth: 0, backgroundColor: '#FF6A4D' } };
  return base;
}

/** The LoopVib look of the Videos page (features.loopLook, OFF; owner 26 Dec, package step 69): dark round buttons that read on a bright video too, the name and the words larger.
 *  Worn only while no look A-D is on. Colours, sizes and places only: every button of the page stays. */
export const LOOP_VIDEO: LookStyle = { ...lookStyle('A'), rail: { gap: 14, right: 8 }, btn: { backgroundColor: 'rgba(6,10,36,0.5)' }, icon: 26,
  follow: { minHeight: 36, borderRadius: 40, borderWidth: 1.5, borderColor: '#FFFFFF', paddingHorizontal: 14, justifyContent: 'center' }, followText: { color: '#FFFFFF', fontWeight: '600', fontSize: 14 },
  info: { left: 16, right: 84, gap: 8 }, handle: { fontSize: 17, fontWeight: '600' }, text: { fontSize: 20, lineHeight: 28 }, ground: '#04071A' };

/** The look in use, or null when the switch is off (today's page). */
export function useVideoLook(): LookStyle | null {
  const on = useConfig(c => (c.cfg.features as any)?.videoLooks === true);
  const set = useConfig(c => (c.cfg as any).videoLook) as { look?: string; perPerson?: boolean } | undefined;
  const [, tick] = useState(0); useEffect(() => { const f = () => tick(x => x + 1); subs.add(f); return () => { subs.delete(f); }; }, []);
  if (!on) return null;
  const admin = (/^[ABCD]$/.test(String(set?.look)) ? set!.look : 'A') as LookKey;
  return lookStyle(set?.perPerson && mine ? mine : admin);
}

// Videos fonts (owner yes 22 Dec): four free fonts; admin picks the default (cfg.videoLook.font, '' = the phone's font), each person may
// pick their own when perPerson is on. A font is loaded only when first used; if loading fails the phone's font stays.
export type FontKey = '' | 'jakarta' | 'outfit' | 'manrope' | 'sora';
export const FONTS: { key: FontKey; name: string }[] = [{ key: '', name: 'Phone font' }, { key: 'jakarta', name: 'Plus Jakarta Sans' }, { key: 'outfit', name: 'Outfit' }, { key: 'manrope', name: 'Manrope' }, { key: 'sora', name: 'Sora' }];
const FKEY = 'vl.videoFont'; let myFont: FontKey | null = null; const ready = new Set<string>();
onLeave(() => { AsyncStorage.removeItem(FKEY).catch(() => {}); });
AsyncStorage.getItem(FKEY).then(v => { if (v != null && FONTS.some(f => f.key === v)) { myFont = v as FontKey; subs.forEach(f => f()); } }).catch(() => {});
export function pickFont(k: FontKey) { myFont = k; AsyncStorage.setItem(FKEY, k).catch(() => {}); subs.forEach(f => f()); }
const FAMILY: Record<Exclude<FontKey, ''>, string> = { jakarta: 'VLV-Jakarta', outfit: 'VLV-Outfit', manrope: 'VLV-Manrope', sora: 'VLV-Sora' };
async function loadFont(k: Exclude<FontKey, ''>) {
  if (ready.has(k)) return;
  try {
    const file = k === 'jakarta' ? require('@expo-google-fonts/plus-jakarta-sans/600SemiBold').PlusJakartaSans_600SemiBold
      : k === 'outfit' ? require('@expo-google-fonts/outfit/600SemiBold').Outfit_600SemiBold
      : k === 'manrope' ? require('@expo-google-fonts/manrope/600SemiBold').Manrope_600SemiBold
      : require('@expo-google-fonts/sora/600SemiBold').Sora_600SemiBold;
    await require('expo-font').loadAsync({ [FAMILY[k]]: file }); ready.add(k); subs.forEach(f => f());
  } catch {}
}
/** The font family for the Videos text, or undefined (the phone's font) while the switch is off, nothing is picked or the file isn't ready. */
export function useVideoFont(): string | undefined {
  const on = useConfig(c => (c.cfg.features as any)?.videoFonts === true);
  const set = useConfig(c => (c.cfg as any).videoLook) as { font?: string; perPerson?: boolean } | undefined;
  const [, tick] = useState(0); useEffect(() => { const f = () => tick(x => x + 1); subs.add(f); return () => { subs.delete(f); }; }, []);
  const admin = (FONTS.some(f => f.key === set?.font) ? set!.font : '') as FontKey;
  const k = on ? (set?.perPerson && myFont != null ? myFont : admin) : '';
  useEffect(() => { if (k) loadFont(k); }, [k]);
  return k && ready.has(k) ? FAMILY[k] : undefined;
}
/** The letters of a festival (its `type`) for one short line: only for Latin words, so every Indian script keeps the phone's own letters and stays readable. {} until the file is ready. */
export function useLetters(type: string | undefined, words: string): { fontFamily?: string; fontWeight?: 'normal' } {
  const k = FAMILY[type as Exclude<FontKey, ''>] && latin(words) ? (type as Exclude<FontKey, ''>) : ''; const [, tick] = useState(0); useEffect(() => { const f = () => tick(x => x + 1); subs.add(f); return () => { subs.delete(f); }; }, []);
  useEffect(() => { if (k) loadFont(k); }, [k]); return k && ready.has(k) ? { fontFamily: FAMILY[k], fontWeight: 'normal' } : {};
}
export const usePerPersonFont = () => useConfig(c => (c.cfg.features as any)?.videoFonts === true && (c.cfg as any).videoLook?.perPerson === true);
export const usePerPersonLook = () => useConfig(c => (c.cfg.features as any)?.videoLooks === true && (c.cfg as any).videoLook?.perPerson === true);
