// The drawn Glow photo that moves on a profile (features.avatarMoods, OFF; server backend/app/moving_face.py). It lies exactly over the photo it was made from and goes away after a while, so the photo is what stays.
// Still: with less motion, on a weak phone, with a low battery, when the admin saves power, and while the page is not in front.
import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useConfig, useFeature } from '../../lib/config';
import { lowEndNow } from '../../lib/deviceClass';
import { useEngineRun } from '../../lib/engineRun';
import { cleanYou, faceAt } from '../../lib/moods';
import { useScreenFocused } from '../../lib/oneSound';
import { MoodFace } from './MoodFace';
export const MOVES_MS = 20_000;
export function MovingFace({ you, size, radius }: { you: unknown; size: number; radius: number }) {
  const on = useFeature('avatarMoods'), { still, save } = useEngineRun('avatarMoods'), here = useScreenFocused(), weak = useConfig(c => lowEndNow(c.cfg)), go = on && !!you && !still && !save && here && !weak, [t, setT] = useState(0);
  useEffect(() => { if (!go) { setT(0); return; } const t0 = Date.now(), i = setInterval(() => { const ms = Date.now() - t0; if (ms > MOVES_MS) { clearInterval(i); setT(0); } else setT(1 + ms / 1000); }, 100); return () => clearInterval(i); }, [go]);
  if (!go || !t) return null; const y = cleanYou(you);
  return <View pointerEvents="none" importantForAccessibility="no-hide-descendants" accessibilityElementsHidden style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><View style={{ width: size, height: size, borderRadius: radius, overflow: 'hidden' }}><MoodFace you={y} size={size} face={faceAt(y.mood, t)} /></View></View>;
}
