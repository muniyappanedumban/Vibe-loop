// Draw a sticker of one's own (features.doodleSnap with features.photoSticker, OFF; owner yes 26 Dec 2026): the server draws the same lines on a clear ground with a white edge (backend/app/doodle.py) and puts it with the photo stickers.
import React, { useEffect, useRef, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { MoModal } from '../lib/motion';
import { Btn } from '../components/UI';
import { DrawPad, type DrawStroke } from '../components/DrawPad';
import { wordsOf } from '../ideas/kit';
import { C, S, T } from '../theme/tokens';
import { useChoice, useMost } from './choice';

const K = 'app.engines.Doodle.';
export const useDoodleStickers = () => { const on = useSwitch('doodleSnap'), list = useSwitch('photoSticker'), may = useChoice('doodleStickers', true); return on && list && may; };
export function DoodleMaker<X>({ onClose, onMade }: { onClose: () => void; onMade: (s: X) => void }) {
  const [l, setL] = useState<DrawStroke[]>([]), [busy, setBusy] = useState(false), [said, setSaid] = useState(''), most = useMost('doodleStrokes', 40), inset = useSafeAreaInsets(), live = useRef(true); useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const make = async () => { if (busy || !l.length) return; setBusy(true); setSaid(''); try { const s = await call<X>('POST', '/media/doodle-sticker', { ratio: 1.25, strokes: l.map(x => ({ color: x.color, width: Math.max(1, Math.min(40, x.width)) / 360, tool: x.tool ?? 'pen', opacity: x.opacity ?? 1, points: x.pts.map(([a, b]) => [Number(a.toFixed(4)), Number(b.toFixed(4))]) })) }, 30000); if (live.current) onMade(s); } catch (e) { if (live.current) { setSaid(wordsOf(e)); setBusy(false); } } };
  return <MoModal visible transparent={false} onRequestClose={onClose}><ScrollView style={{ flex: 1, backgroundColor: C.bg }} keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: S.lg, paddingTop: inset.top + S.md, paddingBottom: inset.bottom + S.xl }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}><Text accessibilityRole="header" style={T.h2}>{$t(K + 'title', 'Draw a sticker')}</Text><Btn small kind="ghost" icon="close" title={$t(K + 'close', 'Close')} onPress={onClose} /></View>
    <DrawPad strokes={l} onChange={x => setL(x.length > most ? x.slice(0, most) : x)} /><Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'edge', 'It gets a white edge and a clear ground.')}</Text>{said ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{said}</Text> : null}
    <View style={{ marginTop: S.md }}><Btn icon="smile" title={busy ? $t(K + 'busy', 'Making it…') : $t(K + 'make', 'Make the sticker')} disabled={busy || !l.length} onPress={() => void make()} /></View></ScrollView></MoModal>;
}
