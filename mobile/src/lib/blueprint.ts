// Which published layout replaces a screen (EM-03). Every gated page asks this; the page that draws such a layout (components/Blueprint) is only fetched when there is one.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import { APP_VERSION, call, online, useSession } from './api';
import { useConfig } from './config';

export type Action = { type: 'navigate'; screen: string; params?: Record<string, any> } | { type: 'url'; url: string };
export type Section = { id: string; component: string; props: Record<string, any>; visible: boolean };
export type Layout = { id: string; version: number; spec: { sections: Section[] } & Screenish };
const KEY = (s: string, p: string) => `vibeloop.blueprint.${p}.${s}`;
export const KNOWN = new Set(['header', 'banner', 'card', 'buttons', 'feed', 'carousel', 'empty', 'loading', 'error', 'spacer', 'divider',
  'text', 'image', 'video', 'audio', 'iconButton', 'profileCard', 'contentCard', 'storyCard', 'reelCard', 'adCard', 'businessCard', 'jobCard', 'grid', 'list',
  'searchBar', 'filters', 'tabs', 'footer', 'bottomSheet', 'dialog', 'toast', 'badge', 'progress', 'leadForm', 'expandable', 'fab', 'helpWidget', 'skeleton', 'offline']);
type Screenish = { title?: string; description?: string; theme?: { background?: string }; access?: { minAge?: number; signedIn?: boolean }; errors?: Record<string, string>; minAppVersion?: string };

/** Returns the published layout for a screen, or null (built-in UI). Cached copy first, then the server. */
export function useBlueprint(screen: string): Layout | null {
  const on = useConfig(s => (s.cfg.features as any)?.blueprint === true); const module = useSession(s => s.module);
  const platform = module === 'chat' ? 'hush' : 'glow'; const [l, setL] = useState<Layout | null>(null);
  useEffect(() => {
    if (!on) { setL(null); return; }
    let alive = true;
    AsyncStorage.getItem(KEY(screen, platform)).then(v => { if (alive && v) { try { setL(JSON.parse(v)); } catch {} } }).catch(() => {});
    if (online()) call<{ layout: Layout | null }>('GET', `/ui/screens/${screen}?platform=${platform}&appVersion=${encodeURIComponent(APP_VERSION)}`).then(r => {
      if (!alive) return;
      // A layout with any component this build doesn't know is ignored whole, so the built-in screen shows instead of a half screen.
      const ok = r.layout && Array.isArray(r.layout.spec?.sections) && r.layout.spec.sections.every(x => KNOWN.has(x.component)) && verOk(r.layout.spec.minAppVersion)
        && !(r.layout.spec.access?.signedIn && !useSession.getState().activeId) ? r.layout : null;
      setL(ok); ok ? AsyncStorage.setItem(KEY(screen, platform), JSON.stringify(ok)).catch(() => {}) : AsyncStorage.removeItem(KEY(screen, platform)).catch(() => {});
    }).catch(() => {});  // keep the cached layout (or the built-in screen) on any error
    return () => { alive = false; };
  }, [screen, platform, on]);
  return l;
}

// minAppVersion: an older build keeps its built-in screen (server also filters on ?appVersion=).
const verOk = (min?: string) => { if (!min) return true; const a = APP_VERSION.split('.').map(Number), b = min.split('.').map(Number);
  for (let i = 0; i < 3; i++) { if ((a[i] || 0) !== (b[i] || 0)) return (a[i] || 0) > (b[i] || 0); } return true; };
