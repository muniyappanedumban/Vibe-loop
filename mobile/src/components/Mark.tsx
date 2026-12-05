/* R166 VibeMarks: <Mark id="VL_NAV_HOME" />. With features.vibeMarks OFF it draws exactly today's built-in icon (or the text label
   when there is none); with it ON, the art the admin published for that id (light/dark/active/disabled), falling back the same way.
   A mark never turns a feature on or off: it only draws. */
import React, { useEffect, useState } from 'react';
import { AppState, Image, Text } from 'react-native';
import { useConfig } from '../lib/config';
import { showUrl } from '../lib/showUrl';
import { indexMarks, resolveMark, type MarkArt, type MarkRow } from '../lib/vibemarks';
import LIB from '../lib/vibemarks.json';
const MARKS = indexMarks(LIB as MarkRow[]);
import { Icon, type IconName } from './Icon';
import { VibeMoji } from './VibeMoji';
import { useHiddenMoji } from '../lib/mojiOffer';
import { isDark } from '../theme/appearance';
import { C } from '../theme/tokens';

let art: Record<string, MarkArt> | null = null; let loading: Promise<void> | null = null; const subs = new Set<() => void>();
let lastLoad = 0;      // art published or taken off by staff shows when the app comes back to the front (at most every 5 minutes)
function ensureArt(again = false) {
  if ((art && !again) || loading) return;
  const { call, online } = require('../lib/api');
  if (online()) loading = call('GET', '/vibemarks').then((a: any) => { art = a ?? {}; lastLoad = Date.now(); }).catch(() => { art = art ?? {}; }).finally(() => { loading = null; subs.forEach(g => g()); });
}
AppState.addEventListener?.('change', s => { if (s === 'active' && art && !loading && subs.size && Date.now() - lastLoad > 300_000) ensureArt(true); });   // the old art stays until the new answer replaces it
function useMarkArt(on: boolean) {
  const [, tick] = useState(0);
  useEffect(() => {
    if (!on) return;
    const f = () => tick(x => x + 1); subs.add(f);
    ensureArt();
    return () => { subs.delete(f); };
  }, [on]);
  return on ? art : null;
}

export function Mark({ id, size = 22, color = C.ink, state, stroke, duo }: { id: string; size?: number; color?: string; state?: 'active' | 'disabled'; /** passed to Icon unchanged */ stroke?: number; duo?: boolean }) {
  const on = useConfig(s => (s.cfg.features as any)?.vibeMarks === true); const a = useMarkArt(on);
  const hiddenMoji = useHiddenMoji(); const m = resolveMark(MARKS, id, a, { on, dark: isDark(), state, hiddenMoji });
  if (m.kind === 'art') {
    return <Image source={{ uri: showUrl(m.uri) ?? undefined }} style={{ width: size, height: size }} resizeMode="contain" accessibilityLabel={m.alt} accessible />;
  }
  if (m.kind === 'moji') return <VibeMoji id={m.moji} size={size} />;
  if (m.kind === 'icon') return <Icon name={m.icon as IconName} size={size} color={color} {...(stroke != null ? { stroke } : {})} {...(duo != null ? { duo } : {})} />;
  return <Text style={{ color, fontSize: Math.max(11, size * 0.5), fontWeight: '700' }} accessibilityLabel={m.alt}>{m.alt}</Text>;
}

/** For places that must stay EXACTLY as today unless staff published art: the published art for `id` while VibeMarks is on,
    otherwise `children` untouched (the existing Icon call with its own stroke and colour). */
export function MarkOr({ id, size, state, children }: { id: string; size: number; state?: 'active' | 'disabled'; children: React.ReactNode }) {
  const on = useConfig(s => (s.cfg.features as any)?.vibeMarks === true); const a = useMarkArt(on);
  const m = on ? resolveMark(MARKS, id, a, { on, dark: isDark(), state }) : null;
  if (m?.kind !== 'art') return <>{children}</>;
  return <Image source={{ uri: showUrl(m.uri) ?? undefined }} style={{ width: size, height: size }} resizeMode="contain" accessible={false} importantForAccessibility="no" />;   // the tab or card around it speaks
}
