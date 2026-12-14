// How far a bar pinned to the bottom of a full-screen page must rise so the phone's keyboard doesn't cover it (0 = closed).
// Android's height leaves out the gesture bar, so it is added there.
import { useEffect, useState } from 'react';
import { Keyboard, Platform } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export function useKeyboardLift(): number {
  const ins = useSafeAreaInsets(); const [h, setH] = useState(0);
  useEffect(() => {
    const ios = Platform.OS === 'ios';
    const a = Keyboard.addListener(ios ? 'keyboardWillShow' : 'keyboardDidShow', e => setH(e.endCoordinates.height));
    const b = Keyboard.addListener(ios ? 'keyboardWillHide' : 'keyboardDidHide', () => setH(0));
    return () => { a.remove(); b.remove(); };
  }, []);
  return h ? h + (Platform.OS === 'android' ? ins.bottom : 0) : 0;
}
