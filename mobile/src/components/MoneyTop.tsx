// The money pages in the LoopVib look (features.loopLook, OFF; owner 26 Dec, package steps 51, 61 and 65): the loop print with the amount on it, one bar that shows what it is made of,
// a payment as a card with its own print on the edge, and the ring of our sign for a payment. Switch OFF: each page draws what it always drew (children). Only amounts the page already has.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { useSwitch } from '../lib/config';
import { inr } from '../lib/locale';
import { pieces, ringOf, type Piece, type RingTone } from '../lib/moneyRing';
import type { Phase } from '../lib/paySay';
import { LoopPrint } from '../engines/LoopPrint';
import { C, S, T, vfs, vsp } from '../theme/tokens';

const GROUND = '#0A0F1E', SOFT = '#DFE7FF', GOLD = '#FFB21E';      // on the print the letters stand on their own dark ground, the same in light, dark and glass
const INKS = () => [C.violet, GOLD, C.inkSoft, C.line];
export const useMoneyTop = () => useSwitch('loopLook');

/** who: what the pattern is made from. parts: amounts in paise; nought and less is left out of the bar. */
export function MoneyTop({ who, label, amount, note, warn, parts = [], style, children }: { who: string; label: string; amount: string; note?: string; warn?: string; parts?: Piece[]; style?: object; children: React.ReactElement }) {
  const on = useMoneyTop(); if (!on) return children;
  const bar = pieces(parts), ink = INKS();
  return <View style={[{ gap: S.sm }, style]}>
    <View style={{ minHeight: vsp(170), borderRadius: 28, overflow: 'hidden', justifyContent: 'flex-end', padding: S.md }}><LoopPrint who={who} set="loopvib" cols={11} rows={6} />
      <View accessible style={{ backgroundColor: GROUND, borderRadius: 24, paddingHorizontal: S.lg, paddingVertical: vsp(10), alignSelf: 'flex-start', maxWidth: '100%' }}>
        <Text style={{ color: SOFT, fontSize: vfs(14) }}>{label}</Text><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6} style={{ color: '#FFFFFF', fontSize: vfs(36), fontWeight: '800', fontVariant: ['tabular-nums'] }}>{amount}</Text>
        {note ? <Text style={{ color: SOFT, fontSize: vfs(13), marginTop: 2 }}>{note}</Text> : null}{warn ? <Text style={{ color: '#FFD27A', fontWeight: '700', marginTop: 6 }}>{warn}</Text> : null}</View></View>
    {bar.length > 1 ? <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ flexDirection: 'row', gap: 4 }}>{bar.map((p, i) => <View key={p.name} style={{ flex: p.value, minWidth: 8, height: 14, borderRadius: 14, backgroundColor: ink[i % ink.length] }} />)}</View> : null}
    {bar.map((p, i) => <View key={p.name} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><View style={{ width: 10, height: 10, borderRadius: 10, backgroundColor: ink[i % ink.length] }} /><Text style={[T.body, { flex: 1 }]}>{p.name}</Text><Text style={[T.body, { fontWeight: '700' }]}>{inr(p.value)}</Text></View>)}
  </View>;
}

/** One payment. The print is made from what it was, so the same thing looks the same each month. */
export function PayCard({ who, title, sub, amount, onPress }: { who: string; title: string; sub: string; amount: string; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${title}, ${amount}, ${sub}`} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: vsp(84), borderRadius: 24, overflow: 'hidden', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingRight: S.md, marginBottom: S.sm }}>
    <View style={{ width: 58, alignSelf: 'stretch', overflow: 'hidden' }}><LoopPrint who={who} cols={2} rows={3} /></View>
    <View style={{ flex: 1, minWidth: 0, paddingVertical: S.sm }}><Text style={[T.body, { fontWeight: '700' }]}>{title}</Text><Text style={T.small}>{sub}</Text></View><Text style={[T.h3, { fontVariant: ['tabular-nums'] }]}>{amount}</Text></Pressable>;
}

/** Our sign as a state: closed when it is done, open while it goes on, broken when it failed. The words beside it always say the same. */
export function StateRing({ full, tone, size = 112 }: { full: number; tone: RingTone; size?: number }) {
  const on = useMoneyTop(); if (!on) return null;
  const f = Math.max(0, Math.min(1, full || 0)), long = 2 * Math.PI * 38, bad = tone === 'bad';
  return <Svg width={size} height={size} viewBox="0 0 100 100" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><Circle cx={50} cy={50} r={38} fill="none" stroke={C.line} strokeWidth={13} />
    {f > 0 ? <Circle cx={50} cy={50} r={38} fill="none" stroke={bad ? C.danger : C.violet} strokeWidth={13} strokeLinecap={f < 1 ? 'round' : 'butt'} strokeDasharray={`${f * long} ${long}`} transform="rotate(-90 50 50)" /> : null}<Circle cx={50} cy={50} r={13} fill={bad ? C.inkSoft : GOLD} /></Svg>;
}
export const PayRing = ({ phase }: { phase: Phase }) => <StateRing {...ringOf(phase)} />;
/** A band of print on top of a card (a level, a plan). */
export function PrintBand({ who }: { who: string }) {
  const on = useMoneyTop(); if (!on) return null;
  return <View style={{ height: 52, borderRadius: 16, overflow: 'hidden', marginBottom: S.sm }}><LoopPrint who={who} cols={10} rows={2} /></View>;
}
/** A part of a whole as an open ring, for a number to stand in (a budget, a file on its way). The caller says it in words. */
export const RoundPart = ({ part, size = 64 }: { part: number; size?: number }) => { const f = Math.max(0, Math.min(1, part || 0)), long = 2 * Math.PI * 42; return <Svg width={size} height={size} viewBox="0 0 100 100" accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><Circle cx={50} cy={50} r={42} fill="none" stroke={C.line} strokeWidth={12} />
  {f > 0 ? <Circle cx={50} cy={50} r={42} fill="none" stroke={C.violet} strokeWidth={12} strokeLinecap={f < 1 ? 'round' : 'butt'} strokeDasharray={`${f * long} ${long}`} transform="rotate(-90 50 50)" /> : null}</Svg>; };
