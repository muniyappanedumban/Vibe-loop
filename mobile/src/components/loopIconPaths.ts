// The icons of the LoopVib look (owner's package, newest pattern of 27 Dec): line icons on a 24 grid. Icon and ChatIcon draw them while features.loopLook is on
// (looked up once at start-up, like the colours); names that are only here may be used by any page and are always drawn from here.
// One text per icon, its parts split by |: a path, "c x y r" a circle, "r x y w h corner" a box; a dot in front = filled.
export const LOOP_ICONS = {
  percent: 'M6 18 18 6|c 7.5 7.5 2.5|c 16.5 16.5 2.5', map: 'M9 4 3.5 6.5v13L9 17l6 3 5.5-2.5v-13L15 7z|M9 4v13M15 7v13', levels: 'M5 19v-5M12 19V9M19 19V5', swap: 'M4 8h14l-4-4M20 16H6l4 4', edit: 'M4 20l1-4.5L16.5 4 20 7.5 8.5 19z|M14 6.5 17.5 10',
  copy: 'r 8 8 12 12 2.5|M16 8V6.5A2.5 2.5 0 0 0 13.5 4h-7A2.5 2.5 0 0 0 4 6.5v7A2.5 2.5 0 0 0 6.5 16H8', dots: '.c 5 12 1.8|.c 12 12 1.8|.c 19 12 1.8', tag: 'M4 12.5V5.5A1.5 1.5 0 0 1 5.5 4h7L20 11.5 12.5 20z|c 8.5 8.5 1.3', sliders: 'M4 7h9M17 7h3M4 17h3M11 17h9|c 15 7 2|c 9 17 2',
  home: 'M4 11 12 4l8 7v8a1 1 0 0 1-1 1h-4v-6H9v6H5a1 1 0 0 1-1-1z', find: 'c 11 11 6.5|m16 16 4.5 4.5', plus: 'M12 5v14M5 12h14', video: 'r 3 6 13 12 2.5|m16 10.5 5-3v9l-5-3', chat: 'M4 6.5A2.5 2.5 0 0 1 6.5 4h11A2.5 2.5 0 0 1 20 6.5v7a2.5 2.5 0 0 1-2.5 2.5H11l-5 4v-4A2 2 0 0 1 4 14z',
  bell: 'M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20.5h4', user: 'c 12 8 4|M4.5 20c.8-4 3.8-6 7.5-6s6.7 2 7.5 6', users: 'c 9 8.5 3.5|M2.5 19.5c.6-3.5 3.3-5.5 6.5-5.5s5.9 2 6.5 5.5|M16 5.3a3.5 3.5 0 0 1 0 6.4M18 14.5c2 .7 3.2 2.5 3.5 5',
  gear: 'c 12 12 3|M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8M16.6 16.6l1.8 1.8M18.4 5.6l-1.8 1.8M7.4 16.6l-1.8 1.8', back: 'M14.5 5 8 12l6.5 7', next: 'M9.5 5 16 12l-6.5 7', down: 'm6 9.5 6 6 6-6', up: 'm6 14.5 6-6 6 6', more: '.c 5.5 12 1.3|.c 12 12 1.3|.c 18.5 12 1.3',
  menu: 'M4 7h16M4 12h16M4 17h16', x: 'm6 6 12 12M18 6 6 18', check: 'm5 12.5 4.5 4.5L19 7.5', send: 'M4 12 20 4.5 15.5 20l-3.5-6.5zM12 13.5l8-9', mic: 'r 9 3.5 6 11 3|M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3',
  camera: 'M4 8.5A1.5 1.5 0 0 1 5.5 7H8l1.5-2.5h5L16 7h2.5A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z|c 12 13 3.5', image: 'r 3.5 4.5 17 15 2.5|c 8.5 9.5 1.7|m4 17.5 5-4.5 3.5 3 3.5-3.5 4.5 4', text: 'M5 7V5h14v2M12 5v14M9.5 19h5',
  pen: 'M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM13.5 7l3.5 3.5', vibe: 'M9.86 4.69A7.6 7.6 0 1 0 19.15 9.39|.c 12 12 2.7', share: 'M12 15V4M8 7.5 12 3.5l4 4M5 12v6.5A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5V12', save: 'M6.5 4h11v16L12 15.5 6.5 20z',
  lock: 'r 5 10.5 14 9.5 2.5|M8 10.5V8a4 4 0 0 1 8 0v2.5', shield: 'M12 3.5 19 6v5.5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6z', globe: 'c 12 12 8.5|M3.5 12h17M12 3.5c2.5 2.5 3.5 5.5 3.5 8.5s-1 6-3.5 8.5c-2.5-2.5-3.5-5.5-3.5-8.5s1-6 3.5-8.5z',
  sun: 'c 12 12 4|M12 3v1.5M12 19.5V21M3 12h1.5M19.5 12H21M5.6 5.6l1 1M17.4 17.4l1 1M18.4 5.6l-1 1M6.6 17.4l-1 1', moon: 'M19.5 14A8 8 0 0 1 10 4.5a8 8 0 1 0 9.5 9.5z', spark: 'M12 3.5c.8 5 3.2 7.5 8.5 8.5-5.3 1-7.7 3.5-8.5 8.5-.8-5-3.2-7.5-8.5-8.5 5.3-1 7.7-3.5 8.5-8.5z',
  flow: 'r 3.5 4 6 5 1.5|r 14.5 4 6 5 1.5|r 9 15 6 5 1.5|M6.5 9v2.5h11V9M12 11.5V15', chart: 'M4 4v16h16M8.5 16v-4M12.5 16V8M16.5 16v-6', trend: 'M4 17l5.5-6 3.5 3.5L20 7M15 7h5v5', target: 'c 12 12 8.5|c 12 12 4.5|.c 12 12 1.2',
  megaphone: 'M4 10v4h3l8 4.5v-13L7 10zM18 9.5a3.5 3.5 0 0 1 0 5M8 14l1.5 5h2.5', wallet: 'r 3.5 6 17 13 2.5|M3.5 10h17M15.5 14.5h2', card: 'r 3 5.5 18 13 2.5|M3 10h18M6.5 15h4', receipt: 'M6 3.5h12v17l-2.5-1.5L13 20.5l-2-1.5-2.5 1.5L6 19zM9 8.5h6M9 12.5h6',
  refund: 'M9 5 4.5 9.5 9 14M4.5 9.5H15a5 5 0 0 1 0 10h-4', calendar: 'r 4 5.5 16 14.5 2.5|M4 10h16M8.5 3.5v4M15.5 3.5v4', clock: 'c 12 12 8.5|M12 7.5V12l3 2', folder: 'M3.5 7A1.5 1.5 0 0 1 5 5.5h4l2 2.5h8A1.5 1.5 0 0 1 20.5 9.5v8A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z',
  file: 'M6.5 3.5h7L18 8v12.5H6.5zM13.5 3.5V8H18', layers: 'm12 4 8.5 4.5L12 13 3.5 8.5zM4 12.5l8 4.5 8-4.5M4 16l8 4.5 8-4.5', grid: 'r 4 4 6.5 6.5 1.5|r 13.5 4 6.5 6.5 1.5|r 4 13.5 6.5 6.5 1.5|r 13.5 13.5 6.5 6.5 1.5', list: 'M9 6.5h11M9 12h11M9 17.5h11|.c 5 6.5 1.2|.c 5 12 1.2|.c 5 17.5 1.2',
  board: 'r 4 4.5 4.5 15 1.5|r 10 4.5 4.5 10 1.5|r 16 4.5 4.5 12.5 1.5', filter: 'M4 6h16M7 12h10M10 18h4', sort: 'M8 5v14M4.5 15.5 8 19l3.5-3.5M16 19V5M12.5 8.5 16 5l3.5 3.5', trash: 'M5 7h14M9.5 7V4.5h5V7M7 7l1 13h8l1-13M10.5 11v5.5M13.5 11v5.5',
  undo: 'M8.5 5 4.5 9l4 4M4.5 9H14a5.5 5.5 0 0 1 0 11H9', refresh: 'M19.5 11a7.5 7.5 0 0 0-13.5-3.5L4.5 9.5M4.5 5v4.5H9M4.5 13a7.5 7.5 0 0 0 13.5 3.5l1.5-2M19.5 19v-4.5H15', download: 'M12 4v11M8 11.5l4 4 4-4M5 19.5h14', upload: 'M12 15.5V4.5M8 8.5l4-4 4 4M5 19.5h14',
  link: 'M10 14a4 4 0 0 0 5.7 0l3-3A4 4 0 0 0 13 5.3l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1', eye: 'M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z|c 12 12 3',
  eyeoff: 'M4 4l16 16M9.5 5.8A9 9 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a16 16 0 0 1-2.7 3.3M6 7.5A15.5 15.5 0 0 0 2.5 12S6 18.5 12 18.5a9 9 0 0 0 4-.9', play: 'M7 4.5v15l12.5-7.5z', pause: 'M8 5v14M16 5v14', sound: 'M4 9.5v5h3.5l5 4v-13l-5 4zM16 9a4.5 4.5 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11',
  mute: 'M4 9.5v5h3.5l5 4v-13l-5 4zM16.5 9.5l5 5M21.5 9.5l-5 5', wave: 'M3.5 12h1.5M7 8v8M10.5 5v14M14 8.5v7M17.5 6.5v11M20.5 11v2', crop: 'M7 3v14h14M3 7h14v14', wand: 'M4 20 15 9M13 7l4 4M17.5 3v3M16 4.5h3M20 10v2M19 11h2M9.5 3.5v2M8.5 4.5h2',
  body: 'c 12 5 2.2|M5 9.5l7 1.5 7-1.5M12 11v4l-3.5 6M12 15l3.5 6', cube: 'm12 3.5 7.5 4v9l-7.5 4-7.5-4v-9zM4.5 7.5l7.5 4 7.5-4M12 11.5v9', cpu: 'r 6.5 6.5 11 11 2|r 10 10 4 4 1|M9.5 3.5v3M14.5 3.5v3M9.5 17.5v3M14.5 17.5v3M3.5 9.5h3M3.5 14.5h3M17.5 9.5h3M17.5 14.5h3',
  db: 'M4.5 6.5c0-1.7 3.4-3 7.5-3s7.5 1.3 7.5 3-3.4 3-7.5 3-7.5-1.3-7.5-3zM4.5 6.5v11c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-11M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3', code: 'm8.5 7-5 5 5 5M15.5 7l5 5-5 5M13.5 5l-3 14', terminal: 'r 3.5 5 17 14 2.5|m7.5 10 3 2.5-3 2.5M13 15.5h4',
  key: 'c 8 15.5 4|m11 12.5 8.5-8.5M16 7.5l3 3', plug: 'M9 3.5V8M15 3.5V8M6.5 8h11v3.5a5.5 5.5 0 0 1-11 0zM12 17v4', help: 'c 12 12 8.5|M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .8-1 1.7|.c 12 16.5 1', info: 'c 12 12 8.5|M12 11v5.5|.c 12 7.8 1', warn: 'M12 4 21 19.5H3zM12 10v4.5|.c 12 17 .9',
  ok: 'c 12 12 8.5|m8 12.5 2.7 2.7L16 9.5', stop: 'c 12 12 8.5|m8.5 8.5 7 7M15.5 8.5l-7 7', star: 'm12 4 2.5 5.2 5.5.8-4 4 1 5.7-5-2.7-5 2.7 1-5.7-4-4 5.5-.8z',
  lamp: 'M12 3.5c1 2 2.2 2.9 2.2 4.7A2.2 2.2 0 0 1 12 10.5a2.2 2.2 0 0 1-2.2-2.3c0-1.8 1.2-2.7 2.2-4.7zM3.5 13h17c-.5 4.5-4 7-8.5 7s-8-2.5-8.5-7z', palette: 'M12 3.5a8.5 8.5 0 1 0 0 17c1.5 0 2-1 1.5-2-.7-1.5.3-3 2-3h2a3 3 0 0 0 3-3c0-5-3.8-9-8.5-9z|.c 7.7 11.5 1.1|.c 10.5 7.7 1.1|.c 15 8 1.1',
  ruler: 'M3.5 15.5l12-12 5 5-12 12zM7 12l2 2M10 9l2 2M13 6l2 2', phone: 'r 7 3 10 18 2.5|M11 18h2', tablet: 'r 4.5 3 15 18 2.5|M11 18h2', desktop: 'r 3 4.5 18 12 2|M9 20h6M12 16.5V20', building: 'M5 20.5v-16h9v16M14 9.5h5v11M3.5 20.5h17M8 8h3M8 12h3M8 16h3',
  book: 'M4.5 5h5A2.5 2.5 0 0 1 12 7.5V20a2 2 0 0 0-2-1.5H4.5zM19.5 5h-5A2.5 2.5 0 0 0 12 7.5V20a2 2 0 0 1 2-1.5h5.5z', history: 'M4 12a8 8 0 1 0 2.5-5.8L4 8.5M4 4v4.5h4.5M12 8v4.5l3 2', branch: 'c 7 5.5 2|c 7 18.5 2|c 17 8.5 2|M7 7.5v9M17 10.5c0 3.5-5 3-9.5 5.5',
  flag: 'M5.5 21V4M5.5 5h11l-2 4 2 4h-11', pin: 'M12 21c4.5-5 6.5-8 6.5-11a6.5 6.5 0 0 0-13 0c0 3 2 6 6.5 11z|c 12 10 2.3', phonecall: 'M5 4.5h4l1.5 4.5-2.3 1.7a12 12 0 0 0 5 5l1.8-2.2 4.5 1.5v4a1.5 1.5 0 0 1-1.7 1.5C10.5 20 4 13.5 3.5 6.2A1.5 1.5 0 0 1 5 4.5z',
  drag: '.c 9 6 1.3|.c 15 6 1.3|.c 9 12 1.3|.c 15 12 1.3|.c 9 18 1.3|.c 15 18 1.3', rows: 'r 4 4.5 16 6 1.5|r 4 13.5 16 6 1.5', side: 'r 3.5 4.5 17 15 2.5|M9.5 4.5v15',
  wifi: 'M4 4l16 16M8.5 15.5a5 5 0 0 1 7 0M5.5 12a10 10 0 0 1 4-2.3M18.5 12a10 10 0 0 0-3.5-2.2M2.5 8.7A15 15 0 0 1 6 6.5M21.5 8.7A14.5 14.5 0 0 0 11 5.5|.c 12 19 1.1', shop: 'M4 9.5 5.5 4.5h13L20 9.5M4 9.5a2.7 2.7 0 0 0 5.3 0 2.7 2.7 0 0 0 5.4 0 2.7 2.7 0 0 0 5.3 0M5.5 12.5v7h13v-7M10 19.5v-4h4v4',
  minus: 'M5 12h14', crown: 'M4 17 3 7l5 4 4-6 4 6 5-4-1 10z|M5 20h14', cards: 'M4 7h9v13H4z|M9 4h11v13h-4', gift: 'M4 11h16v9H4z|M3 7h18v4H3z|M12 7v13|M12 7C8 7 7 3 9.5 3S12 7 12 7s0-4 2.5-4S16 7 12 7',
} as const;
export type LoopIconName = keyof typeof LOOP_ICONS;
/** Our names whose drawing has another name in the set. A name that is in neither list keeps its own drawing, in the same plain line. */
const GLOW_TWIN: Record<string, LoopIconName> = { search: 'find', close: 'x', chevron: 'next', film: 'video', library: 'grid', graph: 'branch', archive: 'folder', bookmark: 'save', comment: 'chat', cash: 'card' };
/** In Hush some words mean another thing: phone is a call, pin holds a message, wave is a hand. */
const HUSH_TWIN: Record<string, LoopIconName | null> = { chats: 'chat', friends: 'users', me: 'user', vibes: 'vibe', search: 'find', close: 'x', phone: 'phonecall', board: 'megaphone', tune: 'sliders', poll: 'chart', pin: null, wave: null };
const has = (n: string): n is LoopIconName => Object.prototype.hasOwnProperty.call(LOOP_ICONS, n);
export const loopIcon = (name: string, hush = false): string | null => {
  const t = hush ? HUSH_TWIN[name] : GLOW_TWIN[name]; if (t === null) return null;
  return t ? LOOP_ICONS[t] : has(name) ? LOOP_ICONS[name] : null;
};
export type LoopPart = { at: 'path'; d: string; full: boolean } | { at: 'circle'; n: number[]; full: boolean } | { at: 'box'; n: number[]; full: boolean };
const SEEN = new Map<string, LoopPart[]>();
/** The parts to draw. Kept, because the same few icons are drawn hundreds of times. */
export function loopParts(text: string): LoopPart[] {
  let p = SEEN.get(text); if (p) return p;
  p = text.split('|').map(d => { const full = d[0] === '.', q = full ? d.slice(1) : d, n = q.slice(2).split(' ').map(Number); return q.startsWith('c ') ? { at: 'circle', n, full } : q.startsWith('r ') ? { at: 'box', n, full } : { at: 'path', d: q, full }; });
  SEEN.set(text, p); return p;
}
