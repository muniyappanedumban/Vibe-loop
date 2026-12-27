import { LOOP_FOR, LOOP_PATH } from './loopIconSet';
import { useFeature } from '../lib/config';
import { LOOP_ICONS, loopIcon, type LoopIconName } from './loopIconPaths';
import { LoopIconParts, loopStroke } from './LoopIcon';
import { loopWorn } from '../theme/skyline';
// Original LoopVib "Glow" icon set — hand-drawn SVG paths on a 24 grid, rendered duotone:
// a crisp rounded stroke over a soft prism-gradient fill, so every icon carries the Glow module's signature light.
import React from 'react';
import { useRtl, DIRECTIONAL } from '../lib/rtl';
import Svg, { Path, Circle, Rect, G, Defs, LinearGradient, Stop } from 'react-native-svg';
import { C, PRISM, ICON } from '../theme/tokens';

export type IconName = OwnIcon | LoopIconName;
type OwnIcon =
  | 'home' | 'loops' | 'plus' | 'library' | 'user' | 'bell' | 'search' | 'back' | 'chevron'
  | 'spark' | 'film' | 'mic' | 'wand' | 'graph' | 'wallet' | 'gear' | 'lock' | 'shield'
  | 'send' | 'check' | 'close' | 'clock' | 'play' | 'pause' | 'scissors' | 'layers' | 'text'
  | 'archive' | 'link' | 'globe' | 'eye' | 'cash' | 'copy' | 'trash' | 'wave' | 'fingerprint'
  | 'star' | 'flag' | 'bulb' | 'download' | 'undo' | 'redo' | 'chat' | 'calendar'
  | 'compass' | 'motion' | 'heart' | 'bookmark' | 'comment' | 'flame' | 'pin' | 'live' | 'users' | 'shop' | 'chart' | 'trophy' | 'smile' | 'book' | 'image' | 'music' | 'camera' | 'palette' | 'hash' | 'gift' | 'bolt' | 'more'
  | 'indiaFlag' | 'adhiyaman' | 'hogenakkal' | 'people' | 'autoplay';   // 19 Dec taglines glyphs

const P: Record<OwnIcon, (c: string) => React.ReactNode> = {
  // 19 Dec taglines: the flag keeps its own colours (saffron, white, India green, navy wheel) whatever colour is asked
  indiaFlag: c => <><Path d="M5 4v17" stroke={c} /><Rect x="6" y="5" width="13" height="3.4" fill="#FF9933" stroke="none" /><Rect x="6" y="8.4" width="13" height="3.4" fill="#FFFFFF" stroke="#E5E7EB" strokeWidth={0.4} /><Rect x="6" y="11.8" width="13" height="3.4" fill="#138808" stroke="none" /><Circle cx="12.5" cy="10.1" r="1.4" stroke="#000080" strokeWidth={0.6} /><Path d="M11.1 10.1h2.8M12.5 8.7v2.8M11.5 9.1l2 2M13.5 9.1l-2 2" stroke="#000080" strokeWidth={0.3} /></>,
  adhiyaman: c => <><Path d="M6 9l2-4 2 3 2-4 2 4 2-3 2 4z" stroke={c} /><Path d="M7 11h10v3.5c0 3-2.4 5.2-5 6.5-2.6-1.3-5-3.5-5-6.5z" stroke={c} /><Path d="M12 12.5v6M10 15h4" stroke={c} /><Path d="M20 4v16M19 6l1-2 1 2" stroke={c} /></>,
  hogenakkal: c => <><Path d="M3 5h7M14 5h7M8 5c0 4 1 7 1 10M12 5c0 4 0 7 0 10M16 5c0 4-1 7-1 10" stroke={c} /><Path d="M5 18.5c2.2-2 11.8-2 14 0-2.2 2-11.8 2-14 0z" stroke={c} /><Path d="M3 21c2-1 4 1 6 0s4 1 6 0 4 1 6 0" stroke={c} /></>,
  people: c => <><Circle cx="8" cy="8" r="2.6" stroke={c} /><Circle cx="16" cy="8" r="2.6" stroke={c} /><Circle cx="12" cy="11" r="2.6" stroke={c} /><Path d="M3.5 19c.4-3 2.2-4.6 4.5-4.6M20.5 19c-.4-3-2.2-4.6-4.5-4.6M7 21c.5-3.4 2.4-5.2 5-5.2s4.5 1.8 5 5.2" stroke={c} /></>,
  autoplay: c => <><Path d="M19.8 12a7.8 7.8 0 1 1-2.5-5.7M18 3v3.6h-3.6" stroke={c} /><Path d="M10.3 9v6l4.7-3z" stroke={c} /></>,
  home: c => <><Path d="M4.5 10.8 12 4.5l7.5 6.3v7.7a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2z" stroke={c} /><Circle cx="12" cy="14.6" r="2.4" stroke={c} /></>,   // round D: a house with the LoopVib sun
  loops: c => <><Circle cx="9" cy="12" r="5" stroke={c} /><Circle cx="15" cy="12" r="5" stroke={c} /></>,
  plus: c => <Path d="M12 5v14M5 12h14" stroke={c} />,
  library: c => <><Rect x="4" y="4" width="7" height="7" rx="2.5" stroke={c} /><Rect x="13" y="4" width="7" height="7" rx="3.5" stroke={c} /><Rect x="4" y="13" width="7" height="7" rx="3.5" stroke={c} /><Rect x="13" y="13" width="7" height="7" rx="2.5" stroke={c} /></>,
  user: c => <><Rect x="8" y="4.5" width="8" height="8" rx="4" stroke={c} /><Path d="M5 20.2c.9-3.4 3.7-5.2 7-5.2s6.1 1.8 7 5.2" stroke={c} /></>,
  bell: c => <><Path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z" stroke={c} /><Path d="M10 20.5h4" stroke={c} /></>,
  search: c => <><Circle cx="10.8" cy="10.8" r="6.3" stroke={c} /><Path d="m15.6 15.6 4.4 4.4M8.3 9.2a2.8 2.8 0 0 1 2.5-1.6" stroke={c} /></>,
  back: c => <Path d="M14.5 5.5 8 12l6.5 6.5" stroke={c} />,
  chevron: c => <Path d="M9.5 5.5 16 12l-6.5 6.5" stroke={c} />,
  spark: c => <Path d="M12 3c.6 4.6 2.4 6.4 7 7-4.6.6-6.4 2.4-7 7-.6-4.6-2.4-6.4-7-7 4.6-.6 6.4-2.4 7-7zM19 16.5c.2 1.4.8 2 2.2 2.2-1.4.2-2 .8-2.2 2.2-.2-1.4-.8-2-2.2-2.2 1.4-.2 2-.8 2.2-2.2z" stroke={c} />,
  film: c => <><Rect x="5" y="3.5" width="14" height="17" rx="3.5" stroke={c} /><Path d="m10.5 9.5 4 2.5-4 2.5z" stroke={c} /></>,
  mic: c => <><Rect x="9" y="3.5" width="6" height="11" rx="3" stroke={c} /><Path d="M6 11.5a6 6 0 0 0 12 0M12 17.5v3" stroke={c} /></>,
  wand: c => <><Path d="m4 20 11-11M13 7l4 4" stroke={c} /><Path d="M18 3v3M16.5 4.5h3M7 4v2M6 5h2" stroke={c} /></>,
  graph: c => <><Circle cx="6" cy="7" r="2.5" stroke={c} /><Circle cx="18" cy="6" r="2.5" stroke={c} /><Circle cx="12" cy="17" r="3" stroke={c} /><Path d="m8 8.5 2.8 6M16.6 8l-3.3 6.4M8.5 7l7-.8" stroke={c} /></>,
  wallet: c => <><Path d="M4 7.5A2.5 2.5 0 0 1 6.5 5H18v3" stroke={c} /><Rect x="4" y="8" width="16" height="11" rx="3" stroke={c} /><Circle cx="16" cy="13.5" r="1.2" stroke={c} /></>,
  gear: c => <><Circle cx="12" cy="12" r="3" stroke={c} /><Path d="M12 3.5v2.2M12 18.3v2.2M3.5 12h2.2M18.3 12h2.2M6 6l1.6 1.6M16.4 16.4 18 18M6 18l1.6-1.6M16.4 7.6 18 6" stroke={c} /></>,
  lock: c => <><Rect x="5" y="10.5" width="14" height="10" rx="3" stroke={c} /><Path d="M8 10.5V8a4 4 0 0 1 8 0v2.5" stroke={c} /></>,
  shield: c => <><Path d="M12 3.5 19 6v5.5c0 4.2-3 7.6-7 9-4-1.4-7-4.8-7-9V6z" stroke={c} /><Path d="m9 12 2 2 4-4" stroke={c} /></>,
  send: c => <Path d="M20 4 3.5 10.5l7 2.5 2.5 7zM10.5 13 20 4" stroke={c} />,
  check: c => <Path d="m5 12.5 4.5 4.5L19 7.5" stroke={c} />,
  close: c => <Path d="M6 6l12 12M18 6 6 18" stroke={c} />,
  clock: c => <><Circle cx="12" cy="12" r="8" stroke={c} /><Path d="M12 7.5V12l3 2" stroke={c} /></>,
  play: c => <Path d="M7.5 5v14l11-7z" stroke={c} />,
  pause: c => <Path d="M8 5v14M16 5v14" stroke={c} />,
  scissors: c => <><Circle cx="6.5" cy="7" r="2.5" stroke={c} /><Circle cx="6.5" cy="17" r="2.5" stroke={c} /><Path d="M8.5 8.5 20 18M8.5 15.5 20 6" stroke={c} /></>,
  layers: c => <><Path d="m12 4 8.5 4.5L12 13 3.5 8.5z" stroke={c} /><Path d="m3.5 12.5 8.5 4.5 8.5-4.5M3.5 16.5 12 21l8.5-4.5" stroke={c} /></>,
  text: c => <Path d="M5 6.5V5h14v1.5M12 5v14M9 19h6" stroke={c} />,
  archive: c => <><Rect x="3.5" y="4.5" width="17" height="5" rx="1.5" stroke={c} /><Path d="M5 9.5v8.5A1.5 1.5 0 0 0 6.5 19.5h11A1.5 1.5 0 0 0 19 18V9.5M10 13.5h4" stroke={c} /></>,
  link: c => <Path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" stroke={c} />,
  globe: c => <><Circle cx="12" cy="12" r="8.5" stroke={c} /><Path d="M3.5 12h17M12 3.5c2.5 2.6 3.5 5.4 3.5 8.5s-1 5.9-3.5 8.5c-2.5-2.6-3.5-5.4-3.5-8.5s1-5.9 3.5-8.5z" stroke={c} /></>,
  eye: c => <><Path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" stroke={c} /><Circle cx="12" cy="12" r="3" stroke={c} /></>,
  cash: c => <><Rect x="3" y="6" width="18" height="12" rx="3" stroke={c} /><Circle cx="12" cy="12" r="2.5" stroke={c} /><Path d="M6.5 9.5v5M17.5 9.5v5" stroke={c} /></>,
  copy: c => <><Rect x="8" y="8" width="12" height="12" rx="3" stroke={c} /><Path d="M16 8V6.5A2.5 2.5 0 0 0 13.5 4h-7A2.5 2.5 0 0 0 4 6.5v7A2.5 2.5 0 0 0 6.5 16H8" stroke={c} /></>,
  trash: c => <Path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13M10 11v5M14 11v5" stroke={c} />,
  wave: c => <Path d="M3 12h2M7 8v8M11 5v14M15 9v6M19 7v10M21 12h0" stroke={c} />,
  fingerprint: c => <Path d="M7 18c1.2-1.8 1.8-3.8 1.8-6a3.2 3.2 0 0 1 6.4 0c0 3-.8 5.6-2.2 8M5 14.5c.4-1 .6-1.8.6-2.5a6.4 6.4 0 0 1 12.8 0c0 1.4-.1 2.7-.4 4M12 12c0 3.2-1 6-3 8.5" stroke={c} />,
  star: c => <Path d="m12 4 2.4 5 5.4.7-4 3.7 1 5.4L12 16.2l-4.8 2.6 1-5.4-4-3.7 5.4-.7z" stroke={c} />,
  flag: c => <Path d="M5.5 21V4.5M5.5 5h11l-2 4 2 4h-11" stroke={c} />,
  bulb: c => <><Path d="M9 17.5h6M10 20.5h4M12 3.5a6 6 0 0 0-3.6 10.8c.5.4.6.9.6 1.5v1.7h6v-1.7c0-.6.2-1.1.6-1.5A6 6 0 0 0 12 3.5z" stroke={c} /></>,
  download: c => <Path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19.5h14" stroke={c} />,
  undo: c => <Path d="M9 7 4.5 11.5 9 16M5 11.5h9a5 5 0 0 1 0 10h-2" stroke={c} />,
  redo: c => <Path d="m15 7 4.5 4.5L15 16M19 11.5h-9a5 5 0 0 0 0 10h2" stroke={c} />,
  chat: c => <Path d="M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5h-7l-4.5 3.5V17.5H5A1.5 1.5 0 0 1 3.5 16V7A1.5 1.5 0 0 1 5 5.5z" stroke={c} />,
  calendar: c => <><Rect x="4" y="5.5" width="16" height="15" rx="3" stroke={c} /><Path d="M8 3.5v4M16 3.5v4M4 10.5h16" stroke={c} /></>,
  compass: c => <><Circle cx="12" cy="12" r="8.5" stroke={c} /><Path d="m15.5 8.5-2 5-5 2 2-5z" stroke={c} /></>,
  motion: c => <><Rect x="6" y="3.5" width="12" height="17" rx="4" stroke={c} /><Path d="m10.5 9.5 3.5 2.5-3.5 2.5z" stroke={c} /><Path d="M3 8v8M21 8v8" stroke={c} /></>,
  heart: c => <Path d="M12 19.5s-7.5-4.4-7.5-10A4.2 4.2 0 0 1 12 7a4.2 4.2 0 0 1 7.5 2.5c0 5.6-7.5 10-7.5 10z" stroke={c} />,
  bookmark: c => <Path d="M6.5 4.5h11v16L12 16.5l-5.5 4z" stroke={c} />,
  comment: c => <Path d="M12 4.5c4.7 0 8.5 3.1 8.5 7s-3.8 7-8.5 7c-1 0-2-.1-2.9-.4L5 19.5l1.2-3.4C4.8 14.9 3.5 13.3 3.5 11.5c0-3.9 3.8-7 8.5-7z" stroke={c} />,
  flame: c => <Path d="M12 3.5c1 3 4.5 5 4.5 9.5a4.5 4.5 0 0 1-9 0c0-2 1-3.5 2-4.5 0 2 1 3 2 3 0-3-1-5 .5-8z" stroke={c} />,
  pin: c => <><Path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z" stroke={c} /><Circle cx="12" cy="10" r="2.4" stroke={c} /></>,
  live: c => <><Circle cx="12" cy="12" r="2.5" stroke={c} /><Path d="M7.5 7.5a6.4 6.4 0 0 0 0 9M16.5 7.5a6.4 6.4 0 0 1 0 9M4.6 4.6a10.5 10.5 0 0 0 0 14.8M19.4 4.6a10.5 10.5 0 0 1 0 14.8" stroke={c} /></>,
  users: c => <><Circle cx="9" cy="9" r="3.3" stroke={c} /><Path d="M3 19c.9-3 3.2-4.6 6-4.6s5.1 1.6 6 4.6M15.5 5.8a3.2 3.2 0 0 1 0 6.3M17.5 14.6c1.8.6 3 2 3.5 4.4" stroke={c} /></>,
  shop: c => <><Path d="M4.5 9.5 6 4.5h12l1.5 5M4.5 9.5h15M5.5 9.5v10h13v-10" stroke={c} /><Path d="M10 19.5v-5h4v5" stroke={c} /></>,
  chart: c => <Path d="M4.5 19.5h15M7.5 16v-5M12 16V7M16.5 16v-3" stroke={c} />,
  trophy: c => <><Path d="M8 4.5h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13.5v3M8.5 20h7l-1-3.5h-5z" stroke={c} /></>,
  smile: c => <><Circle cx="12" cy="12" r="8.5" stroke={c} /><Path d="M8.5 14c1.8 2.4 5.2 2.4 7 0M9 9.5v.5M15 9.5v.5" stroke={c} /></>,
  book: c => <Path d="M4.5 5.5c3-1 5.5-.8 7.5 1 2-1.8 4.5-2 7.5-1v13c-3-1-5.5-.8-7.5 1-2-1.8-4.5-2-7.5-1zM12 6.5v13" stroke={c} />,
  image: c => <><Rect x="3.5" y="4.5" width="17" height="15" rx="3.5" stroke={c} /><Circle cx="9" cy="9.5" r="1.8" stroke={c} /><Path d="m4 17 5-4.5 4 3.5 3-2.5 4 3.5" stroke={c} /></>,
  music: c => <><Path d="M9.5 17.5V5.5l10-2v12" stroke={c} /><Circle cx="7" cy="17.5" r="2.5" stroke={c} /><Circle cx="17" cy="15.5" r="2.5" stroke={c} /></>,
  camera: c => <><Path d="M4 8.5A1.5 1.5 0 0 1 5.5 7h2.5l1.5-2.5h5L16 7h2.5A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z" stroke={c} /><Circle cx="12" cy="13" r="3.3" stroke={c} /></>,
  palette: c => <><Path d="M12 3.5a8.5 8.5 0 0 0 0 17c1.4 0 1.8-1 1.3-2-.6-1.2.2-2.5 1.5-2.5h2.2a3.5 3.5 0 0 0 3.5-3.5c0-5-3.8-9-8.5-9z" stroke={c} /><Circle cx="8" cy="11" r="1.2" stroke={c} /><Circle cx="11" cy="7.5" r="1.2" stroke={c} /><Circle cx="15.5" cy="8.5" r="1.2" stroke={c} /></>,
  hash: c => <Path d="M9.5 4 8 20M16 4l-1.5 16M4.5 9h15M4 15h15" stroke={c} />,
  gift: c => <><Rect x="4" y="9" width="16" height="11" rx="2" stroke={c} /><Path d="M3.5 9h17M12 9v11M12 9c-1-3-4.5-4-5-2s3 2 5 2c1-3 4.5-4 5-2s-3 2-5 2" stroke={c} /></>,
  bolt: c => <Path d="M13 3.5 5.5 13.5H12l-1 7 7.5-10H12z" stroke={c} />,
  more: c => <><Circle cx="6" cy="12" r="1.3" stroke={c} /><Circle cx="12" cy="12" r="1.3" stroke={c} /><Circle cx="18" cy="12" r="1.3" stroke={c} /></>,
};

// Open line shapes (arrows, ticks, arcs) stay pure stroke: a fill would draw stray wedges inside them.
const LINE_ONLY = new Set<IconName>(['indiaFlag', 'hogenakkal', 'check', 'back', 'chevron', 'undo', 'redo', 'link', 'fingerprint', 'trash', 'download', 'live', 'plus', 'close', 'pause', 'hash', 'chart', 'wave', 'wand', 'text', 'scissors', 'more', 'graph']);
const isLight = (c: string) => /^#f|^#e|^white|^rgba\(255/i.test(c);

/** An icon name the admin typed (moduleRules): only one of ours is drawn. */
export const isIconName = (n: string): n is IconName => Object.prototype.hasOwnProperty.call(P, n) || Object.prototype.hasOwnProperty.call(LOOP_ICONS, n);
function IconRaw({ name, size = ICON.size, color = C.ink, stroke = 1.8, duo = true }: { name: IconName; size?: number; color?: string; stroke?: number; duo?: boolean }) {
  const rtl = useRtl();
  const gid = 'gi' + React.useId().replace(/[^a-zA-Z0-9]/g, '');
  const clean = useFeature('lookCompact');      // owner 19 Dec: modern clean line icons, no haze, one stroke (lookCompact OFF = today)
  if (clean) stroke = Math.max(stroke, 2);
  if ((globalThis as any).__iconStroke) stroke = (globalThis as any).__iconStroke;      // the person's icon weight (lookIcons, OFF)
  const own = (P as any)[name] as ((c: string) => React.ReactNode) | undefined, worn = loopWorn(), art = worn || !own ? loopIcon(name) : null;      // the LoopVib look (loopLook, OFF): its own icons; a name only it has is always drawn from it
  if (worn && !(globalThis as any).__iconStroke) stroke = loopStroke(size);
  const fill = duo && !clean && !worn && !art && !LINE_ONLY.has(name);
  // On dark surfaces (white strokes) the glow is a white haze; on light surfaces it is the brand prism.
  const [a, b] = isLight(color) ? ['#FFFFFF', '#FFFFFF'] : [PRISM[0], PRISM[2]];
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" style={DIRECTIONAL.has(name) && rtl ? { transform: [{ scaleX: -1 }] } : undefined}>
      {fill ? <Defs><LinearGradient id={gid} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={a} stopOpacity={0.26} /><Stop offset="1" stopColor={b} stopOpacity={0.06} /></LinearGradient></Defs> : null}
      {art ? <LoopIconParts text={art} color={color} /> : clean && !worn && LOOP_FOR[name] ? <Path d={LOOP_PATH[LOOP_FOR[name]]} stroke={color} /> : <G fill={fill ? `url(#${gid})` : 'none'}>{(own ?? P.spark)(color)}</G>}
    </Svg>
  );
}

/** vl2 20 Dec (memory on the realme): the same icon with the same props is not drawn again on every render. */
export const Icon = React.memo(IconRaw);
