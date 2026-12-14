// R179 download manager runner (features.downloadManager, OFF): keeps the list (lib/downloadQueue.ts) on this phone, per account,
// and does the file work. Each download asks the server first (GET /posts/{pid}/download?item=N: a signed link only while the author
// allows downloads), then saves into this app's own folder with progress; at most two at once. Web has no app folder: the browser
// gets the signed link. An account's downloads go when the account leaves this phone (onForgetAccount).
import { Platform, Linking } from 'react-native';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, useSession, onForgetAccount } from './api';
import { reduce, empty, next, settle, refParts, type Action, type Kind, type Queue } from './downloadQueue';

type S = { byAccount: Record<string, Queue> };
export const useDownloads = create<S>()(persist((): S => ({ byAccount: {} }), { name: 'vibeloop-downloads', storage: createJSONStorage(() => AsyncStorage) }));
const me = () => useSession.getState().activeId ?? '';
export const queueOf = (s: S, account = me()) => s.byAccount[account] ?? empty;
const send = (a: Action, account = me()) => useDownloads.setState(s => ({ byAccount: { ...s.byAccount, [account]: reduce(queueOf(s, account), a) } }));

const running = new Map<string, { cancelAsync?: () => Promise<void> }>();
let FS: any = null;
const fs = async () => (FS ??= await import('expo-file-system/legacy'));
const folder = async () => { const f = await fs(); const d = f.documentDirectory + 'downloads/'; await f.makeDirectoryAsync(d, { intermediates: true }).catch(() => {}); return d; };

async function run(id: string, account: string) {
  const it = queueOf(useDownloads.getState(), account).items.find(i => i.id === id); if (!it) return;
  send({ t: 'start', id }, account);
  try {
    const { pid, item } = refParts(it.ref);
    const r = await call<{ url: string }>('GET', `/posts/${encodeURIComponent(pid)}/download?item=${item}`);   // the author's setting, asked now
    const url = useSession.getState().apiUrl + r.url;
    if (Platform.OS === 'web') { await Linking.openURL(url); send({ t: 'done', id, localUri: url, size: 0 }, account); return; }
    const f = await fs(); const to = (await folder()) + `${id}-${it.name}`;
    const task = f.createDownloadResumable(url, to, {}, (p: any) => send({ t: 'progress', id, received: p.totalBytesWritten, total: p.totalBytesExpectedToWrite }, account));
    running.set(id, task);
    const out = await task.downloadAsync();
    if (!out || (out.status && out.status >= 400)) throw new Error(`HTTP ${out?.status ?? '?'}`);
    const info = await f.getInfoAsync(out.uri); send({ t: 'done', id, localUri: out.uri, size: (info as any).size ?? 0 }, account);
  } catch (e: any) {
    if (queueOf(useDownloads.getState(), account).items.find(i => i.id === id)?.state === 'cancelled') return;
    send({ t: 'fail', id, error: e?.status === 403 || e?.status === 404 ? 'The author doesn\'t allow downloads of this' : 'The download didn\'t finish' }, account);
  } finally { running.delete(id); pump(account); }
}
export function pump(account = me()) { for (const id of next(queueOf(useDownloads.getState(), account))) if (!running.has(id)) run(id, account); }

const nid = () => `dl_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;
export const downloads = {
  add(ref: string, name: string, kind: Kind) { send({ t: 'add', id: nid(), ref, name, kind, at: Date.now() }); pump(); },
  async cancel(id: string) { send({ t: 'cancel', id }); try { await running.get(id)?.cancelAsync?.(); } catch {} },
  retry(id: string) { send({ t: 'retry', id }); pump(); },
  async removeLocal(id: string) {
    const it = queueOf(useDownloads.getState()).items.find(i => i.id === id);
    if (it?.localUri && Platform.OS !== 'web') { try { (await fs()).deleteAsync(it.localUri, { idempotent: true }); } catch {} }
    send({ t: 'remove', id });
  },
  /** When a page with downloads opens: what closing the app cut off goes on, and files are found after an update of the app. */
  async resume() {
    const account = me(); if (!account || Platform.OS === 'web') return; const dir = await folder().catch(() => null);
    const was = queueOf(useDownloads.getState(), account), now = settle(was, i => running.has(i), dir);
    if (now !== was) useDownloads.setState(s => ({ byAccount: { ...s.byAccount, [account]: now } })); pump(account);
  },
};

onForgetAccount(account => {
  const q = useDownloads.getState().byAccount[account];
  if (q && Platform.OS !== 'web') fs().then(f => q.items.forEach(i => i.localUri && f.deleteAsync(i.localUri, { idempotent: true }).catch(() => {}))).catch(() => {});
  useDownloads.setState(s => { const { [account]: _gone, ...rest } = s.byAccount; return { byAccount: rest }; });
});
