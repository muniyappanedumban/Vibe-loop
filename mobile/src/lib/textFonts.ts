// Fonts for text on photos, Blinks, chat photos and ads (owner, 13 Dec; features.magicFonts, OFF). The nine open-licence fonts and the fonts people
// add are fetched from our own server the first time they are needed (backend text_styles.py); until then, or if that fails, the usual font is shown.
import { useEffect, useState } from 'react';
import { Platform } from 'react-native';
import { useConfig } from './config';
import { call, online, useSession } from './api';

export type StyleList = { fonts: { id: string; name: string }[]; styles: { id: string; name: string }[]; blend: boolean; icons: string[]; emojis: string[]; own: { id: string; name: string }[]; ownMax: number };
export type Use = 'post' | 'blink' | 'chat' | 'ads';

const KEY = /^([a-z]{2,20}|own:[0-9a-f]{24})$/;
const ready = new Set<string>(); const going = new Map<string, Promise<boolean>>();
export const familyOf = (font: string) => `vl-${font.replace(':', '-')}`;

async function fetchFont(font: string): Promise<boolean> {
  const { apiUrl, token } = useSession.getState(); const own = font.startsWith('own:');
  const url = own ? `${apiUrl}/text-styles/fonts/${font.slice(4)}` : `${apiUrl}/text-styles/files/${font}.ttf`;
  const headers: Record<string, string> = own ? { authorization: `Bearer ${token}` } : {};
  let uri = url;
  if (Platform.OS === 'web') { const r = await fetch(url, { headers }); if (!r.ok) return false; uri = URL.createObjectURL(await r.blob()); }
  else {
    const { File, Directory, Paths } = require('expo-file-system');
    const dir = new Directory(Paths.cache, 'fonts'); if (!dir.exists) dir.create();
    const f = new File(dir, `${familyOf(font)}.ttf`); uri = f.exists && f.size ? f.uri : (await File.downloadFileAsync(url, f, { headers })).uri;
  }
  await require('expo-font').loadAsync({ [familyOf(font)]: { uri } });
  return true;
}
export function loadFont(font: string): Promise<boolean> {
  if (!KEY.test(font)) return Promise.resolve(false);
  if (ready.has(font)) return Promise.resolve(true);
  let p = going.get(font);
  if (!p) { p = fetchFont(font).then(ok => { if (ok) ready.add(font); else going.delete(font); return ok; }, () => { going.delete(font); return false; }); going.set(font, p); }
  return p;
}
/** The family to draw with, or undefined while it isn't here (the usual font is drawn). */
export function useTextFont(font?: string | null): string | undefined {
  const [, again] = useState(0);
  const had = !!font && ready.has(font);      // it may come between this drawing and the effect: then draw again
  useEffect(() => { if (!font) return; if (ready.has(font)) { if (!had) again(n => n + 1); return; } let live = true; loadFont(font).then(ok => { if (ok && live) again(n => n + 1); }); return () => { live = false; }; }, [font]);
  return font && ready.has(font) ? familyOf(font) : undefined;
}
/** What this person may use here, or null: switched off, offline, or not known yet. */
export function useTextStyles(use: Use): { list: StyleList | null; reload: () => void } {
  const on = useConfig(c => { const f = c.cfg.features as any; return f?.magicEdit === true && (f?.magicFonts === true || f?.magicIcons === true); });
  const [list, setList] = useState<StyleList | null>(null); const [n, setN] = useState(0);
  useEffect(() => { if (!on || !online()) { setList(null); return; } let live = true; call<StyleList>('GET', `/text-styles?use=${use}`).then(r => live && setList(r)).catch(() => live && setList(null)); return () => { live = false; }; }, [on, use, n]);
  return { list, reload: () => setN(x => x + 1) };
}
export async function addOwnFont(file: { uri: string; name: string }, name: string): Promise<{ id: string; name: string }> {
  const { apiUrl, token } = useSession.getState(); const form = new FormData();
  if (Platform.OS === 'web') form.append('file', await (await fetch(file.uri)).blob(), file.name); else form.append('file', { uri: file.uri, name: file.name, type: 'font/ttf' } as any);
  form.append('name', name); form.append('rights', 'true');
  const r = await fetch(`${apiUrl}/text-styles/fonts`, { method: 'POST', headers: { authorization: `Bearer ${token}` }, body: form });
  const d = await r.json().catch(() => null); if (!r.ok) throw new Error(typeof d?.detail === 'string' ? d.detail : 'The font could not be added');
  return d;
}
