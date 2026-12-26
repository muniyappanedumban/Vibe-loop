// Hush Control Room prefs, loaded once from GET /me/hush-settings and refreshed whenever HushSettings saves.
// Chat UI (ChatRoom, CallScreen, app lock) reads them from here.
import { create } from 'zustand';
import { call, online } from '../lib/api';
import { onLeave, same, scope } from '../lib/accountScope';
import { sharedGet, dropShared } from '../lib/sharedGet';

/** GET /me/hush-settings, shared: a wrapper (HushLock) and the screen inside it make ONE call. Drop it after every save. */
export const hushSettings = <T = any>(): Promise<T> => sharedGet<T>('hush:' + (scope().account ?? ''), () => call<T>('GET', '/me/hush-settings'));
export const dropHush = () => dropShared('hush:');
/** PATCH /me/hush-settings; the shared read is dropped so the next one is fresh. */
export const patchHush = <T = any>(body: any): Promise<T> => { dropHush(); return call<T>('PATCH', '/me/hush-settings', body).finally(dropHush); };

type Who = 'everyone' | 'friends' | 'nobody';
export type HushPrefs = {
  typingVisible: boolean; privateReactions?: boolean; allowUrgent?: 'nobody' | 'friends'; photoVisibility: Who; whoCanCall: Who; whoCanAdd?: Who | 'ask'; callDataSaver: boolean; callChat?: boolean; callEmoji?: boolean; callSayName?: boolean; callEffects?: boolean; callSummaryShare?: boolean; hideCallAddress?: boolean; silenceUnknown?: boolean;
  /** Parts of calls this person turned off (lib/callParts). */ callParts?: Partial<Record<'callRinging' | 'callQuickReply' | 'callWaiting' | 'callMini' | 'callAddPeople' | 'callNoAnswer', boolean>>;
  notif: { messages: boolean; groups: boolean; calls: boolean; moods: boolean; previews: boolean; senders: boolean };
  doubleTap?: boolean; pullReply?: boolean;      // messageGestures.ts
  defaultFadeSec: number | null; bubbleTheme: string; fontSize: 's' | 'm' | 'l' | 'xl'; enterToSend: boolean;
  autoDownload: { wifi: boolean; cellular: boolean }; chatLock: boolean;
  marks?: 'ticks' | 'rings' | 'face' | 'words' | 'loop' | null;   // owner 15 Dec: this person's message-status style (lib/statusMarks)
};
export const HUSH_DEFAULTS: HushPrefs = {
  typingVisible: true, privateReactions: false, photoVisibility: 'everyone', whoCanCall: 'friends', callDataSaver: false, callChat: true, callEmoji: true, callSayName: false, callEffects: true, callSummaryShare: true, hideCallAddress: false, silenceUnknown: false,
  notif: { messages: true, groups: true, calls: true, moods: true, previews: true, senders: true },
  doubleTap: true, pullReply: true,
  defaultFadeSec: null, bubbleTheme: 'aqua', fontSize: 'm', enterToSend: false, autoDownload: { wifi: true, cellular: false }, chatLock: false,
};
export const FONT_SCALE: Record<HushPrefs['fontSize'], number> = { s: 0.88, m: 1, l: 1.15, xl: 1.3 };

type S = { prefs: HushPrefs; loaded: boolean; set: (p: HushPrefs) => void; load: (force?: boolean) => Promise<void> };
export const useHushPrefs = create<S>()((set, get) => ({
  prefs: HUSH_DEFAULTS, loaded: false,
  set: p => set({ prefs: { ...HUSH_DEFAULTS, ...p }, loaded: true }),
  async load(force) {
    if ((get().loaded && !force) || !online()) return;
    const mine = scope(); try { const r = await hushSettings<{ settings: HushPrefs }>(); if (same(mine)) get().set(r.settings); } catch { /* keep defaults */ }
  },
}));
onLeave(() => useHushPrefs.setState({ prefs: HUSH_DEFAULTS, loaded: false }));
