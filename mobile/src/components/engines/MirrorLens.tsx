// Mirror lens (features.mirrorLens, OFF): a photo folded into a turning pattern. Drag to turn and move it, then keep the picture you like.
import React, { useRef, useState } from 'react';
import { PanResponder, Text, View, useWindowDimensions } from 'react-native';
import { t as $t } from '../../lib/config';
import { bakeFrag } from '../../lib/glBake';
import { pickMedia } from '../../lib/media';
import { MIRROR, mirrorNumbers } from '../../lib/mirror';
import { useEngineRun } from '../../lib/engineRun';
import { useEngineValues } from '../../lib/socialEngines';
import { toCreate } from '../../lib/toCreate';
import { S, T } from '../../theme/tokens';
import { ShaderView, type ShaderRef } from '../ShaderView';
import { SlideBar } from '../SlideBar';
import { Btn } from '../UI';
const K = 'app.components.engines.MirrorLens.';
export function MirrorLens({ navigation }: any) {
  const own = useEngineValues('mirrorLens'); const { still, save } = useEngineRun('mirrorLens'); const win = useWindowDimensions(); const [pic, setPic] = useState<{ uri: string; w: number; h: number } | null>(null); const [n, setN] = useState(own.mirrorCount); const [zoom, setZoom] = useState(own.mirrorZoom); const [spin, setSpin] = useState(own.mirrorSpin); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const at = useRef({ turn: 0, x: 0.4, y: 0.4, from: { turn: 0, y: 0 } }).current; const v = useRef<ShaderRef>(null); const now = useRef({ n, zoom, spin }); now.current = { n, zoom, spin };
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { at.from = { turn: at.turn, y: at.y }; }, onPanResponderMove: (_e, g) => { at.turn = at.from.turn + g.dx * 0.012; at.y = Math.min(1, Math.max(0, at.from.y + g.dy * 0.002)); v.current?.draw(); } })).current;
  const choose = async (from: 'gallery' | 'camera') => { try { const f = await pickMedia(from, 'images'); if (f?.width && f.height) { setErr(null); setPic({ uri: f.uri, w: f.width, h: f.height }); } } catch (e: any) { setErr(e?.message ?? null); } };
  const numbers = (dt: number) => { at.turn += (dt * now.current.spin) / 60; return mirrorNumbers({ n: now.current.n, zoom: now.current.zoom, turn: at.turn, x: at.x, y: at.y }); };
  const use = async () => { if (!pic || busy) return; setBusy(true); try { await toCreate(navigation, await bakeFrag(pic.uri, pic.w, pic.h, MIRROR, numbers(0)), 'mirror'); } catch { setErr($t(K + 'cant', 'This picture could not be made on this phone')); setBusy(false); } };
  const k = pic ? Math.min((win.width - S.lg * 2) / pic.w, (win.height * 0.5) / pic.h) : 1;
  return <View style={{ gap: S.md }}>
    {pic ? <View {...pan.panHandlers} accessible accessibilityRole="image" accessibilityLabel={$t(K + 'picture', 'Your photo as a pattern. Drag to turn it.')} style={{ alignSelf: 'center', borderRadius: 18, overflow: 'hidden' }}><ShaderView ref={v} uri={pic.uri} frag={MIRROR} w={Math.round(pic.w * k)} h={Math.round(pic.h * k)} numbers={numbers} moving={!still && !save && spin !== 0 && !busy} onError={() => setErr($t(K + 'cant', 'This picture could not be made on this phone'))} /></View> : <Text style={T.body}>{$t(K + 'why', 'Folds a photo into a turning pattern. Drag it to turn and move it.')}</Text>}
    {pic ? <View><SlideBar label={$t(K + 'mirrors', 'Mirrors')} min={2} max={14} step={1} unit="" value={n} onChange={setN} /><SlideBar label={$t(K + 'zoom', 'Zoom')} min={60} max={300} step={10} value={zoom} onChange={setZoom} /><SlideBar label={$t(K + 'spin', 'Spin')} min={-100} max={100} step={5} value={spin} onChange={setSpin} /></View> : null}
    {err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn style={{ flexGrow: 1 }} kind={pic ? 'ghost' : undefined} icon="image" title={pic ? $t(K + 'other', 'Another photo') : $t(K + 'choose', 'Choose a photo')} onPress={() => choose('gallery')} />{pic ? <Btn style={{ flexGrow: 1 }} title={$t(K + 'use', 'Use')} disabled={busy} onPress={use} /> : <Btn style={{ flexGrow: 1 }} kind="ghost" icon="camera" title={$t(K + 'camera', 'Camera')} onPress={() => choose('camera')} />}</View>
  </View>;
}
