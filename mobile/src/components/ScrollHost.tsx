// Shared scroll behaviour for Screen (Glow) and CScreen (Hush): a section that opens scrolls itself into view, and a
// floating "back to top" button appears after the user has scrolled down. One implementation for both looks.
import { turn } from '../lib/rtl';
import { t as $t } from '../lib/config';
import { NavigationContext, NavigationRouteContext } from '@react-navigation/native';
import { noteScroll, scrollAfterLook } from '../theme/liveSheet';
import React from 'react';
import { ScrollView, View, Pressable } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon } from './Icon';
import { partOf } from '../theme/designs';
import { reduceMotion, Fx, useMotion } from '../lib/motion';
import { keepView, keptView, loadKept } from '../lib/recovery';
import { listenTab } from '../lib/tabTop';
/** hold: the page stays still while a finger works on something in it (TouchLayers). */
type Host = { reveal: (v: View | null) => void; hold?: (on: boolean) => void; focus?: (v: View | null) => void } | null;      // focus: a typed-in box comes above the keyboard
export const ScrollHostCtx = React.createContext<Host>(null);
import { showTopButton } from './ScrollHostLogic';
export { showTopButton };
/** keep: UX lane 1 kept place (keptPlace, OFF): the screen's name; coming back opens it where it was scrolled to. */
export function useScrollHost(onScrollExtra?: (e: any) => void, keep?: string) {
  const scroll = React.useRef<any>(null); const inner = React.useRef<any>(null); const [far, setFar] = React.useState(false); const [moved, setMoved] = React.useState(false); const [held, setHeld] = React.useState(false);
  const top = React.useRef(0); top.current = useSafeAreaInsets().top;
  const host = React.useMemo<Host>(() => ({ hold: setHeld, reveal: (v) => {
    const s = scroll.current; const i = inner.current; if (!v || !s || !i) return;
    // after the open layout settles; its title stays under the phone's clock, not behind it
    setTimeout(() => { try { (v as any).measureLayout(i, (_x: number, y: number) => s.scrollTo({ y: Math.max(0, y - top.current - 12), animated: !reduceMotion() }), () => {}); } catch {} }, 60);
  }, focus: (v) => {      // after the keyboard is up: the box sits in the top third, over the keyboard
    const s = scroll.current; const i = inner.current; if (!v || !s || !i) return;
    setTimeout(() => { try { (v as any).measureLayout(i, (_x: number, y: number) => s.scrollTo({ y: Math.max(0, y - top.current - 96), animated: !reduceMotion() }), () => {}); } catch {} }, 280);
  } }), []);
  // Live look change: the page is drawn again, and opens where it was scrolled to.
  const routeKey = (React.useContext(NavigationRouteContext) as any)?.key as string | undefined;
  React.useEffect(() => { const y = scrollAfterLook(routeKey, Date.now()); if (y > 0) { const t = setTimeout(() => { try { scroll.current?.scrollTo({ y, animated: false }); } catch {} }, 80); return () => clearTimeout(t); } }, []);
  // Kept place: twice, as a list that loads after the page may not be long enough at first; never after the person scrolled themselves
  // or went back to the top (a tap on the tab they are on, the top button): down = the page was below the top once.
  const mine = React.useRef(false); const down = React.useRef(false);
  React.useEffect(() => { if (!keep) return; const ts: any[] = []; loadKept().then(() => { const y = keptView(keep)?.y ?? 0; if (y <= 0) return;
    for (const ms of [150, 900]) ts.push(setTimeout(() => { if (!mine.current) try { scroll.current?.scrollTo({ y, animated: false }); } catch {} }, ms)); });
    return () => ts.forEach(clearTimeout); }, [keep]);
  const onScroll = (e: any) => { const y = e.nativeEvent.contentOffset.y; noteScroll(routeKey, y); if (keep) { if (y > 0) down.current = true; else if (down.current) mine.current = true; } if (keep && e.nativeEvent?.contentSize) keepView(keep, { y: Math.max(0, Math.round(y)) }); const f = showTopButton(y); setFar(p => (p === f ? p : f)); setMoved(y > 4); onScrollExtra?.(e); };
  const toTop = () => scroll.current?.scrollTo({ y: 0, animated: !reduceMotion() });
  const nav = React.useContext(NavigationContext) as any; const topNow = React.useRef(toTop); topNow.current = toTop; React.useEffect(() => listenTab(nav, () => topNow.current()), [nav]);   // a tap on the tab one is on already
  return { scroll, inner, host, held, far, moved, onScroll, toTop, mine };
}
/** Once the page has scrolled, its text doesn't run under the phone's clock and icons. */
export function TopEdge({ show, color }: { show: boolean; color: string }) {
  const ins = useSafeAreaInsets();
  return show ? <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, height: ins.top, backgroundColor: color }} /> : null;
}
export function BackToTop({ show, onPress, tint, glow = false }: { show: boolean; onPress: () => void; tint: string; glow?: boolean }) {
  const ins = useSafeAreaInsets(); const mo = useMotion('glow.scroll_to_top') && glow;   // Glow-only catalogue place; Hush keeps it still
  if (!show) return null;
  return <Fx on={mo} kind="rise" style={{ position: 'absolute', right: 16, bottom: ins.bottom + (['yours', 'atrium', 'monsoon'].includes(partOf('bar') ?? '') ? 118 : 84) }}><Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={$t("app.components.ScrollHost.back_to_top", "Back to top")}
    style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: tint, alignItems: 'center', justifyContent: 'center', elevation: 4, shadowColor: '#000', shadowOpacity: 0.2, shadowRadius: 6, shadowOffset: { width: 0, height: 2 } }}>
    <View style={{ transform: [{ rotate: turn('-90deg') }] }}><Icon name="chevron" size={20} color="#fff" /></View>
  </Pressable></Fx>;
}
