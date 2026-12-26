// The loop print on a phone (features.loopPrint, OFF): behind a profile without a cover, and on My card. The rules are in printRules.ts.
import React, { useMemo } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { G, Path } from 'react-native-svg';
import { useSwitch } from '../lib/config';
import { useChoice } from './choice';
import { ownSet, PRINT_IDS, printOf } from './printRules';

/** The colours of a print staff left open. */
export const usePrintIds = () => useChoice<string[]>('printSets', PRINT_IDS);
/** The tiles alone, for a drawing that holds more than the print. */
export function PrintTiles({ who, set, cols = 6, rows = 8 }: { who: string; set: string; cols?: number; rows?: number }) {
  const a = useMemo(() => printOf(who, set, cols, rows), [who, set, cols, rows]);
  return <G>{a.fills.map(f => <Path key={'f' + f.c} d={f.d} fill={f.c} />)}{a.lines.map(l => <Path key={'l' + l.c + l.w} d={l.d} fill="none" stroke={l.c} strokeWidth={l.w} strokeLinecap={l.w < 9 ? 'round' : 'butt'} />)}{a.dots.map(f => <Path key={'d' + f.c} d={f.d} fill={f.c} />)}</G>;
}
/** Fills its place, whatever the shape of it. Only for the eye: a screen reader passes over it. */
export function LoopPrint({ who, set, cols = 10, rows = 6 }: { who: string; set?: string; cols?: number; rows?: number }) {
  const ids = usePrintIds();
  return <View style={StyleSheet.absoluteFill} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" aria-hidden>
    <Svg width="100%" height="100%" viewBox={`0 0 ${cols * 40} ${rows * 40}`} preserveAspectRatio="xMidYMid slice"><PrintTiles who={who} set={set ?? ownSet(who, ids)} cols={cols} rows={rows} /></Svg></View>;
}
/** The ground of a profile: the print, or what was there before while the switch is off. */
export const PrintOr = ({ who, children }: { who: string; children: React.ReactElement }) => (useSwitch('loopPrint') && who.replace(/^@/, '').trim() ? <LoopPrint who={who} /> : children);
