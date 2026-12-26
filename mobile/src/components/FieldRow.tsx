// A box and its button on one line (owner 26 Dec, "alignment issues"): the button stands on the middle of the box, whatever is above the box
// (a label) or under it (its margin). About forty places did this by hand in eight ways, and most buttons stood 4 to 14 px too high or too low.
import React from 'react';
import { StyleProp, View, ViewStyle } from 'react-native';
import { useSkyline } from '../theme/skylineHooks';
import { S } from '../theme/tokens';
import { tall } from '../lib/tall';

/** Field and CInput carry the mark (their name does not survive the release build). */
export const hasBox = (c: any): boolean => !!c?.type?.isBox || (!!c?.props?.children && React.Children.toArray(c.props.children).some(hasBox));

/** Put the box (or several, each in its own View with flex) and the buttons in it, in the order they are read. bar: the row has its own frame, so the box's margin under it goes away. */
export function FieldRow({ children, style, bar }: { children: React.ReactNode; style?: StyleProp<ViewStyle>; bar?: boolean }) {
  const sky = useSkyline('glow'); const under = sky ? sky.space.md : S.md;
  return <View style={[{ gap: 8 }, style, { flexDirection: 'row', alignItems: 'flex-end' }]}>
    {React.Children.toArray(children).map((c: any) => hasBox(c)
      ? <View key={c.key} style={[{ minWidth: 0 }, c.type === View ? c.props.style : { flex: 1 }, bar && { marginBottom: -under }]}>{c.type === View ? c.props.children : c}</View>
      : <View key={c.key} style={{ height: tall(50), justifyContent: 'center', marginBottom: bar ? 0 : under }}>{c}</View>)}
  </View>;
}
