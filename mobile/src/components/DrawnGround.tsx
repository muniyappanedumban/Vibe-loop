// The map's own ground (features.mapGround, owner 27 Dec via vibeloop1): when no map background is set, the City view draws land and a grid
// that follows the zoom under the places, instead of an empty box. Nothing is fetched; the colours come from the theme, so dark mode is right.
import React from 'react';
import { View } from 'react-native';
import { C } from '../theme/tokens';
import { At, groundLines } from '../lib/cityMap';

export function DrawnGround({ mid, z, w, h }: { mid: At; z: number; w: number; h: number }) {
  const g = groundLines(mid, z, w, h);
  return <View pointerEvents="none" accessible={false} style={{ position: 'absolute', left: 0, top: 0, width: w, height: h, backgroundColor: C.surface }}>
    {g.xs.map(x => <View key={`x${x}`} style={{ position: 'absolute', left: x, top: 0, width: 1, height: h, backgroundColor: C.line }} />)}
    {g.ys.map(y => <View key={`y${y}`} style={{ position: 'absolute', top: y, left: 0, height: 1, width: w, backgroundColor: C.line }} />)}
  </View>;
}
