// The eleven designs the owner chose on 3 Dec 2026 (design-previews/; number 4 was left out). Colours come from the server (backend/app/designs_eleven.py);
// this table says how each one is built: cards, ground, chat bubbles, titles, faces, profile top, chat rows, movement and the first screens.
// The tab bars are in navigation/ElevenBar.tsx, the feeds in components/ElevenFeed.tsx. Pure data: no app imports, only types.
import type { TextStyle, ViewStyle } from 'react-native';
import type { HeaderLook, ProfileLook, ChatRowLook } from './designLook';
import type { AuthLayout, AuthLook } from './authLook';
import type { MotionStyle } from './designMotion';

export const ELEVEN_NAMES = ['still', 'frontrow', 'monsoon', 'orbit', 'sunday', 'sticker', 'raga', 'intheloop', 'yours', 'boardroom', 'atrium'] as const;
export type Eleven = typeof ELEVEN_NAMES[number];
export type Part = 'bar' | 'feed' | 'profile' | 'chats';
export const isEleven = (d: unknown): d is Eleven => (ELEVEN_NAMES as readonly unknown[]).includes(d);
type Font = { ios: string; android: string; web: string };
export type ElevenLook = {
  card: (dark: boolean) => ViewStyle; ground?: (dark: boolean) => string[]; bubble: (me: boolean, dark: boolean) => ViewStyle; header: HeaderLook;
  /** corner of a face as a share of its size; null = round */ face: number | null;
  profile: (dark: boolean) => ProfileLook; chatRow: (dark: boolean) => ChatRowLook; motion: MotionStyle; font?: Font; auth: AuthLook; form: AuthLayout;
  /** buttons, chips and the bar at the top of both modules */ ctl: (p: Pal) => Controls;
  /** Glow home: the greeting, and what stands before the Drops. Everything else follows the first ones. */ home: { before: HomePart[]; box?: (p: Pal) => ViewStyle; hello: TextStyle; light?: boolean };
};
export type Pal = { main: string; ink: string; line: string; surface: string };
export type HomePart = 'hello' | 'stats' | 'blinks' | 'quick' | 'tabs' | 'spark';
export type Controls = { r: number; bar: ViewStyle; chip: ViewStyle; on: ViewStyle; /** the chosen chip keeps the text colour */ onInk: boolean };
const SERIF: Font = { ios: 'Bodoni 72', android: 'serif', web: '"Bodoni 72", Didot, Georgia, serif' };
const ROUNDED: Font = { ios: 'Arial Rounded MT Bold', android: 'sans-serif', web: 'ui-rounded, "Arial Rounded MT Bold", system-ui' };
const FLAT: ViewStyle = { shadowOpacity: 0, elevation: 0 };
const soft = (color: string, o: number, r: number, y: number): ViewStyle => ({ shadowColor: color, shadowOpacity: o, shadowRadius: r, shadowOffset: { width: 0, height: y }, elevation: Math.round(r / 4) });
const title = (align: 'left' | 'center', s: TextStyle, bar: string | null = null): HeaderLook => ({ align, title: s, bar });
/** The design's heading letters, or the phone's own. */
export const headFont = (d: unknown): string | undefined => (isEleven(d) ? ELEVEN[d].font?.[require('react-native').Platform.select({ ios: 'ios', android: 'android', default: 'web' }) as keyof Font] : undefined);
const tail = (r: number, t: number, me: boolean): ViewStyle => ({ borderRadius: r, ...(me ? { borderBottomRightRadius: t } : { borderBottomLeftRadius: t }) });
const top = (cover: ViewStyle, o: Partial<ProfileLook> = {}): ProfileLook => ({ cover, nameOnCover: false, statTiles: false, sheet: null, center: false, ...o });
const row = (card: ViewStyle, avatar: number, lines = 1, o: Partial<ChatRowLook> = {}): ChatRowLook => ({ list: undefined, cell: undefined, card, side: undefined, avatar, lines, ...o });
const move = (ms: number, bounce: number, speed: number, rise: number, slide: number, popFrom: number, depth = false): MotionStyle => ({ ms, bounce, speed, rise, slide, popFrom, depth });
const first = (night: [string, string], hero: string[], heroRadius: number, accent: string, o: Partial<AuthLook> = {}): AuthLook => ({ night, hero, heroRadius, blobs: null, align: 'left', moji: false, kicker: true, accent, ...o });
const form = (panel: AuthLayout['panel'], radius: number, o: Partial<AuthLayout> = {}): AuthLayout => ({ panel, lift: 0, seg: { height: 50, borderRadius: radius }, copyFirst: false, center: false, points: null, ...o });
const line = (c: string): ViewStyle => ({ ...FLAT, borderWidth: 0, borderBottomWidth: 1, borderColor: c, borderRadius: 0, backgroundColor: 'transparent', paddingHorizontal: 0 });

const none: ViewStyle = { ...FLAT, borderWidth: 0, backgroundColor: 'transparent' };
/** Chips as plain words with a line under the chosen one. */
const words = (r: number, rule: (p: Pal) => string, bar: (p: Pal) => ViewStyle) => (p: Pal): Controls => ({ r, bar: bar(p), onInk: true, chip: { borderWidth: 0, borderBottomWidth: 2, borderRadius: 0, paddingHorizontal: 6, backgroundColor: 'transparent', borderColor: 'transparent' }, on: { backgroundColor: 'transparent', borderColor: rule(p) } });
const solid = (r: number, chip: (p: Pal) => ViewStyle, bar: (p: Pal) => ViewStyle) => (p: Pal): Controls => ({ r, bar: bar(p), onInk: false, chip: { borderRadius: r, ...chip(p) }, on: { backgroundColor: p.main, borderColor: p.main } });

export const ELEVEN: Record<Eleven, ElevenLook> = {
  // Still: air and thin lines. No boxes; pictures stand on their own.
  still: { ctl: words(0, p => p.main, () => ({ ...none, paddingHorizontal: 0 })),
    home: { before: ['hello', 'tabs'], hello: { fontSize: 36, lineHeight: 42, fontWeight: '300', letterSpacing: -1.2 }, box: () => ({ paddingTop: 28, paddingBottom: 26, paddingRight: 90 }) },
    card: d => ({ ...FLAT, borderWidth: 0, borderTopWidth: 1, borderRadius: 0, borderColor: d ? '#38504A' : '#C6D3CF', backgroundColor: 'transparent' }), bubble: (me, d) => ({ borderRadius: 2, ...(me ? {} : { borderWidth: 1, borderColor: d ? '#364653' : '#B3C0C8' }) }),
    header: title('left', { fontWeight: '400', letterSpacing: -0.6 }), face: 0.03, profile: () => top({ height: 150, marginLeft: 64, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }), chatRow: d => row({ ...line(d ? '#364653' : '#B3C0C8'), paddingVertical: 18 }, 44, 1),
    motion: move(420, 0, 8, 0, 0, 1), auth: first(['#0F1C1A', '#12302B'], ['#12302B', '#1F5A50'], 0, '#CFE6DF'), form: form('edge', 0, { copyFirst: true }) },
  // Front Row: the picture fills the screen, everything else floats on it.
  frontrow: { ctl: solid(27, () => ({ borderWidth: 0 }), () => ({ ...none, paddingHorizontal: 0 })),
    home: { before: ['tabs'], hello: { fontSize: 44, lineHeight: 46, fontWeight: '900', letterSpacing: -2 } },
    card: d => ({ ...FLAT, borderWidth: 0, borderRadius: 28, backgroundColor: d ? '#161D52' : '#EEF1FF' }), bubble: me => tail(26, 26, me), header: title('left', { fontWeight: '900', letterSpacing: -1 }), face: null,
    profile: () => top({ height: 360, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }, { nameOnCover: true }), chatRow: d => row({ ...FLAT, borderWidth: 0, borderRadius: 30, padding: 16, backgroundColor: d ? '#0B3D33' : '#CDF1E3' }, 64, 2),
    motion: move(260, 9, 18, 40, 0, 0.9, true), auth: first(['#0A0F35', '#161D52'], ['#2F45F5', '#0A0F35'], 30, '#FF8A8A', { blobs: ['#2F45F5', '#D02A2A'] }), form: form('card', 26, { lift: 30 }) },
  // Monsoon Glass: wet glass over a soft ground.
  monsoon: { ctl: solid(26, () => ({ borderColor: 'rgba(255,255,255,0.7)' }), () => ({ borderRadius: 30, borderColor: 'rgba(255,255,255,0.7)' })),
    home: { before: ['hello', 'blinks', 'tabs'], hello: { fontSize: 24, fontWeight: '500', textAlign: 'center' }, box: p => ({ borderRadius: 28, padding: 18, marginBottom: 16, borderWidth: 1, borderColor: 'rgba(255,255,255,0.7)', backgroundColor: p.surface + '99' }) },
    card: d => ({ borderWidth: 1, borderRadius: 24, borderColor: d ? 'rgba(255,255,255,0.2)' : 'rgba(255,255,255,0.9)', backgroundColor: d ? 'rgba(20,55,68,0.62)' : 'rgba(255,255,255,0.6)', ...soft('#0A232B', d ? 0 : 0.1, 18, 8) }),
    ground: d => (d ? ['#0A1D27', '#103440', '#0B2230'] : ['#BFDCD8', '#DCEBE8', '#C5D9E2']), bubble: (me, d) => ({ ...tail(22, 6, me), ...(me ? {} : { borderWidth: 1, borderColor: d ? 'rgba(255,255,255,0.22)' : 'rgba(255,255,255,0.95)' }) }),
    header: title('center', { fontWeight: '500', letterSpacing: 0 }), face: null, profile: d => top({ height: 230, borderBottomLeftRadius: 40, borderBottomRightRadius: 40 }, { center: true, sheet: { marginHorizontal: 14, padding: 16, borderRadius: 28, backgroundColor: d ? 'rgba(18,46,58,0.94)' : 'rgba(255,255,255,0.86)' } }),
    chatRow: d => row({ borderWidth: 1, borderRadius: 26, padding: 13, borderColor: d ? 'rgba(255,255,255,0.18)' : 'rgba(255,255,255,0.9)', backgroundColor: d ? 'rgba(36,27,74,0.75)' : 'rgba(255,255,255,0.66)' }, 52, 1),
    motion: move(340, 6, 9, 18, 12, 0.86), auth: first(['#0A1D27', '#122E3A'], ['#0B5F64', '#0A1D27'], 36, '#7FE0D6', { align: 'center', blobs: ['#0B5F64', '#4F35A8'] }), form: form('card', 25, { center: true }) },
  // Orbit: people go round you; circles and one cut corner.
  orbit: { ctl: solid(4, () => ({ borderTopRightRadius: 18, borderBottomLeftRadius: 18, borderWidth: 1.5 }), () => ({ ...FLAT, borderRadius: 4, borderTopRightRadius: 28, borderBottomLeftRadius: 28, borderWidth: 1.5 })),
    home: { before: ['blinks', 'hello', 'tabs'], hello: { fontSize: 30, fontWeight: '800', letterSpacing: -0.8 }, box: () => ({ marginTop: 18, marginBottom: 4, paddingLeft: 16, borderLeftWidth: 5, borderColor: '#FF7A1A' }) },
    card: d => ({ ...FLAT, borderWidth: 1.5, borderRadius: 4, borderTopRightRadius: 34, borderBottomLeftRadius: 34, borderColor: d ? '#4A3DA0' : '#A9A0E0' }), bubble: me => ({ borderRadius: 4, ...(me ? { borderTopLeftRadius: 24, borderBottomRightRadius: 24 } : { borderTopRightRadius: 24, borderBottomLeftRadius: 24 }) }),
    header: title('left', { fontWeight: '800', letterSpacing: -0.4 }, '#FF7A1A'), face: null, profile: () => top({ height: 210, marginHorizontal: 36, borderRadius: 120, borderBottomLeftRadius: 120, borderBottomRightRadius: 120 }, { center: true }),
    chatRow: d => row({ ...FLAT, borderWidth: 1.5, borderRadius: 4, borderTopRightRadius: 30, borderBottomLeftRadius: 30, padding: 12, borderColor: d ? '#1F5A6C' : '#8CC0CF' }, 56, 1),
    motion: move(380, 12, 11, 0, 46, 0.5), auth: first(['#100A36', '#20185A'], ['#5B2EE0', '#B80F78', '#100A36'], 4, '#FFA04D', { blobs: ['#5B2EE0', '#FF7A1A'] }), form: form(null, 4) },
  // The Sunday Loop: a weekend magazine. Serif headlines, ruled lines.
  sunday: { ctl: words(0, p => p.ink, p => ({ ...none, borderRadius: 0, borderBottomWidth: 1, borderColor: p.ink, paddingHorizontal: 0 })),
    home: { before: ['hello', 'tabs'], hello: { fontSize: 40, lineHeight: 44, fontWeight: '400', letterSpacing: -1.4, textAlign: 'center', fontFamily: 'head' }, box: p => ({ paddingVertical: 14, marginBottom: 12, borderTopWidth: 1, borderBottomWidth: 4, borderColor: p.ink }) },
    card: d => ({ ...FLAT, borderWidth: 0, borderTopWidth: 3, borderBottomWidth: 1, borderRadius: 0, borderColor: d ? '#F3F5FF' : '#111F4D', backgroundColor: 'transparent' }), bubble: (me, d) => ({ borderRadius: 0, ...(me ? {} : { borderLeftWidth: 3, borderColor: d ? '#FFC2D3' : '#7C1741' }) }),
    header: title('center', { fontWeight: '400', letterSpacing: -0.8 }), face: 0, profile: () => top({ height: 280, marginHorizontal: 20, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }, { nameOnCover: true }), chatRow: d => row({ ...line(d ? '#6A3048' : '#D3A4B3'), paddingVertical: 14 }, 58, 2),
    motion: move(460, 0, 7, 26, 0, 1), font: SERIF, auth: first(['#0B1330', '#111F4D'], ['#111F4D', '#B3154F'], 0, '#FF85AB', { align: 'center' }), form: form('edge', 0, { copyFirst: true, center: true }) },
  // Sticker Book: peeled stickers on a page, a little crooked.
  sticker: { ctl: solid(16, () => ({ borderWidth: 3, borderColor: '#FFFFFF' }), () => ({ borderRadius: 24, borderWidth: 4, borderColor: '#FFFFFF', transform: [{ rotate: '-0.8deg' }] })),
    home: { before: ['hello', 'quick', 'tabs'], hello: { fontSize: 25, fontWeight: '800', color: '#2A1657', fontFamily: 'head' }, box: () => ({ alignSelf: 'flex-start', backgroundColor: '#FFD84D', borderWidth: 4, borderColor: '#FFFFFF', borderRadius: 22, paddingHorizontal: 18, paddingVertical: 12, marginTop: 4, marginBottom: 18, transform: [{ rotate: '-2deg' }] }) },
    card: d => ({ borderWidth: 4, borderColor: d ? '#4B3584' : '#FFFFFF', borderRadius: 26, ...soft('#2A1657', d ? 0.5 : 0.2, 10, 6) }), bubble: (me, d) => ({ ...tail(24, 4, me), borderWidth: 3, borderColor: d ? '#2F6053' : '#FFFFFF', transform: [{ rotate: me ? '0.6deg' : '-0.6deg' }] }),
    header: title('left', { fontWeight: '800', letterSpacing: -0.4 }), face: 0.36, profile: () => top({ height: 190, marginHorizontal: 18, borderRadius: 28, borderBottomLeftRadius: 28, borderBottomRightRadius: 28, transform: [{ rotate: '-1.5deg' }] }, { statTiles: true }),
    chatRow: d => row({ borderWidth: 4, borderColor: d ? '#2F6053' : '#FFFFFF', borderRadius: 24, padding: 12, ...soft('#12382F', d ? 0.4 : 0.16, 8, 5) }, 54, 1), motion: move(300, 18, 20, 12, 60, 0.4), font: ROUNDED,
    auth: first(['#20124A', '#2D1B5C'], ['#6A35EA', '#C81F45'], 28, '#FFD84D', { moji: true, blobs: ['#6A35EA', '#FFD84D'] }), form: form('card', 22, { lift: 18 }) },
  // Night Raga: a dim hall, gold lines, the bar stands at the side.
  raga: { ctl: words(3, () => '#C08A3A', () => ({ ...none, borderRadius: 0, borderBottomWidth: 1, borderColor: '#C08A3A', paddingHorizontal: 0 })),
    home: { before: ['hello', 'tabs'], hello: { fontSize: 34, lineHeight: 39, fontWeight: '400', letterSpacing: -0.6, fontFamily: 'head' }, box: () => ({ paddingTop: 10, paddingBottom: 20 }) },
    card: d => ({ ...FLAT, borderWidth: 1, borderRadius: 3, borderColor: d ? '#6A4259' : '#C5ADC2' }), ground: d => (d ? ['#25101F', '#301527', '#1C0C18'] : ['#F3EEF3', '#F8F2F4', '#EEE6EE']), bubble: (me, d) => ({ borderRadius: 3, ...(me ? {} : { borderWidth: 1, borderColor: d ? '#42477A' : '#A7ADC8' }) }),
    header: title('left', { fontWeight: '400', letterSpacing: -0.4 }, '#C08A3A'), face: 0.04, profile: () => top({ height: 320, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }, { nameOnCover: true }), chatRow: d => row({ ...line(d ? '#42477A' : '#A7ADC8'), paddingVertical: 15 }, 50, 2),
    motion: move(620, 0, 6, 0, 18, 1.0, true), font: { ios: 'Didot', android: 'serif', web: 'Didot, "Bodoni 72", Georgia, serif' }, auth: first(['#1C0C18', '#25101F'], ['#7A4D12', '#25101F'], 3, '#E0B45F'), form: form('edge', 3) },
  // In the Loop: one ribbon, one button that opens everything, a deck you turn.
  intheloop: { ctl: solid(30, () => ({ borderWidth: 0 }), () => ({ ...FLAT, borderRadius: 40, borderWidth: 0 })),
    home: { before: ['tabs'], hello: { fontSize: 28, fontWeight: '700', textAlign: 'center', fontFamily: 'head' } },
    card: d => ({ ...FLAT, borderWidth: 0, borderRadius: 32, backgroundColor: d ? '#0E2F66' : '#F4FBFF' }), bubble: me => tail(30, 12, me), header: title('center', { fontWeight: '600', letterSpacing: -0.7 }), face: null,
    profile: () => top({ height: 220, marginHorizontal: 24, borderRadius: 110, borderBottomLeftRadius: 110, borderBottomRightRadius: 110 }, { center: true, statTiles: true }), chatRow: d => row({ ...FLAT, borderWidth: 0, borderRadius: 40, padding: 10, paddingRight: 20, backgroundColor: d ? '#2B2150' : '#F5F2FC' }, 60, 1),
    motion: move(420, 10, 9, 0, 70, 0.7), font: { ios: 'Futura', android: 'sans-serif-medium', web: 'Futura, "Century Gothic", sans-serif' }, auth: first(['#06204D', '#0E2F66'], ['#0D4AA8', '#C01350'], 40, '#FFD54A', { align: 'center', blobs: ['#0D4AA8', '#FF5C8A'] }), form: form('card', 30, { center: true }) },
  // Yours Truly: a board of blocks, with the next useful thing on the bar.
  yours: { ctl: solid(12, () => ({ borderWidth: 0 }), () => ({ ...FLAT, borderRadius: 18, borderWidth: 0 })),
    home: { before: ['hello', 'stats', 'quick', 'tabs'], hello: { fontSize: 30, fontWeight: '700', fontFamily: 'head' }, box: () => ({ marginBottom: 12 }) },
    card: d => ({ ...FLAT, borderWidth: 0, borderRadius: 20, backgroundColor: d ? '#1A3022' : '#FFFFFF' }), bubble: me => tail(16, 4, me), header: title('left', { fontWeight: '700', letterSpacing: -0.2 }), face: 0.3,
    profile: () => top({ height: 170, marginHorizontal: 16, borderRadius: 20, borderBottomLeftRadius: 20, borderBottomRightRadius: 20 }, { statTiles: true }),
    chatRow: d => row({ ...FLAT, borderWidth: 0, borderRadius: 18, flexDirection: 'column', alignItems: 'stretch', padding: 14, minHeight: 140, backgroundColor: d ? '#20232F' : '#FFFFFF' }, 50, 2, { list: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between' }, cell: { width: '48.5%' }, side: { position: 'absolute', top: 14, right: 14 } }),
    motion: move(240, 5, 20, 8, 0, 0.9), font: { ios: 'Avenir Next Condensed', android: 'sans-serif-condensed', web: '"Avenir Next Condensed", "Avenir Next", sans-serif' }, auth: first(['#0F2115', '#1A3022'], ['#1C7C3C', '#0F2115'], 20, '#FFD45C'), form: form('card', 14, { copyFirst: true }) },
  // Boardroom: for work. Tight rows, straight lines, nothing that moves without a reason.
  boardroom: { ctl: words(6, p => p.main, p => ({ ...none, borderRadius: 0, borderBottomWidth: 1, borderColor: p.line, paddingHorizontal: 0, marginBottom: 10 })),
    home: { before: ['stats', 'tabs'], hello: { fontSize: 17, fontWeight: '700' } },
    card: d => ({ ...FLAT, borderWidth: 1, borderRadius: 6, borderColor: d ? '#33456A' : '#CCD5E3' }), bubble: (me, d) => ({ borderRadius: 6, ...(me ? {} : { borderWidth: 1, borderColor: d ? '#2F5549' : '#C5D8D2' }) }), header: title('left', { fontWeight: '700', letterSpacing: -0.6 }), face: 0.12,
    profile: () => top({ height: 96, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }, { statTiles: true }), chatRow: d => row({ ...line(d ? '#2F5549' : '#C5D8D2'), paddingVertical: 9 }, 38, 1), motion: move(140, 0, 26, 4, 8, 0.98), auth: first(['#0D1830', '#172544'], ['#0C1C3A', '#1C4ED8'], 6, '#8FB0FF'), form: form('card', 6, { copyFirst: true }) },
  // Atrium: a calm building. Coloured hall above, a light sheet below.
  atrium: { ctl: solid(12, () => ({ borderWidth: 0 }), () => ({ ...FLAT, borderWidth: 0, borderRadius: 16 })),
    home: { before: ['hello', 'blinks', 'tabs'], light: true, hello: { fontSize: 27, fontWeight: '600', color: '#FFFFFF' }, box: p => ({ marginHorizontal: -20, marginBottom: 20, paddingHorizontal: 24, paddingTop: 26, paddingBottom: 30, backgroundColor: '#27506B', borderBottomLeftRadius: 30, borderBottomRightRadius: 30 }) },
    card: d => ({ borderWidth: 0, borderRadius: 20, ...soft('#1D2F3D', d ? 0.3 : 0.08, 20, 6) }), bubble: me => tail(20, 6, me), ground: d => (d ? ['#0C151C', '#15222C', '#15222C'] : ['#DCE6EC', '#F6F8F9', '#F6F8F9']), header: title('left', { fontWeight: '500', letterSpacing: -0.2 }), face: null,
    profile: d => top({ height: 200, borderBottomLeftRadius: 0, borderBottomRightRadius: 0 }, { sheet: { paddingTop: 4, borderTopLeftRadius: 30, borderTopRightRadius: 30, backgroundColor: d ? '#15222C' : '#F6F8F9' } }), chatRow: d => row({ borderWidth: 0, borderRadius: 20, padding: 14, ...soft('#2A2540', d ? 0.3 : 0.07, 14, 4) }, 48, 1),
    motion: move(280, 2, 13, 14, 0, 0.95), auth: first(['#0C151C', '#203140'], ['#27506B', '#15222C'], 24, '#9ECBE4'), form: form('card', 18, { lift: 24 }) },
};
