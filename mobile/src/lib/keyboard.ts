// Desktop web (/app/) keyboard shortcuts — vibeloop2 TV/tablet/desktop pass. Never fires while typing in a field.
//   Esc        back            /          search (Hush: chat search, Glow: Explore)
//   Alt+1..5   switch to the Nth bottom tab of the current module
import { Platform } from 'react-native';

type Nav = { canGoBack: () => boolean; goBack: () => void; navigate: (...a: any[]) => void; getRootState: () => any };

export function installShortcuts(nav: Nav, tabs: () => { module: 'social' | 'chat'; keys: string[] }) {
  if (Platform.OS !== 'web' || typeof window === 'undefined') return () => {};
  const typing = (t: any) => !!t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName ?? ''));
  const h = (e: KeyboardEvent) => {
    if (typing(e.target) || e.metaKey || e.ctrlKey) return;
    const tb = tabs();
    if (e.key === 'Escape' && nav.canGoBack()) { nav.goBack(); e.preventDefault(); return; }
    if (e.key === '/' && !e.altKey) { tb.module === 'chat' ? nav.navigate('ChatSearch') : nav.navigate('Main', { screen: 'Explore' }); e.preventDefault(); return; }
    if (e.altKey && /^[1-9]$/.test(e.key)) {
      const k = tb.keys[Number(e.key) - 1]; if (!k) return;
      nav.navigate(tb.module === 'chat' ? 'ChatMain' : 'Main', { screen: k }); e.preventDefault();
    }
  };
  window.addEventListener('keydown', h);
  return () => window.removeEventListener('keydown', h);
}
