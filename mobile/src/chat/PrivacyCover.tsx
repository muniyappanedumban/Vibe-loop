// Hush cover (hush.screen_hidden): an IN-APP overlay shown while the app isn't active. NOT app-switcher or screenshot
// protection: Android may take its recent-apps picture before this paints and there is no FLAG_SECURE; iOS is unverified.
// Native Modals draw above it, and a chat shown while session.module is 'social' isn't covered. Never tested on a device.
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Platform, Share, View, Text } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import { Icon } from '../components/Icon';
import { Fx, useMotion } from '../lib/motion';
import { CC } from './theme';
import { useSession } from '../lib/api';
import { opening, ours } from '../lib/ownWindow';

const PHONE: any = Platform.OS === 'android' ? requireOptionalNativeModule('VlPhoto') : null;
const share = Share.share.bind(Share); Share.share = (...a: Parameters<typeof share>) => { opening(); return share(...a); };   // the share sheet is our own window, wherever it is opened

export function PrivacyCover() {
  const [hidden, setHidden] = useState(false); const module = useSession(x => x.module);
  const safe = useRef(false); const mo = useMotion('hush.screen_hidden');
  // Home pressed from inside our picker tells us nothing, so the cover stays off only while Android itself keeps Hush out of the recent-apps picture.
  // Asked again each time the app comes back: Android forgets it when it makes the window anew.
  useEffect(() => {
    let on = true; const keepOut = () => { Promise.resolve(PHONE?.hideInRecents?.(module === 'chat')).then(yes => { if (on) safe.current = yes === true; }).catch(() => { if (on) safe.current = false; }); };
    safe.current = false; keepOut();
    const sub = AppState.addEventListener('change', st => { if (st === 'active') { setHidden(false); keepOut(); } else if (!(ours() && safe.current)) setHidden(true); });
    return () => { on = false; sub.remove(); };
  }, [module]);
  if (!hidden || module !== 'chat') return null;   // mounted at the app root: an open chat is a stack screen above the Hush tabs
  return (
    <View pointerEvents="none" accessibilityLabel={$t("app.chat.PrivacyCover.hush_hidden", "Hush hidden")} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: CC.bg, alignItems: 'center', justifyContent: 'center', zIndex: 999 }}>
      <Fx on={mo} kind="pop" trigger={hidden}><Icon name="lock" size={48} color={CC.ink} /></Fx>
      <Text style={{ color: CC.inkSoft, marginTop: 10, fontWeight: '700' }}>{$t("app.chat.PrivacyCover.hush_is_hidden", "Hush is hidden")}</Text>
    </View>
  );
}
