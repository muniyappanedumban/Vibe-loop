// Hold the grip and drag a card up or down to change the order. The cards keep their own Up / Down buttons, so nobody has to drag.
import { vfs } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useRef, useState } from 'react';
import { PanResponder, Text, View } from 'react-native';
import { C } from '../theme/tokens';
import { buzz } from '../lib/comfort';
import { dropAt } from '../lib/touchLayers';

export function DragList({ children, keys, on, onMove }: { children: React.ReactNode[]; keys: string[]; on: boolean; onMove: (from: number, to: number) => void }) {
  const heights = useRef<number[]>([]); const [drag, setDrag] = useState<{ i: number; dy: number; to: number } | null>(null);
  if (!on || children.length < 2) return <>{children}</>;
  return <>{children.map((c, i) => <View key={keys[i]} onLayout={e => { heights.current[i] = e.nativeEvent.layout.height; }}
    style={drag?.i === i ? { transform: [{ translateY: drag.dy }], zIndex: 2, elevation: 4, opacity: 0.92 } : drag && ((i > drag.i && i <= drag.to) || (i < drag.i && i >= drag.to)) ? { transform: [{ translateY: (i > drag.i ? -1 : 1) * (heights.current[drag.i] ?? 0) }] } : undefined}>
    {c}<Grip onDrag={dy => { const to = dropAt(i, dy, heights.current.slice(0, children.length)); if (drag && to !== drag.to) buzz(); setDrag({ i, dy, to }); }} onDrop={dy => { setDrag(null); if (dy == null) return; const to = dropAt(i, dy, heights.current.slice(0, children.length)); if (to !== i) onMove(i, to); }} /></View>)}</>;
}
function Grip({ onDrag, onDrop }: { onDrag: (dy: number) => void; onDrop: (dy: number | null) => void }) {
  const f = useRef({ onDrag, onDrop }); f.current = { onDrag, onDrop };
  const pan = useRef(PanResponder.create({ onStartShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false, onShouldBlockNativeResponder: () => true,
    onPanResponderMove: (_e, g) => f.current.onDrag(g.dy), onPanResponderRelease: (_e, g) => f.current.onDrop(g.dy), onPanResponderTerminate: () => f.current.onDrop(null) })).current;
  return <View {...pan.panHandlers} accessibilityLabel={$t('app.components.DragList.grip', 'Hold and drag to change the order')} style={{ position: 'absolute', right: 4, top: 2, width: 48, height: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontSize: vfs(22), color: C.inkSoft }}>≡</Text></View>;
}
