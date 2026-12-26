import React from 'react';
import { View } from 'react-native';
import { sameOn, type nearScreen } from '../lib/nearScreen';

/** One message of a long chat. Far off the screen only its height stays, so every place in the chat (jumps, the reader's spot) is where it was.
 *  Drawn anyway: not measured yet, changed since (`sig`), `keep` (a voice note may be playing), and a row that grew after it was first drawn (an opened translation must stay open). */
export function FarRow({ near, id, sig, keep, draw }: { near: ReturnType<typeof nearScreen>; id: string; sig: string; keep: boolean; draw: () => React.ReactNode }) {
  const close = React.useSyncExternalStore(near.sub, () => keep || near.close(id), () => true);      // always drawn: where it is changes nothing
  const at = React.useRef({ sig: '', h: 0, grew: false }).current;
  const away = !close && !at.grew && at.sig === sig;
  React.useEffect(() => { if (away || !at.h || at.sig === sig) return; const t = setTimeout(() => { at.sig = sig; }, 500); return () => clearTimeout(t); }, [sig, away]);   // changed, but not its height: no onLayout comes
  return <View style={away ? { height: at.h } : null} onLayout={e => {
    const h = e.nativeEvent.layout.height; if (away) return;
    if (at.sig === sig && Math.abs(h - at.h) > 1) at.grew = true;
    at.sig = sig; at.h = h;
  }}>{away ? null : draw()}</View>;
}

/** Where the row is in the list. It must be a direct child of the scrolling content: inside any other view (swipe to reply, a motion) y is 0, and a chat
 *  scrolled past three screens went blank. */
export function RowPlace({ near, id, children }: { near: ReturnType<typeof nearScreen>; id: string; children: React.ReactNode }) {
  return <View onLayout={e => { const { y, height: h } = e.nativeEvent.layout; near.boxes[id] = { y, h }; }}>{children}</View>;
}

/** One message with everything that belongs to it. The room is drawn again with each letter typed and each piece of news (13,210 parts per letter in a long chat); this row only
 *  when one of `on` is not what it was. So `draw` may use only what is in `on`, what never changes (setters, the store, the navigation), and a ref for what reads the room later. */
export const StillRow = React.memo(function StillRow({ draw }: { on: readonly unknown[]; draw: () => React.ReactNode }) { return <>{draw()}</>; }, (was, now) => sameOn(was.on, now.on));
