// A row of colours to choose one from (the avatar maker and its 3D people).
import React from 'react';
import { Pressable, View } from 'react-native';
import { colourName } from '../lib/colourName';
import { C, S } from '../theme/tokens';

export const Swatches = ({ list, value, onPick, label }: { list: string[]; value: number; onPick: (i: number) => void; label: string }) => (
  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.xs }}>{list.map((c, i) => <Pressable key={c} onPress={() => onPick(i)} accessibilityRole="button" accessibilityState={{ selected: value === i }} accessibilityLabel={`${label}: ${colourName(c)}`} hitSlop={6}
    style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: value === i ? 3 : 1, borderColor: value === i ? C.ink : C.line }} />)}</View>);
