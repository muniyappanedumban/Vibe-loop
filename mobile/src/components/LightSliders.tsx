// The five sliders of "Light and colour" and the photo they change, drawn on this phone (lib/photoLight). Used by the Light and colour page and by PhotoEdit.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useEffect, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { bakeFrag } from '../lib/glBake';
import { LIGHT_FRAG, LIGHT_KEYS, PLAIN_LIGHT, clampLight, isPlain, signed, uniforms, type Light, type LightKey } from '../lib/photoLight';
import { C, S, T } from '../theme/tokens';
import { LevelBar } from './LevelBar';
import { Btn } from './UI';

const K = 'app.components.Light.';
export type LightPic = { uri: string; w: number; h: number };
const name = (k: LightKey) => ({ ex: $t(K + 'ex', 'Exposure'), co: $t(K + 'co', 'Contrast'), hi: $t(K + 'hi', 'Highlights'), sh: $t(K + 'sh', 'Shadows'), wa: $t(K + 'wa', 'Warmth') }[k]);
/** The finished photo at full size. */
export const bakeLight = (p: LightPic, l: Light) => isPlain(l) ? Promise.resolve(p) : bakeFrag(p.uri, p.w, p.h, LIGHT_FRAG, uniforms(l));

export function LightSliders({ pic, light, onChange, width, onError }: { pic: LightPic; light: Light; onChange: (l: Light) => void; width: number; onError: (m: string) => void }) {
  const [seen, setSeen] = useState<string | null>(null), [raw, setRaw] = useState(false); const job = useRef(0), busy = useRef(false), next = useRef<Light | null>(null);
  // One small preview at a time; while it is drawn only the newest wish waits.
  const draw = (l: Light) => { if (busy.current) { next.current = l; return; } const me = ++job.current; busy.current = true;
    (isPlain(l) ? Promise.resolve({ uri: pic.uri }) : bakeFrag(pic.uri, pic.w, pic.h, LIGHT_FRAG, uniforms(l), 720)).then(r => { if (me === job.current) setSeen(r.uri); }, e => { if (me === job.current) onError(e?.message ?? $t(K + 'bad', 'This photo could not be changed.')); })
      .finally(() => { busy.current = false; const n = next.current; next.current = null; if (n && me === job.current) draw(n); }); };
  useEffect(() => { const t = setTimeout(() => draw(light), 60); return () => clearTimeout(t); }, [light, pic.uri]);
  useEffect(() => () => { job.current++; next.current = null; }, [pic.uri]);
  const high = Math.min(width * (pic.h / pic.w), 420), wide = high * (pic.w / pic.h);
  return <View>
    <View style={{ width: wide, height: high, alignSelf: 'center', borderRadius: 14, overflow: 'hidden', backgroundColor: C.night }}><Image source={{ uri: raw ? pic.uri : seen ?? pic.uri }} style={{ width: wide, height: high }} resizeMode="cover" accessibilityLabel={raw ? $t(K + 'before', 'Your photo before the change') : $t(K + 'after', 'Your photo with the change')} /></View>
    <Pressable onPressIn={() => setRaw(true)} onPressOut={() => setRaw(false)} accessibilityRole="button" accessibilityLabel={$t(K + 'hold', 'Hold to see the photo before')} style={{ alignSelf: 'center', paddingVertical: vsp(12), paddingHorizontal: S.md }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t(K + 'hold', 'Hold to see the photo before')}</Text></Pressable>
    {LIGHT_KEYS.map(k => <LevelBar key={k} label={name(k)} value={Math.round((light[k] + 100) / 2)} text={signed(light[k])} onChange={v => { const n = clampLight(v * 2 - 100); onChange({ ...light, [k]: Math.abs(n) < 5 ? 0 : n }); }} />)}
    {isPlain(light) ? null : <Btn small kind="ghost" icon="undo" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'reset', 'Start again')} onPress={() => onChange(PLAIN_LIGHT)} />}
  </View>;
}
