// How far a bar pinned to the bottom of a full-screen page must rise so the phone's keyboard doesn't cover it (0 = closed).
// Android's height leaves out the gesture bar, so it is added there. `on` false: nothing to lift now (a pop-up that is closed), nobody listens. `smooth`: the iPhone moves
// the page together with its keyboard (never with Less motion: the caller asks).
import { useEffect, useState } from 'react';
import { Keyboard, type KeyboardEvent, Platform } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export function useKeyboardLift(on = true, smooth = false): number {
  const ins = useSafeAreaInsets(); const [h, setH] = useState(0);
  useEffect(() => {
    if (!on) { setH(0); return; }
    const ios = Platform.OS === 'ios'; const go = (e: KeyboardEvent, to: number) => { if (ios && smooth) Keyboard.scheduleLayoutAnimation(e); setH(to); };
    const a = Keyboard.addListener(ios ? 'keyboardWillShow' : 'keyboardDidShow', e => go(e, e.endCoordinates.height));
    const b = Keyboard.addListener(ios ? 'keyboardWillHide' : 'keyboardDidHide', e => go(e, 0));
    return () => { a.remove(); b.remove(); };
  }, [on, smooth]);
  return h ? h + (Platform.OS === 'android' ? ins.bottom : 0) : 0;
}
