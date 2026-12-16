// The shop's opening picture: set by the admin (GET /shop/picture, switch shopPicture, OFF), at most as often in a day as it says there. One tap skips it, and it goes by itself.
// Never on a slow phone, while saving data, with Reduce Motion, or while an order is on its way. It comes over the page, so the shop is already loading under it.
import React, { useEffect, useRef, useState } from 'react';
import { Image, Modal } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { LaunchSplash } from '../components/LaunchSplash';
import { call, useSession } from '../lib/api';
import { useConfig, useSwitch } from '../lib/config';
import { lowEndNow } from '../lib/deviceClass';
import { useStillFor } from '../lib/motion';
import { useVibeLite } from '../lib/vibeLite';
import { mayOpen, opened } from './guideRules';

const KEY = 'vibeloop.shop.opening', STAYS = 3500;
const today = () => { const d = new Date(); return `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`; };

export function ShopOpening({ coming }: { /** orders on their way; undefined = not known yet */ coming?: number }) {
  const shop = useSwitch('shop'), part = useSwitch('shopPicture'), still = useStillFor('shopPicture'), lite = useVibeLite(s => s.on), slow = useConfig(s => lowEndNow(s.cfg));
  const ok = shop && part && !still && !lite && !slow && coming === 0; const [p, setP] = useState<{ image: string; words: string } | null>(null);
  const asked = useRef(false), here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);      // once for each visit of the page
  useEffect(() => { if (!ok || asked.current) return; asked.current = true; const live = () => here.current;
    (async () => { const { picture: x } = await call<{ picture: { image: string; words: string; perDay: number } | null }>('GET', '/shop/picture'); if (!x || !live()) return; const had = await AsyncStorage.getItem(KEY); if (!mayOpen(had, today(), x.perDay)) return;
      await Image.prefetch(x.image.startsWith('/media/') ? useSession.getState().apiUrl + x.image : x.image); if (!live()) return; setP(x); await AsyncStorage.setItem(KEY, opened(had, today())); })().catch(() => {});      // no picture, no harm: the shop is there
  }, [ok]);
  useEffect(() => { if (!p) return; const t = setTimeout(() => setP(null), STAYS); return () => clearTimeout(t); }, [p]);
  return p ? <Modal visible animationType="none" onRequestClose={() => setP(null)}><LaunchSplash module="social" own={{ image: p.image, text: p.words }} onDone={() => setP(null)} /></Modal> : null;
}
