// R108: what makes the four designs look different beyond colour. Applied by shared parts (Card), so every screen follows.
// No design on (today's look) = no change at all. Stage: deep floating cards; Tiles: flat bold tiles; Aura: frosted glass.
import type { ViewStyle } from 'react-native';
import type { DesignName } from './designs';
import { ELEVEN, isEleven, type Controls, type Eleven, type Pal } from './eleven';
export function cardLook(d: DesignName | null | undefined, dark: boolean): ViewStyle | null {
  if (isEleven(d)) return ELEVEN[d].card(dark);
  if (d === 'stage') return { borderWidth: 0, borderRadius: 28, shadowColor: '#070A1A', shadowOpacity: dark ? 0.5 : 0.16, shadowRadius: 22, shadowOffset: { width: 0, height: 12 }, elevation: 6 };
  if (d === 'tiles') return { borderWidth: 0, borderRadius: 22, shadowOpacity: 0, elevation: 0 };
  if (d === 'aura') return { borderWidth: 1, borderRadius: 30, borderColor: dark ? 'rgba(255,255,255,0.17)' : 'rgba(255,255,255,0.85)', backgroundColor: dark ? 'rgba(255,255,255,0.08)' : 'rgba(255,255,255,0.62)', shadowColor: '#1B2A7A', shadowOpacity: dark ? 0 : 0.08, shadowRadius: 18, shadowOffset: { width: 0, height: 8 } };
  if (d === 'saffron') return { borderWidth: 1.5, borderRadius: 8, borderColor: dark ? '#3A2A1C' : '#EADBC8', shadowOpacity: 0, elevation: 0 };
  if (d === 'clean') return { borderWidth: 1, borderRadius: 16, borderColor: dark ? '#2A303A' : '#E5E7EB', shadowOpacity: 0, elevation: 0 };
  if (d === 'midnight') return { borderWidth: 1, borderRadius: 24, borderColor: dark ? '#222A45' : '#D6DCEB', shadowColor: '#0E7490', shadowOpacity: dark ? 0.35 : 0.1, shadowRadius: 16, shadowOffset: { width: 0, height: 6 } };
  return null;
}
/** R110: the screen's backdrop: Stage glows from its photo colours, Aura is a soft wash; others (and today) keep the flat ground. */
export function ambientFor(d: DesignName | null | undefined, dark: boolean): string[] | null {
  if (isEleven(d)) return ELEVEN[d].ground?.(dark) ?? null;
  if (d === 'stage') return dark ? ['#0A0E24', '#06070D', '#1A0F22'] : ['#EEF1FB', '#F4F5F9', '#F7EEF4'];
  if (d === 'aura') return dark ? ['#13113A', '#0B0A1C', '#1E1032'] : ['#E4EAFF', '#EEF0FB', '#F1E8FF'];
  if (d === 'midnight') return dark ? ['#05070F', '#0B1022', '#061A22'] : ['#EEF1FA', '#F3F5FB', '#EAF6F8'];   // Midnight: navy with a cyan edge low down
  return null;
}
/** Which Glow tab bar to draw: Stage, Tiles or Aura have their own; else null (today's bar, or a design with only tokens). */
/** R110 (vibeloop4 part): Saffron, Clean light and Midnight draw their own bar too. */
export type BarKind = 'stage' | 'tiles' | 'aura' | 'saffron' | 'clean' | 'midnight' | Eleven;
export const barFor = (d: DesignName | null | undefined): BarKind | null => (isEleven(d) || d === 'stage' || d === 'tiles' || d === 'aura' || d === 'saffron' || d === 'clean' || d === 'midnight' ? d : null);

/** R110 (vibeloop4): the Hush chat bubble per design. Today: null = unchanged.
 *  `me` = my bubble (the gradient one); the tail corner stays on the speaker's side. */
export function bubbleLook(d: DesignName | null | undefined, me: boolean, dark: boolean): ViewStyle | null {
  if (isEleven(d)) return ELEVEN[d].bubble(me, dark);
  // Solid fills are kept (a chat can have a wallpaper behind it), so only shape, edge and shadow change.
  if (d === 'stage') return { borderRadius: 24, ...(me ? { borderBottomRightRadius: 8 } : { borderBottomLeftRadius: 8 }), shadowColor: '#070A1A', shadowOpacity: dark ? 0.4 : 0.12, shadowRadius: 10, shadowOffset: { width: 0, height: 5 }, elevation: 2 };
  if (d === 'tiles') return { borderRadius: 16, ...(me ? { borderBottomRightRadius: 16 } : { borderBottomLeftRadius: 16 }) };
  if (d === 'aura') return { borderRadius: 26, ...(me ? { borderBottomRightRadius: 10 } : { borderBottomLeftRadius: 10, borderWidth: 1, borderColor: dark ? 'rgba(255,255,255,0.17)' : 'rgba(91,108,255,0.22)' }) };
  if (d === 'saffron') return me ? { borderRadius: 6, borderBottomRightRadius: 2 } : { borderRadius: 6, borderBottomLeftRadius: 2, borderWidth: 1.5, borderColor: dark ? '#3A2A1C' : '#EADBC8' };
  if (d === 'clean') return me ? { borderRadius: 14, borderBottomRightRadius: 4 } : { borderRadius: 14, borderBottomLeftRadius: 4, borderWidth: 1, borderColor: dark ? '#2A303A' : '#E5E7EB' };
  if (d === 'midnight') return me ? { borderRadius: 22, borderBottomRightRadius: 8 } : { borderRadius: 22, borderBottomLeftRadius: 8, borderWidth: 1, borderColor: dark ? 'rgba(34,211,238,0.35)' : 'rgba(14,116,144,0.35)' };
  return null;
}

/** R110 (vibeloop4): screen titles per design. Today: null = the header exactly as before.
 *  align: where the title sits; title: extra text style; bar: a short accent rule under the title (Saffron only). */
export type HeaderLook = { align: 'left' | 'center' | null; title: import('react-native').TextStyle; bar: string | null };
export function headerLook(d: DesignName | null | undefined, dark: boolean): HeaderLook | null {
  if (isEleven(d)) return ELEVEN[d].header;
  if (d === 'stage') return { align: 'left', title: { fontWeight: '800', letterSpacing: -0.8 }, bar: null };
  if (d === 'tiles') return { align: 'left', title: { fontWeight: '900', letterSpacing: -0.6 }, bar: null };
  if (d === 'aura') return { align: 'center', title: { fontWeight: '600', letterSpacing: 0 }, bar: null };
  if (d === 'saffron') return { align: 'left', title: { fontWeight: '900', letterSpacing: -0.4 }, bar: '#C2410C' };
  if (d === 'clean') return { align: 'left', title: { fontWeight: '600', letterSpacing: -0.2 }, bar: null };
  if (d === 'midnight') return { align: 'center', title: { fontWeight: '800', letterSpacing: 0.2, color: dark ? '#E6F6FA' : undefined }, bar: null };
  return null;
}

/** R110 (vibeloop4): avatar corner per design. Saffron: rounded squares (radius = 28% of size); Clean and Midnight keep circles
 *  (Midnight adds a thin cyan ring colour for ring avatars). Others and today: null = circles as before. */
export function avatarLook(d: DesignName | null | undefined, size: number): { radius: number; ring: string | null } | null {
  if (isEleven(d)) return ELEVEN[d].face == null ? null : { radius: Math.round(size * ELEVEN[d].face!), ring: null };
  if (d === 'tiles') return { radius: Math.round(size * 0.34), ring: null };
  if (d === 'saffron') return { radius: Math.round(size * 0.28), ring: '#C2410C' };
  if (d === 'midnight') return { radius: size / 2, ring: '#22D3EE' };
  return null;
}
/** R110 layouts (plan: .coord/R110_LAYOUT_PLAN_vibeloop7.md): which variant each key screen draws. No design = 'today' everywhere,
 *  and every screen must draw exactly today's layout for 'today'. Pure; screens read only this. */
export type ScreenLayout = { feed: 'today' | 'stage' | 'tile' | 'glass' | 'flat' | 'eleven'; profile: 'today' | 'cover' | 'tiles' | 'glass' | 'saffron' | 'clean' | 'midnight' | 'eleven'; chatList: 'today' | 'large' | 'tiles' | 'glass' | 'saffron' | 'clean' | 'midnight' | 'eleven' };
const TODAY_LAYOUT: ScreenLayout = { feed: 'today', profile: 'today', chatList: 'today' };
export function layoutFor(d: DesignName | null | undefined): ScreenLayout {
  if (isEleven(d)) return { feed: 'eleven', profile: 'eleven', chatList: 'eleven' };
  if (d === 'stage') return { feed: 'stage', profile: 'cover', chatList: 'large' };
  if (d === 'tiles') return { feed: 'tile', profile: 'tiles', chatList: 'tiles' };
  if (d === 'aura') return { feed: 'glass', profile: 'glass', chatList: 'glass' };
  if (d === 'saffron' || d === 'clean' || d === 'midnight') return { feed: 'flat', profile: d, chatList: d };
  return TODAY_LAYOUT;
}

/** R110: the profile header per design (layoutFor(d).profile). null = today's header exactly.
 *  Stage: a tall cover with the name on it, beside the avatar; Tiles: each number is its own tile; Aura: a centred glass sheet;
 *  Saffron: a short square banner on a saffron rule; Clean light: a slim banner with a hairline; Midnight: a deep cover with a cyan edge, centred. */
export type ProfileLook = { cover: ViewStyle; nameOnCover: boolean; statTiles: boolean; sheet: ViewStyle | null; center: boolean };
export function profileLook(d: DesignName | null | undefined, dark: boolean): ProfileLook | null {
  if (isEleven(d)) return ELEVEN[d].profile(dark);
  const p = layoutFor(d).profile;
  if (p === 'cover') return { cover: { height: 300, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }, nameOnCover: true, statTiles: false, sheet: null, center: false };
  if (p === 'tiles') return { cover: { height: 170, marginHorizontal: 12, borderRadius: 22 }, nameOnCover: false, statTiles: true, sheet: null, center: false };
  if (p === 'glass') return { cover: { height: 210, borderBottomLeftRadius: 36, borderBottomRightRadius: 36 }, nameOnCover: false, statTiles: false, sheet: { marginHorizontal: 12, paddingHorizontal: 16, paddingBottom: 16, ...cardLook(d, dark) }, center: true };
  const flat = { nameOnCover: false, statTiles: false, sheet: null, center: false };
  if (p === 'saffron') return { ...flat, cover: { height: 164, borderBottomLeftRadius: 0, borderBottomRightRadius: 0, borderBottomWidth: 4, borderBottomColor: dark ? '#FB923C' : '#C2410C' } };
  if (p === 'clean') return { ...flat, cover: { height: 148, borderBottomLeftRadius: 0, borderBottomRightRadius: 0, borderBottomWidth: 1, borderBottomColor: dark ? '#2A303A' : '#E5E7EB' } };
  if (p === 'midnight') return { ...flat, cover: { height: 220, borderBottomLeftRadius: 24, borderBottomRightRadius: 24, borderBottomWidth: 2, borderBottomColor: '#22D3EE' }, center: true };
  return null;
}
/** R110: the settings sections as a two-column grid (Tiles); every other design and today: the list. */
export const settingsTiles = (d: DesignName | null | undefined): boolean => d === 'tiles';

/** R110: a Hush chat row per design (layoutFor(d).chatList). null = today's row exactly. Only how a row is drawn: which chats are
 *  listed (vault, blocked, archived, folders) is decided by the screen before this.
 *  Stage: large rows; Tiles: two columns, the time and unread count in the tile's corner; Aura: glass rows;
 *  Saffron: a saffron edge down each row; Clean light: one plain list with hairlines; Midnight: roomy rows with two lines. */
export type ChatRowLook = { list: ViewStyle | undefined; cell: ViewStyle | undefined; card: ViewStyle; side: ViewStyle | undefined; avatar: number; lines: number };
export function chatRowLook(d: DesignName | null | undefined, dark: boolean): ChatRowLook | null {
  if (isEleven(d)) return ELEVEN[d].chatRow(dark);
  const l = layoutFor(d).chatList;
  if (l === 'large') return { list: undefined, cell: undefined, card: { ...cardLook(d, dark), padding: 16 }, side: undefined, avatar: 66, lines: 2 };
  if (l === 'tiles') return { list: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' }, cell: { width: '48.5%' }, card: { ...cardLook(d, dark), flexDirection: 'column', alignItems: 'stretch', padding: 14, minHeight: 148 }, side: { position: 'absolute', top: 14, right: 14 }, avatar: 56, lines: 2 };
  if (l === 'glass') return { list: undefined, cell: undefined, card: { ...cardLook(d, dark), padding: 13 }, side: undefined, avatar: 54, lines: 1 };
  if (l === 'saffron') return { list: undefined, cell: undefined, card: { ...cardLook(d, dark), padding: 12, borderLeftWidth: 4, borderLeftColor: dark ? '#FB923C' : '#C2410C' }, side: undefined, avatar: 50, lines: 1 };
  if (l === 'clean') return { list: undefined, cell: undefined, card: { borderWidth: 0, borderRadius: 0, borderBottomWidth: 1, borderColor: dark ? '#2A303A' : '#E5E7EB', backgroundColor: 'transparent', shadowOpacity: 0, elevation: 0, marginBottom: 0, paddingVertical: 12, paddingHorizontal: 4 }, side: undefined, avatar: 46, lines: 1 };
  if (l === 'midnight') return { list: undefined, cell: undefined, card: { ...cardLook(d, dark), padding: 14 }, side: undefined, avatar: 58, lines: 2 };
  return null;
}

/** Buttons, chips and the top bar of the eleven designs; null = as they are. Night and day give their own colours. */
export const controls = (d: DesignName | null | undefined, p: Pal): Controls | null => (isEleven(d) ? ELEVEN[d].ctl(p) : null);
/** Room a bar at the side of the screen needs: Tiles on the right, Night Raga on the left. */
export const sideRoom = (d: DesignName | null | undefined): { left: number; right: number } => ({ left: d === 'raga' ? 58 : 0, right: d === 'tiles' ? 64 : 0 });
