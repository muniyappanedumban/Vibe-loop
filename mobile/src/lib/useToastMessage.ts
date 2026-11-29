// State behind useToast (Glow) and useCToast (Hush). The message is announced: Android reads the live region, iOS has none, so it is told.
import { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Platform } from 'react-native';
import { toastClock } from './toastState';

export function useToastMessage<M extends { text: string }>(): [M | null, (m: M) => void] {
  const [m, setM] = useState<M | null>(null); const clock = useRef<ReturnType<typeof toastClock<M>> | null>(null);
  if (!clock.current) clock.current = toastClock<M>(setM);
  useEffect(() => () => clock.current?.stop(), []);
  const show = useRef((x: M) => { clock.current!.show(x); if (Platform.OS === 'ios') AccessibilityInfo.announceForAccessibility(x.text); }).current;
  return [m, show];
}
