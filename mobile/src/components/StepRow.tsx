// Where something stands, in the LoopVib look (features.loopLook; package of 27 Dec, tool "order"): rounds on a line, a tick for what is done, yellow for now. Drawn by motionKit's Steps.
import React from 'react';
import { Text, View } from 'react-native';
import { inkOn } from '../lib/contrast';
import { stepLook } from '../lib/rateRing';
import { C, vfs } from '../theme/tokens';
import { Icon } from './Icon';

export function StepRow({ steps, reached }: { steps: string[]; reached: number }) {
  const big = steps.length > 4 ? 40 : 48;
  return <View style={{ flexDirection: 'row', alignItems: 'flex-start' }}>{steps.map((s, i) => { const l = stepLook(i, reached, steps.length); return <View key={s} style={{ flex: 1, alignItems: 'center', gap: 8 }}>
    {i > 0 ? <View style={{ position: 'absolute', right: '50%', top: big / 2 - 2, width: '100%', height: 4, backgroundColor: i <= reached ? C.violet : C.line }} /> : null}
    <View style={{ width: big, height: big, borderRadius: big / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: l === 'done' ? C.violet : l === 'now' ? '#FFB21E' : C.line }}>
      {l === 'done' ? <Icon name="check" size={20} color={inkOn(C.violet)} /> : <Text maxFontSizeMultiplier={1.3} style={{ color: l === 'now' ? '#1C1200' : C.ink, fontSize: 17, fontWeight: '800' }}>{i + 1}</Text>}</View>
    <Text style={{ color: i <= reached ? C.ink : C.inkSoft, fontSize: vfs(13), fontWeight: '600', textAlign: 'center', paddingHorizontal: 2 }}>{s}</Text></View>; })}</View>;
}
