import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { MoModal } from '../lib/motion';
// The one media viewer (design A, part 1). It fetches nothing: the caller gives a list and is told which key is on screen, so every
// server rule about who may see what stays where it is. Off unless features.mediaViewer is exactly true.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AccessibilityInfo, AppState, I18nManager, Image, PanResponder, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { VideoClip } from './VideoClip';
import { untouched } from '../lib/travel';
import { outside } from '../lib/playing';
import { Look360 } from './Look360';
import { EditedMedia } from './EditedMedia';
import { LensOverlay } from './Lens';
import { LookPic } from './TrueLook';
import { CanvasText } from './CanvasText';
import { CC } from '../chat/theme';   // read at render time: admin palettes are written into it
import { useConfig, useLooksOn } from '../lib/config';
import { lensWith } from '../lib/recipe';
import { useSession } from '../lib/api';
import * as G from '../lib/viewerGestures';
import { VIEWER_LAYOUT as LY, ViewerItem, after, counter, closeOnReturn, fitted, SIZE_MS, indexOf, shown, step, wants } from '../lib/viewerSet';
import { Glyph } from './Glyph';

export type ViewerSource = {
  items: ViewerItem[]; currentKey: string; theme?: 'glow' | 'hush'; total?: number | null; morePrev?: boolean; moreNext?: boolean; label?: (key: string) => string;   // label: the caller's own counter text
  onCurrent?: (key: string) => void; loadPrev?: () => void; loadNext?: () => void; refresh?: (key: string) => Promise<unknown> | void;
  load?: (key: string) => void; retry?: (key: string) => void; discard?: (key: string) => void;
  set?: string; who?: { name: string; tag?: string };   // set: another value = another set (starts afresh). who: whose it is, and a label that must stay visible (e.g. Boosted)
  vertical?: { up: () => void; down: () => void; hasUp?: boolean; hasDown?: boolean }; actions?: (item: ViewerItem) => void; closeOnBackground?: boolean;
  onEnd?: () => void;   // a playlist: what happens when the video has played to its end (without it, the video starts again)
};
export const useViewerOn = () => useConfig(s => (s.cfg.features as any).mediaViewer === true);   // not useFeature: that is on when the key is missing

/** The whole photo, with its lens and text stickers on the photo only, not on the black around it. With a lens, nothing is shown until the
 *  photo's shape is known, so it is never seen without it. */
function Photo({ it, W, H, onFail }: { it: ViewerItem; W: number; H: number; onFail: () => void }) {
  const looks = useLooksOn();
  const need = (!!it.lens && it.lens !== 'none') || !!it.stickers?.length; const [size, setSize] = useState<{ uri: string; ar: number } | null>(null);   // a shape belongs to its address: a refreshed link measures again
  useEffect(() => { if (!need) return; let on = true; const uri = it.uri; const bad = () => { if (on) { on = false; clearTimeout(limit); onFail(); } };
    const limit = setTimeout(bad, SIZE_MS); Image.getSize(uri, (w, h) => { if (!on) return; if (!(w > 0 && h > 0)) return bad(); clearTimeout(limit); setSize({ uri, ar: w / h }); }, bad); return () => { on = false; clearTimeout(limit); }; }, [it.uri, need]);
  const box = fitted(size?.uri === it.uri ? size.ar : null, W, H); if (need && !box) return null;
  const lens = lensWith(it.lens, it.recipe, looks); const own = need && box && !!it.lens && it.lens !== 'none';   // the photo goes inside its own box, beside its look: a wash works on what is in the same box
  const pic = <LookPic lens={own ? lens : null} source={{ uri: it.uri }} resizeMode="contain" style={StyleSheet.absoluteFill} onError={onFail} accessible accessibilityLabel={it.caption ? `Photo: ${it.caption}` : 'Photo'} />;
  return <>{own ? null : pic}
    {need && box ? <View pointerEvents="none" style={[{ position: 'absolute', overflow: 'hidden' }, box]}>{own ? pic : null}<LensOverlay lens={lens} city={it.city} live={false} /><CanvasText stickers={it.stickers} /></View> : null}</>;
}

function Item({ side, onEnd, onClose, list, it, v, turn, W, H, top, bottom, onFail, again, fill }: { onEnd?: () => void; onClose: () => void; list: ViewerItem[]; fill?: boolean; side?: 'glow' | 'hush'; top: number; bottom: number; it: ViewerItem; v: G.View3; turn: number; W: number; H: number; onFail: () => void; again: number }) {
  const looks = useLooksOn();
  const t = { transform: [{ translateX: v.x }, { translateY: v.y }, { rotate: `${v.r}deg` }, { scale: v.k * G.fit(v.r, W, H) }] };
  return <View style={[StyleSheet.absoluteFill, { justifyContent: 'center' }, t]}>
    {it.kind === 'video' ? <VideoClip key={`${it.key}:${again}`} frame={G.turnedFrame(turn, W, H)} uri={it.uri} resumeId={it.resumeId} resumeNow={it.resumeNow} onEnd={onEnd} side={side} edit={it.edit} lens={lensWith(it.lens, it.recipe, looks)} city={it.city} h={H} fit={fill ? 'cover' : 'contain'} sound seek seekBottom={bottom + LY.bar} ctlTop={top + LY.header} player={{ title: it.caption, hush: side === 'hush', post: it.resumeId, before: onClose, list: side === 'hush' ? undefined : list.filter(x => x.kind === 'video' && untouched(x.edit, x.lens)).map(x => outside(x.uri, x.caption, false, x.resumeId)) }} active onError={onFail} />
      : it.photoEdit ? <EditedMedia key={again} uri={it.uri} edit={it.photoEdit} width={W}><CanvasText stickers={it.stickers} /></EditedMedia> : <Photo key={again} it={it} W={W} H={H} onFail={onFail} />}
    {it.over ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { justifyContent: 'center', paddingHorizontal: vsp(18) }]}><Text style={[x.over, { color: it.over.color, marginTop: `${(it.over.y - 0.5) * 60}%` as any }]}>{it.over.text}</Text></View> : null}
  </View>;
}

export function MediaViewer({ source, onClose }: { source: ViewerSource | null; onClose: () => void }) {
  const back = useRef<() => void>(onClose);   // Android back reaches the Modal, not the shell; the shell inside THIS viewer says what it does
  return <MoModal visible={!!source} transparent={false} animationType="none" onRequestClose={() => back.current()} statusBarTranslucent>{source ? <Shell key={source.set ?? ''} source={source} onClose={onClose} back={back} /> : null}</MoModal>;
}
// Outside Shell on purpose: a component made during render is a new one each time, so every button would be rebuilt on each drag step.
function B({ label, t, on, off, hush, wide }: { label: string; t: string; on: () => void; off?: boolean; hush?: boolean; wide?: boolean }) {
  return <Pressable onPress={on} disabled={off} hitSlop={4} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!off }} style={[x.b, wide && { paddingHorizontal: vsp(18) }, hush && { backgroundColor: CC.night }, off && { opacity: 0.3 }]}><Glyph t={t} style={x.bt} /></Pressable>;
}

function Shell({ source: s, onClose, back }: { source: ViewerSource; onClose: () => void; back: React.MutableRefObject<() => void> }) {
  const { width: W, height: H } = useWindowDimensions(); const ins = useSafeAreaInsets();
  const vz = useConfig(q => (q.cfg.features as any).viewerVideoZoom === true);   // owner item 12 Dec (OFF): pinch zoom and fit/fill while a video plays
  const [fill, setFill] = useState(false);
  const [key, setKey] = useState(s.currentKey); const [v, setV] = useState<G.View3>(G.HOME); const [drag, setDrag] = useState({ x: 0, y: 0 });
  const [again, setAgain] = useState(0); const [bad, setBad] = useState<string | null>(null);
  const tried = useRef<string | null>(null); const last = useRef(s.items);
  const i = indexOf(s.items, key); const it = i >= 0 ? s.items[i] : undefined; const what = shown(it, Date.now());   // the time NOW, not when the viewer opened: a neighbour may have expired since
  if (it) last.current = s.items;
  const close = onClose; const label = () => s.label?.(key) ?? counter(s.items, key, s.total, !!s.morePrev || !!s.moreNext);
  const prev = step(s.items, key, -1), next = step(s.items, key, 1);
  const show = (k: string | null) => { if (!k) return; setKey(k); setV(G.HOME); setFill(false); setDrag({ x: 0, y: 0 }); setBad(null); setAgain(0); tried.current = null; s.onCurrent?.(k); };
  const go = (by: 1 | -1) => { if (i < 0) { const k = after(last.current, s.items, key, by); return k ? show(k) : close(); } const k = by === 1 ? next : prev; if (k) show(k); else if (by === 1 ? s.moreNext : s.morePrev) (by === 1 ? s.loadNext : s.loadPrev)?.(); };
  const w = wants(s.items, key, s.morePrev, s.moreNext); useEffect(() => { if (w.prev) s.loadPrev?.(); if (w.next) s.loadNext?.(); }, [key, s.items.length, w.prev, w.next]);
  useEffect(() => { if (!s.items.length) close(); }, [s.items.length]);
  const fail = () => { if (!it) return; if (tried.current === it.key || !s.refresh) return setBad(it.key); tried.current = it.key; Promise.resolve(s.refresh(it.key)).then(() => setAgain(n => n + 1)).catch(() => setBad(it.key)); };
  const zoomable = what === 'media' && (it?.kind === 'image' || (vz && it?.kind === 'video'));
  useEffect(() => { back.current = () => { if (G.atHome(v)) close(); else setV(G.HOME); }; return () => { back.current = onClose; }; });
  useEffect(() => { const c = label(); AccessibilityInfo.announceForAccessibility?.(`${it?.kind === 'video' ? 'Video' : 'Photo'}${c ? ` ${c}` : ''}`); }, [key]);
  // A fading item closes the viewer at its time while it is on screen. One that had already expired shows a sentence instead.
  useEffect(() => { if (!it?.expiresAt) return; const ms = it.expiresAt - Date.now(); if (ms <= 0 || ms > 2_000_000_000) return; const t = setTimeout(close, ms); return () => clearTimeout(t); }, [it?.key, it?.expiresAt]);
  // Timers stop while the app is in the background: on return, an item that was on screen and has expired since closes the viewer.
  const seen = useRef<string | null>(null); if (what === 'media' && it) seen.current = it.key;
  useEffect(() => { const sub = AppState.addEventListener('change', st => { if (st === 'active' && closeOnReturn(it, seen.current, Date.now())) close(); }); return () => sub.remove(); }, [it]);
  // Hush: never above a lock. Any side: never over another account. It does not reopen by itself.
  useEffect(() => { if (!s.closeOnBackground) return; const sub = AppState.addEventListener('change', st => { if (st !== 'active') close(); }); return () => sub.remove(); }, [s.closeOnBackground]);
  const acct = useSession(x => x.activeId); const acct0 = useRef(acct); useEffect(() => { if (acct !== acct0.current) close(); }, [acct]);

  // One responder for everything. It reads the latest values through a ref, so it is created once.
  const L = useRef<any>(null); L.current = { v, W, H, go, close, setV, setDrag, zoomable, s, it, what };
  const g = useRef({ two: null as null | { v: G.View3; d: number }, turn: { a: 0, r: 0 }, axis: null as G.Axis | null, v0: G.HOME, t0: 0, tapAt: 0, x0: 0, multi: false, long: null as any, longDone: false });
  const pr = useMemo(() => {
    const stopLong = () => { if (g.current.long) clearTimeout(g.current.long); g.current.long = null; };
    const end = () => { stopLong(); L.current.setDrag({ x: 0, y: 0 }); if (L.current.zoomable) L.current.setV((c: G.View3) => G.settle(c, L.current.W, L.current.H)); };
    return PanResponder.create({
      onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
      onPanResponderGrant: e => {
        const c = g.current; c.two = null; c.axis = null; c.v0 = L.current.v; c.t0 = Date.now(); c.x0 = e.nativeEvent.pageX; c.multi = false; c.longDone = false; stopLong();
        c.long = setTimeout(() => { c.long = null; if (!c.multi && !c.axis && L.current.it && L.current.what === 'media' && L.current.s.actions) { c.longDone = true; L.current.s.actions(L.current.it); } }, G.VG.LONG_MS);
      },
      onPanResponderMove: (e, st) => {
        const c = g.current, l = L.current, t = e.nativeEvent.touches;
        if (c.longDone) return;
        if (t.length >= 2) {
          stopLong(); c.multi = true; c.axis = null; l.setDrag({ x: 0, y: 0 }); if (!l.zoomable) return;
          if (!c.two) { c.two = { v: l.v, d: G.dist(t[0] as any, t[1] as any) }; c.turn = { a: G.angle(t[0] as any, t[1] as any), r: l.v.r }; return; }
          const r = G.pinch(c.two, c.turn, t as any); c.turn = r.last; return l.setV(G.clampPan(r.v, l.W, l.H));
        }
        if (c.multi) return;   // one finger lifted after a pinch: nothing moves until all are up
        if (!c.axis) { c.axis = G.decide(st.dx, st.dy, l.zoomable ? c.v0 : G.HOME, c.x0, l.W); if (c.axis) stopLong(); }
        if (c.axis === 'pan') l.setV(G.clampPan({ ...c.v0, x: c.v0.x + st.dx, y: c.v0.y + st.dy }, l.W, l.H));
        else if (c.axis === 'h') l.setDrag({ x: st.dx, y: 0 }); else if (c.axis === 'v') l.setDrag({ x: 0, y: st.dy });
      },
      onPanResponderRelease: (e, st) => {
        const c = g.current, l = L.current; const was = c.multi || c.longDone; end(); if (was) return;
        if (!c.axis && G.isTap(st.dx, st.dy, Date.now() - c.t0)) { const n = Date.now(); if (l.zoomable && n - c.tapAt < G.VG.DOUBLE_TAP_MS) { c.tapAt = 0; l.setV(G.doubleTap); } else c.tapAt = n; return; }
        const o = G.outcome(c.axis, st.dx, st.dy, st.vx, st.vy, l.W, !!l.s.vertical, I18nManager.isRTL);
        if (o === 'next') l.go(1); else if (o === 'prev') l.go(-1); else if (o === 'close') l.close(); else if (o === 'up') l.s.vertical.up(); else if (o === 'down') { if (l.s.vertical.hasDown === false) l.close(); else l.s.vertical.down(); }
      },
      onPanResponderTerminate: end,
    });
  }, []);
  useEffect(() => () => { if (g.current.long) clearTimeout(g.current.long); }, []);

  const c = label(); const hush = s.theme === 'hush'; const many = s.items.length > 1 || !!s.morePrev || !!s.moreNext;
  const note = what === 'missing' ? 'This is no longer available.' : what === 'expired' ? 'This has expired.' : what === 'pending' ? `Uploading${it?.progress ? ` ${Math.round(it.progress * 100)}%` : '…'}` : what === 'failed' ? 'This couldn’t be sent.' : what === 'tap' ? (it?.kind === 'video' ? 'Video not loaded' : 'Photo not loaded') : bad === it?.key ? 'This couldn’t be loaded.' : null;
  return (
    <View style={{ flex: 1, backgroundColor: '#000' }} accessibilityViewIsModal>
      <View style={[StyleSheet.absoluteFill, { transform: [{ translateX: drag.x }, { translateY: drag.y }] }]} {...pr.panHandlers}>
        {what === 'media' && it && !note ? <Item onClose={close} onEnd={s.onEnd} list={s.items} side={s.theme} it={it} v={zoomable ? v : G.HOME} turn={v.r} W={W} H={H} top={ins.top} bottom={ins.bottom} onFail={fail} again={again} fill={vz && fill} /> : null}
        {note ? <View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center', padding: vsp(30), gap: 14 }]}><Text style={x.note}>{what === 'pending' || what === 'failed' ? it?.note ?? note : note}</Text>
          {what === 'tap' && it && s.load ? <B wide hush={hush} label={it.kind === 'video' ? 'Load video' : 'Load photo'} t="Tap to load" on={() => s.load!(it.key)} /> : null}
          {what === 'failed' && it && s.retry ? <B wide hush={hush} label={$t("app.components.MediaViewer.try_sending_again", "Try sending again")} t="Retry" on={() => s.retry!(it.key)} /> : null}
          {(what === 'failed' || what === 'pending') && it && s.discard ? <B wide hush={hush} label={$t("app.components.MediaViewer.discard", "Discard")} t="Discard" on={() => s.discard!(it.key)} /> : null}
          {bad && bad === it?.key ? <B hush={hush} label={$t("app.components.MediaViewer.try_again", "Try again")} t="again" on={() => { setBad(null); tried.current = null; setAgain(n => n + 1); }} /> : null}</View> : null}
      </View>
      {it?.caption && !note ? <View pointerEvents="none" style={[x.cap, { bottom: ins.bottom + (it.kind === 'video' ? LY.bar + LY.barHeight : LY.buttons) }]}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(16) }} numberOfLines={4}>{it.caption}</Text></View> : null}
      {s.who ? <View pointerEvents="none" style={[x.who, { top: ins.top + LY.header }]}><Text style={x.count} numberOfLines={1}>{s.who.name}</Text>{s.who.tag ? <Text style={x.tag}>{s.who.tag}</Text> : null}</View> : null}
      <View style={[x.row, { top: ins.top + 8, justifyContent: 'space-between' }]} pointerEvents="box-none">
        <B hush={hush} label={$t("app.components.MediaViewer.close_viewer", "Close viewer")} t="close" on={close} />
        {c ? <Text style={x.count} accessibilityLabel={`${it?.kind === 'video' ? 'Video' : 'Photo'} ${c}`}>{c}</Text> : it && !s.who ? <Text style={[x.count, { flexShrink: 1 }]} accessibilityRole="header">{it.kind === 'video' ? $t('app.components.MediaViewer.video', 'Video') : $t('app.components.MediaViewer.photo', 'Photo')}</Text> : <View />}
        {s.actions && it && what === 'media' ? <B hush={hush} label={$t("app.components.MediaViewer.more_actions", "More actions")} t="more" on={() => s.actions!(it)} /> : <View style={{ width: 44 }} />}
      </View>
      <View style={[x.row, { bottom: ins.bottom + LY.edge, justifyContent: 'center', gap: 10 }]} pointerEvents="box-none">
        {many ? <B hush={hush} label={$t("app.components.MediaViewer.previous", "Previous")} t="back" off={i >= 0 && !prev && !s.morePrev} on={() => go(-1)} /> : null}
        {what === 'media' && it?.kind === 'video' && !zoomable ? <B hush={hush} label={$t("app.components.MediaViewer.rotate", "Rotate")} t="turn" on={() => setV(G.quarter)} /> : null}
        {vz && what === 'media' && it?.kind === 'video' ? <B hush={hush} label={fill ? $t("app.components.MediaViewer.fit_video", "Show the whole video") : $t("app.components.MediaViewer.fill_video", "Fill the screen")} t={fill ? 'fit' : 'fill'} on={() => setFill(f => !f)} /> : null}
        {zoomable ? <><B hush={hush} label={$t("app.components.MediaViewer.zoom_out", "Zoom out")} t="minus" off={!G.zoomed(v)} on={() => setV(q => G.zoomBy(q, 1 / G.VG.STEP_K, W, H))} /><B hush={hush} label={$t("app.components.MediaViewer.zoom_in", "Zoom in")} t="plus" off={v.k >= G.VG.MAX_K} on={() => setV(q => G.zoomBy(q, G.VG.STEP_K, W, H))} />
          <B hush={hush} label={$t("app.components.MediaViewer.rotate", "Rotate")} t="turn" on={() => setV(G.quarter)} /><B hush={hush} label={$t("app.components.MediaViewer.reset_zoom_and_rotation", "Reset zoom and rotation")} t="1:1" off={G.atHome(v)} on={() => setV(G.HOME)} /></> : null}
        {zoomable && it?.kind === 'image' && untouched(it.photoEdit, it.edit, it.stickers, it.over, it.lens, it.recipe) ? <Look360 uri={it.uri} side={s.theme} style={{ position: 'relative', left: 0, bottom: 0, minHeight: 44 }} /> : null}
        {many ? <B hush={hush} label={$t("app.components.MediaViewer.next", "Next")} t="chevron" off={i >= 0 && !next && !s.moreNext} on={() => go(1)} /> : null}
        {s.vertical ? <><B hush={hush} label={$t("app.components.MediaViewer.previous_post", "Previous post")} t="up" off={s.vertical.hasDown === false} on={s.vertical.down} /><B hush={hush} label={$t("app.components.MediaViewer.next_post", "Next post")} t="down" off={s.vertical.hasUp === false} on={s.vertical.up} /></> : null}
      </View>
    </View>
  );
}
/** open(source) + the element to render. The caller keeps the list; pass a fresh one with set() when it changes. */
export function useViewer() {
  const [src, setSrc] = useState<ViewerSource | null>(null);
  return { open: setSrc, set: (f: (s: ViewerSource) => ViewerSource) => setSrc(s => (s ? f(s) : s)), close: () => setSrc(null), isOpen: !!src, viewer: <MediaViewer source={src} onClose={() => setSrc(null)} /> };
}
const x = liveSheet(() => StyleSheet.create({
  row: { position: 'absolute', left: 12, right: 12, flexDirection: 'row', alignItems: 'center' },
  b: { minWidth: 44, height: 44, borderRadius: 22, paddingHorizontal: vsp(8), backgroundColor: 'rgba(255,255,255,.2)', alignItems: 'center', justifyContent: 'center' },
  bt: { color: '#fff', fontSize: vfs(18), fontWeight: '800' }, count: { color: '#fff', fontWeight: '800', fontSize: vfs(15) }, note: { color: '#fff', fontWeight: '700', textAlign: 'center' },
  who: { position: 'absolute', left: 16, maxWidth: '60%', gap: 4, alignItems: 'flex-start' }, tag: { color: '#fff', fontWeight: '800', fontSize: vfs(12), backgroundColor: 'rgba(0,0,0,.6)', borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(3), overflow: 'hidden' },
  over: { fontSize: vfs(30), fontWeight: '700', textAlign: 'center', letterSpacing: -0.8, textShadowColor: 'rgba(0,0,0,0.45)', textShadowRadius: 12, textShadowOffset: { width: 0, height: 2 } },
  cap: { position: 'absolute', left: 16, right: 16, backgroundColor: 'rgba(0,0,0,.5)', borderRadius: 12, padding: vsp(12) },
}));
