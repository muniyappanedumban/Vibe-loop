import { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';

/** A one-line tip for the first time only, on this phone. `show` = the thing the tip is about is on the screen. If the phone can't remember, the tip simply shows again. */
export function useFirstTime(key: string, show: boolean): boolean {
  const [first, setFirst] = useState(false);
  useEffect(() => { if (!show) return; let live = true; const k = `vl.tip.${key}`;
    AsyncStorage.getItem(k).then(v => { if (v || !live) return; setFirst(true); return AsyncStorage.setItem(k, '1'); }).catch(() => {});
    return () => { live = false; }; }, [key, show]);
  return first && show;
}
