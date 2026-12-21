// speedAlert (vl9 22 Dec, OFF): only after the person picks a limit on VibeMap does the phone watch its own speed, and it stops when
// they pick "Off" or leave the map. The speed is never sent or kept. Asks through askPlace, so a given permission is not asked again.
import { useEffect, useRef } from 'react';
import { Vibration } from 'react-native';
import { askPlace } from './placePerm';

export function useSpeedAlert(limit: number, warn: (kmh: number) => void) {
  const last = useRef(0); const w = useRef(warn); w.current = warn;
  useEffect(() => { if (!limit) return; let sub: { remove: () => void } | null = null; let live = true;
    const L = require('expo-location');
    askPlace(L).then((p: { granted: boolean }) => p.granted && live ? L.watchPositionAsync({ accuracy: L.Accuracy.High, timeInterval: 2000, distanceInterval: 10 }, (l: any) => {
      const kmh = (l?.coords?.speed ?? 0) * 3.6; if (kmh > limit && Date.now() - last.current > 30000) { last.current = Date.now(); Vibration.vibrate(400); w.current(kmh); } }) : null)
      .then((s: any) => { if (live) sub = s; else s?.remove?.(); }).catch(() => undefined);
    return () => { live = false; sub?.remove(); }; }, [limit]);
}
