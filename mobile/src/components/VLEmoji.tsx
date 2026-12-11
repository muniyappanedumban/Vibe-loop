/* R165 VLEmoji (vibeloop7): <VLEmoji id="VL_..." size state label onPress>. This is a thin layer over R166 <Mark> (vibeloop6), which
   does the drawing: the admin's art (light, dark, active, disabled), then the VibeMoji or built-in icon, then the text label. VLEmoji adds:
   the state (active or inactive), the row's motion key through <Mo> (Reduce Motion and the admin switches apply), an accessibility label
   and a 44 pt target when it is pressable. With features.vibeMarks OFF, <Mark> draws today's icon or text. See docs/VLEMOJI_HOWTO.md. */
import React from 'react';
import { Pressable, View } from 'react-native';
import { Mark } from './Mark';
import { Mo } from '../lib/motionKit';
import { indexMarks, type MarkRow } from '../lib/vibemarks';
import LIB from '../lib/vibemarks.json';
import { markState, selectedLook, touchPad, type VLState } from '../lib/vlEmoji';
import { C } from '../theme/tokens';

const MARKS = indexMarks(LIB as MarkRow[]);
type Props = { id: string; label?: string; size?: number; state?: VLState; color?: string; onPress?: () => void;
  /** the selected look's colours; default the theme's violet tokens */ tint?: string; edge?: string };

export function VLEmoji({ id, label, size = 22, state: stateIn, color = C.ink, onPress, tint = C.violetSoft, edge = C.violet }: Props) {
  const state: VLState = stateIn ?? (onPress ? 'inactive' : 'active');
  const row = MARKS[id]; const a11y = label || row?.name || id;
  const drawn = <Mark id={id} size={size} color={color} state={markState(state)} />;
  const body = row?.motion ? <Mo motionKey={row.motion}>{drawn}</Mo> : drawn;
  if (!onPress) return <View accessible accessibilityRole="image" accessibilityLabel={a11y}>{body}</View>;
  return <Pressable accessibilityRole="button" accessibilityLabel={a11y} accessibilityState={{ selected: state === 'active', disabled: state === 'disabled' }}
    disabled={state === 'disabled'} onPress={onPress} hitSlop={touchPad(size)} style={[{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' }, selectedLook(state, { tint, edge })]}>{body}</Pressable>;
}
