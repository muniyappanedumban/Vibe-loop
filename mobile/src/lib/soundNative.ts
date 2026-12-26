// The phone's own sound module (modules/loopvib-sound): headset, equaliser while watching, strong clean-up. An app made before it, or a browser, has none:
// then can() is all false, nothing is offered that could not work, and a voice note is cleaned on our server instead (never from an encrypted chat).
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import { useEffect } from 'react';
import { create } from 'zustand';
import { useSession } from './api';
import { watchTune, type Headset, type SoundCfg, type SoundPrefs } from './clearSound';
import { soundCfg, useSound, useSoundPrefs } from './soundPrefs';

type Can = { watch: boolean; calls: boolean; notes: boolean; micModes: boolean };
const N: any = Platform.OS === 'web' ? null : requireOptionalNativeModule('LoopvibSound');
const safe = <T,>(f: () => T, or: T): T => { try { return f(); } catch { return or; } };
const NONE: Can = { watch: false, calls: false, notes: false, micModes: false };
export const can: Can = N ? safe(() => ({ ...NONE, ...N.can() }), NONE) : NONE;
export const knowsHeadset = !!N;

const useHs = create<{ h: Headset }>()(() => ({ h: 'none' })); let watching = false;
/** Which headset is connected now. Listens only once somebody asks. */
export function useHeadset(): Headset {
  useEffect(() => { if (!N || watching) return; watching = true; safe(() => { useHs.setState({ h: N.headset() }); N.addListener('onHeadset', (e: any) => useHs.setState({ h: e?.headset ?? 'none' })); }, undefined); }, []);
  return useHs(s => s.h);
}
export const setStrong = (c: SoundCfg | null, p: SoundPrefs) => { if (can.calls) safe(() => N.setStrong(!!c?.calls && !!c.strong && p.clean === 'strong'), undefined); };
/** Strong was chosen but this start of the app began without it (Android): it works from the next start. */
export const strongWaits = () => can.calls && !safe(() => N.strongReady(), true);
/** iPhone: Apple's own "Voice Isolation" choice, which only the person can make. */
export const openMicModes = () => { safe(() => N?.openMicModes(), false); };

/** Equaliser and volume on a player, while it is heard. */
export function useWatchTune(player: any, heard: boolean) {
  const [c, p] = useSound(); const h = useHeadset(); const { eq, volume } = watchTune(can.watch ? c : null, p, h); const key = eq.join() + '|' + volume; const plain = key === '0,0,0,0,0|100';
  useEffect(() => { if (!can.watch || !heard || plain) return; safe(() => N.tune(player, eq, volume / 100)?.catch?.(() => {}), undefined); return () => { safe(() => N.untune(player)?.catch?.(() => {}), undefined); }; }, [player, heard, key]);
}

/** A voice note with less noise, or the same file when it can't or may not be done: a note is never lost to this. */
export async function cleanNote(uri: string, encrypted: boolean): Promise<string> {
  const c = soundCfg(), p = useSoundPrefs.getState().p; if (!c?.notes || !p.notes) return uri;
  try {
    if (can.notes) return await N.cleanNote(uri, p.clean === 'strong' ? 0.02 : 0.1);
    if (encrypted) return uri;
    const { apiUrl, token } = useSession.getState(); const body = new FormData();
    if (Platform.OS === 'web') body.append('file', await (await fetch(uri)).blob(), 'note.m4a'); else body.append('file', { uri, name: 'note.m4a', type: 'audio/m4a' } as any);
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 30_000);
    try { const r = await fetch(apiUrl + '/sound/note', { method: 'POST', headers: { authorization: `Bearer ${token}` }, body, signal: ctl.signal }); const d = r.ok ? await r.json() : null; return d?.audio ? await saveBase64(d.audio, 'audio/mp4', 'm4a') : uri; }
    finally { clearTimeout(t); }
  } catch { return uri; }
}
/** A recording looked over by our server: too loud, too quiet, noisy (soundCheck). Only for one that isn't part of an encrypted chat; nothing is kept. */
export async function checkSound(uri: string): Promise<{ key: string; ok: boolean; says: string }[]> {
  const { apiUrl, token } = useSession.getState(); const body = new FormData();
  if (Platform.OS === 'web') body.append('file', await (await fetch(uri)).blob(), 'note.m4a'); else body.append('file', { uri, name: 'note.m4a', type: 'audio/m4a' } as any);
  const r = await fetch(apiUrl + '/sound/check', { method: 'POST', headers: { authorization: `Bearer ${token}` }, body }); return r.ok ? (await r.json()).groups[0]?.checks ?? [] : [];
}
let n = 0;
/** Base64 from our server as something a player or an upload can open. */
export async function saveBase64(data: string, mime: string, ext: string): Promise<string> {
  if (Platform.OS === 'web') return URL.createObjectURL(await (await fetch(`data:${mime};base64,${data}`)).blob());
  const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `sound-${Date.now()}-${n++}.${ext}`); await f.write(data, { encoding: 'base64' }); return f.uri;
}
