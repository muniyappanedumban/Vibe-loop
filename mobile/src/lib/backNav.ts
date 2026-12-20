// EM-05-016: Android back on a module's home is admin-configured (/app-config → menus.back), so nobody is surprised
// out of the app: home = exit | confirm (ask first) | firstTab (go to the first tab, then exit); hush = stay | glow
// (back on the Hush home switches to Glow first). Only acts at the root — inner screens keep normal back.
import { useEffect } from 'react';
import { BackHandler, Platform } from 'react-native';
import { useConfig } from './config';
import { useSession } from './api';
import { sideOpen } from './sides';

export function useBackNav(navRef: any) {
  const back = useConfig(s => (s.cfg as any).menus?.back) as { home?: string; hush?: string } | undefined;
  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (!navRef.isReady() || navRef.canGoBack()) return false;
      const root = navRef.getRootState(); const top = root?.routes?.[root.index ?? 0];
      if (!top) return false;
      if (top.name !== 'Main' && top.name !== 'ChatMain') { navRef.reset({ index: 0, routes: [{ name: useSession.getState().module === 'chat' ? 'ChatMain' : 'Main' }] }); return true; }   // vl2 20 Dec: a page opened from a link was the first page and Back did nothing; it goes home
      if (top.name === 'ChatMain' && (back?.hush ?? 'glow') === 'glow' && sideOpen(useConfig.getState().cfg.modules, 'social')) { useSession.getState().setModule('social'); navRef.reset({ index: 0, routes: [{ name: 'Main' }] }); return true; }   // like the switch: one side at a time, or both stay alive and Back goes round and round
      const tabs = top.state; const first = tabs?.routes?.[0]?.name;
      if ((back?.home ?? 'confirm') === 'firstTab' && tabs && (tabs.index ?? 0) > 0 && first) { navRef.navigate(top.name, { screen: first }); return true; }
      if ((back?.home ?? 'confirm') === 'confirm') {
        require('../components/LeaveDialog').askLeave();   // R90: our own sheet, not the stock alert
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [navRef, back?.home, back?.hush]);
}
