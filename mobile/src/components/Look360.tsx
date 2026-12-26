// 360° photos and videos (R154, admin switch view360): turn the picture with a finger. The browser draws a real sphere; on phones the same
// picture turns as a wide strip that never ends. Nothing is fetched for it until the switch is on and the picture is a full turn.
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { Sphere360 } from './Sphere360';
import { clipSource } from '../lib/showUrl';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Image, PanResponder, Platform, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useVideoPlayer, VideoView } from 'expo-video';
import { MoModal } from '../lib/motion';
import { Side, isFullTurn, useTravelOn } from '../lib/travel';
import { Glyph } from './Glyph';

type Kind = 'image' | 'video';
const WEB = Platform.OS === 'web';

/** The button on a photo or video. Shows only when the switches are on and the picture is a full turn. */
export function Look360({ uri, kind = 'image', side = 'glow', player, style }: { uri?: string | null; kind?: Kind; side?: Side; player?: any; style?: any }) {
  const on = useTravelOn('view360', side); const [full, setFull] = useState(''); const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!on || !uri) return; let live = true; const got = (w: number, h: number) => { if (live && isFullTurn(w, h)) setFull(uri); };
    if (kind === 'image') Image.getSize(uri, got, () => {});
    else if (WEB) { const v: any = (globalThis as any).document.createElement('video'); v.preload = 'metadata'; v.muted = true; v.onloadedmetadata = () => { got(v.videoWidth, v.videoHeight); v.removeAttribute('src'); v.load(); }; v.src = uri; return () => { live = false; v.onloadedmetadata = null; v.removeAttribute('src'); }; }
    else if (player) { const look = () => { try { const z = player.videoTrack?.size; if (z) got(z.width, z.height); } catch {} }; look(); let sub: any; try { sub = player.addListener('videoTrackChange', look); } catch {} return () => { live = false; try { sub?.remove(); } catch {} }; }
    return () => { live = false; };
  }, [on, uri, kind, player]);
  if (!on || !uri || full !== uri) return null;
  return <>
    <Pressable onPress={() => setOpen(true)} hitSlop={8} accessibilityRole="button" accessibilityLabel={$t("app.components.Look360.look_around_in_360_degrees", "Look around in 360 degrees")} style={[st.badge, style]}><Text style={st.badgeT}>360°</Text></Pressable>
    <MoModal visible={open} transparent={false} animationType="fade" onRequestClose={() => setOpen(false)} statusBarTranslucent>{open ? <Around uri={uri} kind={kind} onClose={() => setOpen(false)} /> : null}</MoModal>
  </>;
}

export function Around({ uri, kind, onClose }: { uri: string; kind: Kind; onClose: () => void }) {
  const ins = useSafeAreaInsets(); const { width: W, height: H } = useWindowDimensions(); const [flat, setFlat] = useState(!WEB); const [zoom, setZoom] = useState(1);
  const [at, setAt] = useState({ yaw: 0, pitch: 0 });   // degrees
  const sphereOn = useConfig(c => (c.cfg.features as any)?.view360Sphere === true);
  const now = useRef(at); now.current = at; const from = useRef(at); const z = useRef(zoom); z.current = zoom;
  const turn = (yaw: number, pitch: number) => setAt({ yaw: ((yaw % 360) + 360) % 360, pitch: Math.max(-85, Math.min(85, pitch)) });
  const pan = useMemo(() => PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: () => { from.current = now.current; }, onPanResponderMove: (_, g) => turn(from.current.yaw - g.dx * 0.2 / z.current, from.current.pitch + g.dy * 0.2 / z.current) }), []);
  const step = (d: number) => turn(now.current.yaw + d, now.current.pitch);
  const props = { uri, yaw: at.yaw, pitch: at.pitch, zoom, W, H };
  if (sphereOn && !WEB && kind === 'image') return <View style={{ flex: 1, backgroundColor: '#000' }}><Sphere360 uri={uri} /><Pressable onPress={onClose} hitSlop={8} accessibilityRole="button" accessibilityLabel={$t("app.components.Look360.close", "Close")} style={{ position: 'absolute', top: ins.top + 12, right: 16, padding: vsp(10), borderRadius: 20, backgroundColor: 'rgba(0,0,0,.5)' }}><Glyph t="close" style={{ color: '#fff' }} /></Pressable></View>;   // features.view360Sphere: the real sphere on phones
  return <View style={{ flex: 1, backgroundColor: '#000' }}>
    <View style={[StyleSheet.absoluteFill, WEB ? ({ cursor: 'grab', touchAction: 'none' } as any) : null]} {...pan.panHandlers} accessible accessibilityRole="adjustable" accessibilityLabel="360 degree view. Drag to look around"
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => step(e.nativeEvent.actionName === 'increment' ? 30 : -30)}>
      {!flat ? <Sphere {...props} kind={kind} onFail={() => setFlat(true)} /> : kind === 'image' ? <Strip {...props} /> : <VideoStrip {...props} />}
    </View>
    <View style={[st.row, { top: ins.top + 10 }]} pointerEvents="box-none"><B t="close" label={$t("app.components.Look360.close", "Close")} on={onClose} /><Text style={st.hint}>{$t("app.components.Look360.drag_to_look_around", "Drag to look around")}</Text></View>
    <View style={[st.row, { bottom: ins.bottom + 24, justifyContent: 'center' }]} pointerEvents="box-none">
      <B t="back" label={$t("app.components.Look360.turn_left", "Turn left")} on={() => step(-30)} /><B t="minus" label={$t("app.components.Look360.zoom_out", "Zoom out")} on={() => setZoom(v => Math.max(1, v - 0.5))} /><B t="plus" label={$t("app.components.Look360.zoom_in", "Zoom in")} on={() => setZoom(v => Math.min(3, v + 0.5))} /><B t="chevron" label={$t("app.components.Look360.turn_right", "Turn right")} on={() => step(30)} />
    </View>
  </View>;
}
const B = ({ t, label, on }: { t: string; label: string; on: () => void }) => <Pressable onPress={on} accessibilityRole="button" accessibilityLabel={label} style={st.b}><Glyph t={t} style={st.bt} /></Pressable>;

type P = { uri: string; yaw: number; pitch: number; zoom: number; W: number; H: number };
const size = ({ H, zoom }: P) => { const h = H * 1.4 * zoom; return { h, w: h * 2 }; };
const top = (p: P, h: number) => -(h - p.H) * (0.5 - p.pitch / 170);
/** Phones: the picture twice, side by side, so it goes all the way round. */
function Strip(p: P) {
  const { h, w } = size(p); const x = -(p.yaw / 360) * w;
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, flexDirection: 'row', width: w * 2, height: h, transform: [{ translateX: x }, { translateY: top(p, h) }] }}>
    {[0, 1].map(i => <Image key={i} source={{ uri: p.uri }} style={{ width: w, height: h }} resizeMode="stretch" />)}</View>;
}
/** A phone can't show one video twice, so it stops at the two edges. */
function VideoStrip(p: P) {
  const { h, w } = size(p); const player = useVideoPlayer(clipSource(p.uri), v => { v.loop = true; v.muted = true; v.play(); }   /* the clip under it already plays the sound: two would echo */); const x = -Math.min(w - p.W, Math.max(0, (((p.yaw + 180) % 360) / 360) * (w - p.W)));
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, width: w, height: h, transform: [{ translateX: x }, { translateY: top(p, h) }] }}><VideoView player={player} style={{ width: w, height: h }} contentFit="fill" nativeControls={false} surfaceType="textureView" /></View>;
}

const VS = 'attribute vec2 a;varying vec2 p;void main(){p=a;gl_Position=vec4(a,0.,1.);}';
const FS = `precision highp float;varying vec2 p;uniform sampler2D t;uniform vec4 q;
void main(){vec3 d=normalize(vec3(p.x*q.z*q.w,p.y*q.z,-1.));float c=cos(q.y),s=sin(q.y);d=vec3(d.x,d.y*c-d.z*s,d.y*s+d.z*c);c=cos(q.x);s=sin(q.x);d=vec3(d.x*c-d.z*s,d.y,d.x*s+d.z*c);
gl_FragColor=texture2D(t,vec2(atan(d.x,-d.z)/6.2831853+.5,.5-asin(clamp(d.y,-1.,1.))/3.1415927));}`;
/** The browser: we stand in the middle of the picture. */
function Sphere({ uri, kind, yaw, pitch, zoom, W, H, onFail }: P & { kind: Kind; onFail: () => void }) {
  const cv = useRef<any>(null); const view = useRef([0, 0, 1, 1]); const draw = useRef<() => void>(() => {});
  view.current = [yaw * Math.PI / 180, pitch * Math.PI / 180, Math.tan(Math.PI * 0.22) / zoom, W / H];
  useEffect(() => {
    const doc = (globalThis as any).document; const gl = cv.current?.getContext('webgl', { preserveDrawingBuffer: true }); if (!gl) { onFail(); return; }
    let live = true, frame = 0; const fail = () => { if (live) { live = false; onFail(); } };
    const pr = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const o = gl.createShader(k); gl.shaderSource(o, s); gl.compileShader(o); gl.attachShader(pr, o); }
    gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) { fail(); return; } gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.bindAttribLocation(pr, 0, 'a'); gl.vertexAttribPointer(gl.getAttribLocation(pr, 'a'), 2, gl.FLOAT, false, 0, 0);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    const q = gl.getUniformLocation(pr, 'q'); const put = (x: any) => gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, x);
    draw.current = () => { const c = cv.current; if (!live || !c) return; gl.viewport(0, 0, c.width, c.height); gl.uniform4fv(q, view.current); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); };
    let v: any = null;
    if (kind === 'image') { const im = new (globalThis as any).Image(); im.crossOrigin = 'anonymous'; im.onerror = fail;
      im.onload = () => { if (!live) return; try { const max = Math.min(8192, gl.getParameter(gl.MAX_TEXTURE_SIZE)); let x = im; if (im.width > max) { x = doc.createElement('canvas'); x.width = max; x.height = max / 2; x.getContext('2d').drawImage(im, 0, 0, max, max / 2); } put(x); draw.current(); } catch { fail(); } }; im.src = uri; }
    else { v = doc.createElement('video'); v.crossOrigin = 'anonymous'; v.loop = true; v.playsInline = true; v.onerror = fail; v.src = uri; v.play().catch(() => { v.muted = true; v.play().catch(() => {}); });
      const go = () => { if (!live) return; try { if (v.readyState >= 2) { put(v); draw.current(); } } catch { return fail(); } frame = requestAnimationFrame(go); }; go(); }
    return () => { live = false; cancelAnimationFrame(frame); if (v) { v.onerror = null; v.pause(); v.removeAttribute('src'); v.load(); } gl.getExtension('WEBGL_lose_context')?.loseContext(); };
  }, [uri, kind]);
  useEffect(() => { draw.current(); }, [yaw, pitch, zoom, W, H]);
  return React.createElement('canvas', { ref: cv, width: W, height: H, style: { width: '100%', height: '100%', pointerEvents: 'none' } });
}
const st = liveSheet(() => StyleSheet.create({
  badge: { position: 'absolute', left: 12, bottom: 12, minHeight: 32, paddingHorizontal: vsp(12), borderRadius: 16, backgroundColor: 'rgba(0,0,0,0.6)', alignItems: 'center', justifyContent: 'center' }, badgeT: { color: '#fff', fontWeight: '800', fontSize: vfs(13) },
  row: { position: 'absolute', left: 12, right: 12, flexDirection: 'row', alignItems: 'center', gap: 10 }, hint: { color: '#fff', fontWeight: '700', textShadowColor: '#000', textShadowRadius: 4 },
  b: { width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(0,0,0,0.6)', alignItems: 'center', justifyContent: 'center' }, bt: { color: '#fff', fontSize: vfs(20), fontWeight: '700' },
}));
