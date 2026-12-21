// B/26: the name of the person looking, faint across a view-once photo or video (features.viewOnceMark, OFF). A screenshot that is passed on
// shows who took it. It discourages: it can't stop a photo of the screen, and nothing is written into the file itself.
import { vfs } from '../theme/tokens';
import React, { useState } from 'react';
import { View, Text, StyleSheet, useWindowDimensions } from 'react-native';
import { markRows } from '../lib/viewerMark';

export function ViewerMark({ name }: { name: string }) {
  const { width, height } = useWindowDimensions(); const [at] = useState(() => new Date()); const m = markRows(name, at, width, height);
  if (!m) return null;
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" aria-hidden testID="viewer-mark" style={[StyleSheet.absoluteFill, { overflow: 'hidden' }]}>
    {m.map((r, i) => <Text key={i} numberOfLines={1} style={{ position: 'absolute', top: r.top, left: r.left, width: width * 2, color: 'rgba(255,255,255,.3)', textShadowColor: 'rgba(0,0,0,.35)', textShadowRadius: 2, fontSize: vfs(14), transform: [{ rotate: '-20deg' }] }}>{r.text}</Text>)}
  </View>;
}
