// The TV this phone is connected to (modules/loopvib-tv, Android; playerTv, OFF). A browser, an iPhone (which has AirPlay) or an older app has none: then can is false and no button is drawn.
import { Platform } from 'react-native';
import { requireOptionalNativeModule } from 'expo';
import { create } from 'zustand';
import type { TvState } from './tvRules';

const N: any = Platform.OS === 'android' ? requireOptionalNativeModule('LoopvibTv') : null;
let able: boolean | null = null;
/** This app has the part and this phone has Google's services. */
export const canTv = (): boolean => able ??= (() => { try { return !!N?.can(); } catch { return false; } })();
type Tv = { devices: { id: string; name: string }[]; device: string | null; joining: boolean; failed: boolean; sent: string | null; state: TvState; position: number; length: number };
const NONE: Tv = { devices: [], device: null, joining: false, failed: false, sent: null, state: 'idle', position: 0, length: 0 };
export const useTv = create<Tv>()(() => NONE);
let heard = false;
const hear = () => { if (heard) return; heard = true;
  N.addListener('onDevices', (e: any) => useTv.setState({ devices: e?.devices ?? [] }));
  N.addListener('onSession', (e: any) => useTv.setState({ device: e?.device ?? null, joining: false, failed: !!e?.failed, ...(e?.device ? null : { sent: null, state: 'idle' as const }) }));
  N.addListener('onState', (e: any) => { const s = useTv.getState(); if (s.sent && e?.key === s.sent) useTv.setState({ state: e.state, length: e.length || s.length, ...(e.state === 'playing' || e.state === 'paused' ? { position: e.position } : null) }); }); };
const quiet = (p: any) => { Promise.resolve(p).catch(() => {}); };

/** Looks for TVs on this Wi-Fi, only while the sheet is open. */
export const look = async () => { if (!canTv()) return; hear(); useTv.setState({ failed: false }); try { await N.look(); } catch { useTv.setState({ failed: true }); } };
export const stopLooking = () => { if (canTv() && heard) quiet(N.stopLooking()); };
export const pick = async (id: string) => { useTv.setState({ joining: true, failed: false }); const ok = await Promise.resolve(N.pick(id)).catch(() => false); if (!ok) useTv.setState({ joining: false, failed: true }); };
export const send = (url: string, type: string, title: string, at: number) => { useTv.setState({ sent: url, state: 'loading', position: at, length: 0 }); Promise.resolve(N.load(url, type, title, at)).then(ok => { if (!ok) useTv.setState({ state: 'error' }); }, () => useTv.setState({ state: 'error' })); };
export const tvPlay = () => quiet(N.play()); export const tvPause = () => quiet(N.pause());
export const tvSeek = (to: number) => { useTv.setState({ position: to }); quiet(N.seek(to)); };
export const louder = (by: number) => quiet(N.louder(by));
export const leaveTv = () => { if (!heard || !canTv()) return; useTv.setState({ device: null, joining: false, sent: null, state: 'idle' }); quiet(N.stop()); };
