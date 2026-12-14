// What is playing now, for the whole app (components/PlayerHost draws it). One player, one queue; places and choices are kept on this phone only.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { useConfig } from './config';
import { openRoute } from './guard';
import * as P from './playing';

type State = { q: P.Queue; open: boolean; playing: boolean; stop: P.Stop; places: P.Places; recent: P.Item[]; prefs: P.Prefs; from: number | null; ask: P.Say | null };
export const usePlaying = create<State>()(() => ({ q: P.EMPTY, open: false, playing: false, stop: null, places: {}, recent: [], prefs: P.PREFS, from: null, ask: null }));
const KEY = 'vl.player'; let ready = false;
const loaded: Promise<void> = AsyncStorage.getItem(KEY).then(v => { const d = v ? JSON.parse(v) : {}; usePlaying.setState({ places: P.cleanPlaces(d.places), prefs: P.cleanPrefs(d.prefs), recent: Array.isArray(d.recent) ? d.recent.filter((x: any) => x?.key && x?.uri && typeof x.title === 'string').slice(0, 30) : [] }); }).catch(() => {}).finally(() => { ready = true; });
const save = () => { if (!ready) return; const { places, prefs, recent } = usePlaying.getState(); AsyncStorage.setItem(KEY, JSON.stringify({ places, prefs, recent })).catch(() => {}); };

export const playerCfg = (): P.PlayerCfg | null => (useConfig.getState().cfg as any).player ?? null;
export const usePlayerCfg = () => useConfig(c => (c.cfg as any).player ?? null) as P.PlayerCfg | null;
/** Plays it in the app's player. false = the player is off: use today's way. */
export function play(item: P.Item, list: P.Item[] = [], how: { from?: number; small?: boolean } = {}): boolean {
  if (!playerCfg()?.everywhere) return false;
  void loaded.then(() => { const recent = item.phone ? [item, ...usePlaying.getState().recent.filter(x => x.key !== item.key)].slice(0, 30) : usePlaying.getState().recent; usePlaying.setState({ q: P.start(item, list), open: !how.small, playing: true, recent, from: how.from || null }); save(); });
  return true;
}
export const close = () => usePlaying.setState({ q: P.EMPTY, open: false, playing: false, stop: null });
export const setPrefs = (p: Partial<P.Prefs>) => { usePlaying.setState(s => ({ prefs: { ...s.prefs, ...p } })); save(); };
export const keep = (key: string, position: number, length: number) => { if (!usePlaying.getState().prefs.resume) return; usePlaying.setState(s => ({ places: P.keepPlace(s.places, key, position, length, Date.now(), playerCfg()?.limits.resumeDays ?? 90) })); save(); };
export const placeNow = (key: string) => usePlaying.getState().prefs.resume ? P.placeOf(usePlaying.getState().places, key, Date.now(), playerCfg()?.limits.resumeDays ?? 90) : 0;
export const forget = (key?: string) => { usePlaying.setState(s => key ? { recent: s.recent.filter(x => x.key !== key), places: Object.fromEntries(Object.entries(s.places).filter(([k]) => k !== key)) } : { recent: [], places: {} }); save(); };
/** RAJI, after the person's tap. false = not allowed or nothing to do. */
export function doAsk(v: any): 'done' | 'tone' | false {
  const s = usePlaying.getState(), a = P.askOf(playerCfg(), s.prefs, v); if (!a) return false;
  if ('tone' in a) return 'tone';
  const it = P.now(s.q);
  if ('stopIn' in a) { if (!it) return false; usePlaying.setState({ stop: { at: Date.now() + a.stopIn * 60_000 } }); return 'done'; }
  if (a.do === 'resume') { const last = it ?? s.recent[0]; if (!last) return false; if (it) usePlaying.setState({ playing: true, open: true }); else play(last); return 'done'; }
  if (a.do === 'settings') { usePlaying.setState({ open: false }); openRoute('PlayerSettings'); return 'done'; }
  if (!it) return false;
  if (a.do !== 'pause' && a.do !== 'next') { usePlaying.setState({ open: true, ask: a.do }); return 'done'; }
  if (a.do === 'pause') usePlaying.setState({ playing: false }); else if (P.hasNext(s.q)) usePlaying.setState({ q: P.next(s.q), playing: true }); else return false;
  return 'done';
}
