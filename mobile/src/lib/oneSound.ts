// One sound at a time, app-wide (owner 20 Dec: sound kept playing after leaving a page, and two players echoed).
// A player that is heard (playing, not muted) owns the sound; when another starts being heard, the first one pauses.
// Every player also pauses when its screen goes behind another one, when the app goes to the background, and when it is removed.
import React, { useEffect, useState } from 'react';
import { AppState } from 'react-native';
import { NavigationContext } from '@react-navigation/native';

import { claimSound, releaseSound, type Owner } from './soundOwner';
export { claimSound, releaseSound };

/** True while this screen is the one on top (always true outside a navigator). */
export function useScreenFocused(): boolean {
  const nav = React.useContext(NavigationContext);
  const [on, setOn] = useState(() => nav?.isFocused?.() ?? true);
  useEffect(() => {
    if (!nav) return; setOn(nav.isFocused());
    const a = nav.addListener('focus', () => setOn(true)), b = nav.addListener('blur', () => setOn(false));
    return () => { a(); b(); };
  }, [nav]);
  return on;
}

/** Joins an expo-video / expo-audio player to the one-sound rule. Pass the player; it never starts it, only stops it. */
export function useOneSound(player: any) {
  const focused = useScreenFocused();
  useEffect(() => { if (!focused) { try { player?.pause(); } catch { /* released */ } } }, [focused, player]);
  useEffect(() => {
    if (!player) return;
    const me: Owner = { stop: () => { try { player.pause(); } catch { /* released */ } } };
    const check = () => { try { const heard = !!player.playing && !player.muted && player.volume !== 0; if (heard) claimSound(me); else releaseSound(me); } catch { releaseSound(me); } };
    const subs: any[] = [];
    for (const ev of ['playingChange', 'mutedChange', 'volumeChange', 'playbackStatusUpdate']) { try { subs.push(player.addListener(ev, check)); } catch { /* not on this player */ } }
    const app = AppState.addEventListener('change', st => { if (st !== 'active') me.stop(); });
    check();
    return () => { subs.forEach(s => { try { s.remove(); } catch { /* gone */ } }); app.remove(); releaseSound(me); me.stop(); };
  }, [player]);
  return focused;
}
