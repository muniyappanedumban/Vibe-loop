/** Taglines (owner 19 Dec, vibeloop7): short LoopVib lines on the splash, sign-in, welcome, loading, empty and About pages
 * and one line per part on its home. features.taglines OFF; each place has its own on/off on the admin Taglines page;
 * the person turns them all off in Settings > Look. Lines come from GET /taglines in the person's language; no emoji. */
import React, { useEffect } from 'react';
import { Text, type StyleProp, type TextStyle } from 'react-native';
import { create } from 'zustand';
import { call } from '../lib/api';
import { useFeature, useShownLang } from '../lib/config';
import { T } from '../theme/tokens';
import { pickLine } from '../lib/taglinePick';
export { pickLine };

type Got = { on: boolean; rotate?: 'off' | 'daily' | 'open'; lines: Record<string, string[]> };
const useLines = create<{ d: Got | null; lang: string; opened: number; set: (d: Got | null, lang: string) => void }>(set => ({
  d: null, lang: '', opened: Math.floor(Math.random() * 1000), set: (d, lang) => set({ d, lang }),
}));
let asking = '';


/** All lines of a place (splash and About show two), or null while the switch, the place or the person is off. */
export function useTaglines(place: string): string[] | null {
  const on = useFeature('taglines'); const lang = useShownLang(); const { d, lang: had, set } = useLines();
  useEffect(() => {
    if (!on) return; const key = lang; if (had === key || asking === key) return; asking = key;
    call<Got>('GET', `/taglines?lang=${lang}`).catch(() => call<Got>('GET', `/public/taglines?place=app&lang=${lang}`)).then(x => set(x, key)).catch(() => set(null, key)).finally(() => { asking = ''; });
  }, [on, lang, had]);
  return on && d?.on ? d.lines[place] ?? null : null;
}

export function useTagline(place: string): string | null {
  const all = useTaglines(place); const { d, opened } = useLines();
  return pickLine(all ?? undefined, d?.rotate, opened);
}

/** One quiet line; draws nothing while off. */
export function Tagline({ place, style }: { place: string; style?: StyleProp<TextStyle> }) {
  const line = useTagline(place); if (!line) return null;
  return <Text accessibilityRole="text" style={[T.small, { opacity: 0.75 }, style]} numberOfLines={2}>{line}</Text>;
}
