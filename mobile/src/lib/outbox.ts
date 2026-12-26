// Offline outbox: anything created without internet (Hush messages & files, Glow Drops & Blinks) is queued here,
// persisted on the device, and sent automatically when the connection returns. Client ids make retries idempotent.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import NetInfo from '@react-native-community/netinfo';
import { AppState } from 'react-native';
import { call, useSession, ApiError, registerOutboxPurge } from './api';
import { nextDelay } from './retryPolicy';
import { waitsForEarlier } from './outOrder';
import { blinkChoice } from './blinkAudience';
import { useConfig } from './config';
import { staleUnsent } from './unsentRules';
import { waitsWifi } from './bigOnWifi';
import { uploadResumable, UploadFile, UploadState, UploadPaused, fileSize } from './uploads';

export type OutKind = 'msg' | 'post' | 'spark';
export type OutItem = { id: string; account: string; kind: OutKind; path: string; body: any; file?: UploadFile; fileField?: 'mediaUrl' | 'attachment'; up?: UploadState;
  status: 'queued' | 'sending' | 'failed' | 'paused'; error?: string; errorStatus?: number; tries?: number; nextAt?: number; progress?: number; at: number; label: string };
type S = { items: OutItem[]; online: boolean; wifiBig?: boolean; net?: string | null };
export const useOutbox = create<S>()(persist((): S => ({ items: [], online: true }), { name: 'vibeloop-outbox', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ items: s.items, wifiBig: s.wifiBig }) as any }));
const set = (fn: (s: S) => Partial<S>) => useOutbox.setState(fn as any);
registerOutboxPurge(account => set(s => ({ items: s.items.filter(i => i.account !== account) })));
// Unsent things of an account no longer on this phone (counted from when each was written), seen and sent by that account only, and are deleted when it doesn't come back.
const tidy = () => { if (!useOutbox.persist.hasHydrated() || !useSession.persist.hasHydrated()) return; const { items } = useOutbox.getState(); const here = useSession.getState().accounts.map(a => a.id); const old = staleUnsent(items, here, Date.now()); if (old.length) set(s => ({ items: s.items.filter(i => !old.includes(i.id)) })); };
useOutbox.persist.onFinishHydration(tidy); useSession.persist.onFinishHydration(tidy); tidy();
const patch = (id: string, p: Partial<OutItem>) => set(s => ({ items: s.items.map(i => (i.id === id ? { ...i, ...p } : i)) }));

/** `owner`: whose item it is, when that was known earlier than now (a send that failed after an account switch is still its author's). */
export function enqueue(it: Omit<OutItem, 'status' | 'at' | 'account'>, owner?: string | null) {
  const account = owner ?? useSession.getState().activeId ?? 'none';
  set(s => ({ items: [...s.items.filter(x => x.id !== it.id), { ...it, account, status: 'queued', at: Date.now() }] }));
  flush();
}
export const isNetworkError = (e: any) => e instanceof ApiError && e.status === 0;
/** Is this big post waiting for Wi-Fi, because the person asked for it (features.bigOnWifi)? */
export const heldForWifi = (it: OutItem): boolean => { const s = useOutbox.getState(); return waitsWifi(it, (useConfig.getState().cfg.features as any).bigOnWifi === true, s.wifiBig === true, s.net); };
export const setWifiBig = (on: boolean) => { set(() => ({ wifiBig: on })); flush(); };
let running = false, again = false; const listeners = new Set<(it: OutItem, result: any) => void>();
export const onSent = (fn: (it: OutItem, result: any) => void) => { listeners.add(fn); return () => listeners.delete(fn); };

/** Why a waiting message may not go any more; '' = not yet known, it stays in the queue; null = it may go. Set by the chat store: a chat may have become encrypted since it was written. */
export const outGate: { no: (it: OutItem) => string | null; /** Words of an encrypted chat wait locked (body.lock); the chat store encrypts them for the others at the moment they go. */ locked: (it: OutItem) => Promise<any> } = { no: () => null, locked: () => Promise.reject(new ApiError(409, 'Not sent')) };
export async function flush() {
  if (running) { again = true; return; } const sess = useSession.getState(); if (sess.mode !== 'online' || !sess.token) return;
  running = true;
  try {
    // call()/uploads read the token at request time, so stop the moment the active account changes: otherwise account
    // A's queued Hush messages or Drops would be sent (and published) with account B's token.
    const stillMine = (it: OutItem) => { const now = useSession.getState(); return now.mode === 'online' && now.activeId === it.account && !!now.token; };   // a renewed token is still the same account
    for (const it of useOutbox.getState().items.filter(i => i.account === sess.activeId && i.status !== 'failed' && i.status !== 'paused' && !((i.nextAt ?? 0) > Date.now()))) {
      if (!stillMine(it)) break;
      if (waitsForEarlier(it, useOutbox.getState().items)) continue;   // a chat's words arrive in the order they were written
      if (heldForWifi(it)) continue;   // stays in the list, goes by itself on Wi-Fi
      const no = blinkChoice(it.path, it.body, (useConfig.getState().cfg.features as any).blinkChoose === true); if (no) { patch(it.id, { status: 'failed', error: no, errorStatus: 422 }); continue; }   // kept, shown, never sent; its file isn't uploaded either
      const shut = outGate.no(it); if (shut === '') continue; if (shut) { patch(it.id, { status: 'failed', error: shut, errorStatus: 409 }); continue; }   // Retry asks again; it never goes as plain text
      patch(it.id, { status: 'sending', error: undefined });
      let moved = false;
      try {
        const body = { ...it.body };
        if (it.file) { const size = await fileSize(it.file.uri).catch(() => 0); if (size && size !== it.file.size) { it.file = { ...it.file, size }; patch(it.id, { file: it.file }); } }  // the real size, not the picker's
        if (it.file) {
          const done = await uploadResumable(it.file, it.up ?? {}, up => { if ((up.received ?? 0) > (it.up?.received ?? 0)) moved = true; patch(it.id, { up }); }, p => patch(it.id, { progress: p }), () => pausing.has(it.id));
          if (it.fileField === 'attachment') body.attachment = { url: done.url, name: it.file.name, size: it.file.size, mime: done.mime, kind: done.kind, ...(body.attachmentPoster ? { poster: body.attachmentPoster } : {}) };   // CALLS_15DEC #13 a video's cover
          else body.mediaUrl = done.url;
        }
        delete body.attachmentPoster;
        if (!stillMine(it)) { patch(it.id, { status: 'queued', error: undefined }); break; }
        const res = it.body?.lock ? await outGate.locked(it) : await call<any>('POST', it.path, body);  // no await between the check and call() reading the token
        pausing.delete(it.id);   // a pause that came during the last chunk is spent
        set(s => ({ items: s.items.filter(x => x.id !== it.id), online: true }));
        listeners.forEach(fn => fn(it, res));
      } catch (e: any) {
        if (!stillMine(it)) { patch(it.id, { status: 'queued', error: undefined }); break; }   // an account switch, not a lost connection
        if (e instanceof UploadPaused) { pausing.delete(it.id); patch(it.id, { status: 'paused', error: undefined }); continue; }
        if (isNetworkError(e)) { patch(it.id, { status: 'queued', error: 'Waiting for connection' }); set(() => ({ online: false })); break; }
        const tries = moved ? 0 : it.tries ?? 0; const wait = nextDelay(e?.status, tries, e?.retryAfter);   // progress starts the count again
        if (wait != null) { patch(it.id, { status: 'queued', tries: tries + 1, nextAt: Date.now() + wait, error: 'Trying again soon' }); continue; }
        patch(it.id, { status: 'failed', error: e.message, errorStatus: e?.status });
      }
    }
  } finally { running = false; if (again) { again = false; setTimeout(flush, 0); } }   // something was added meanwhile
}
/** Curated #007: pause a big upload between 5 MB chunks; resume continues from where the server stopped (no duplicate). */
const pausing = new Set<string>();
export const pause = (id: string) => { const it = useOutbox.getState().items.find(x => x.id === id); if (!it) return; if (it.status === 'sending') pausing.add(id); else if (it.status === 'queued') patch(id, { status: 'paused' }); };
export const resume = (id: string) => { pausing.delete(id); patch(id, { status: 'queued', error: undefined, tries: 0, nextAt: undefined }); flush(); };
export const retry = (id: string) => { patch(id, { status: 'queued', error: undefined, tries: 0, nextAt: undefined }); flush(); };
export const discard = (id: string) => set(s => ({ items: s.items.filter(x => x.id !== id) }));

// Auto-flush on reconnect, foreground and every 10 s.
NetInfo.addEventListener(st => { const on = !!st.isConnected && st.isInternetReachable !== false; set(() => ({ online: on, net: st.type })); if (on) flush(); });
AppState.addEventListener('change', s => { if (s === 'active') flush(); });
setInterval(() => { if (AppState.currentState !== 'background' && useOutbox.getState().items.length) flush(); }, 10_000);   // paused in the background; 'active' flushes on resume (vibeloop8)
