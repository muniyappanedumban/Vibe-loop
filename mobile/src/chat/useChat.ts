// Chat module state. Server-backed only (Chat needs the API — offline demo shows an honest sign-in prompt).
// Real-time: WebSocket gateway (src/lib/realtime.ts) when the admin `realtime` flag is on; 5 s polling is the fallback.
import { sendHelp } from '../lib/sendError';
import { AppState } from 'react-native';
import { create } from 'zustand';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, online, useSession, ApiError } from '../lib/api';
import { enqueue, isNetworkError, onSent, useOutbox } from '../lib/outbox';
import { UploadFile } from '../lib/uploads';
import { feature, useConfig } from '../lib/config';
import { onEvent, rtSend, useRealtime } from '../lib/realtime';
import { encryptFor, decrypt, Enc } from './e2ee';
import { lexText } from '../lib/lexicon';
import { PAGE } from '../lib/msgPages';
import { chatSync } from '../lib/chatSync';
const lastRead: Record<string, string> = {};
async function decryptAll(convId: string, ms: Msg[]) {
  // #293 Sealed v3 messages (groups too): decrypt with the Olm/Megolm machine; null → key not here yet.
  const v3 = ms.filter(m => (m.enc as any)?.v === 3 && m.plain === undefined);
  if (v3.length) {
    try {
      const S = require('./sealed/machine'); const me = useSession.getState().activeId;
      if (S.sealedSupported() && await chat.ensureSealed()) {
        const got: Record<string, string> = {}; const unv = new Set<string>();
        for (const m of v3) {
          const info = await S.openMessageInfo(convId, { id: m.id, senderId: m.from === 'me' ? me : m.from, at: m.at, enc: m.enc as any });
          got[m.id] = info?.text ?? '🔒 Waiting for this message’s key'; if (info?.unverified && m.from !== 'me') unv.add(m.id);
        }
        useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: (s.msgs[convId] ?? []).map(m => (got[m.id] !== undefined ? { ...m, plain: got[m.id], unverified: unv.has(m.id) } as any : m)) } }));
      }
    } catch { /* machine unavailable on this device: leave the lock shown */ }
    ms = ms.filter(m => (m.enc as any)?.v !== 3);
  }
  const c = useChat.getState().convs.find(x => x.id === convId); const peer = c && !c.group ? c.members[0]?.id : null; if (!peer) return;
  const todo = ms.filter(m => m.enc && m.plain === undefined); if (!todo.length) return;
  const out: Record<string, string> = {}; for (const m of todo) out[m.id] = (await decrypt(m.enc!, peer, m.from === 'me')) ?? '🔒 Can’t decrypt on this device';
  useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: (s.msgs[convId] ?? []).map(m => (out[m.id] !== undefined ? { ...m, plain: out[m.id] } : m)) } }));
}

export type CUser = { id: string; handle: string; name: string; hue: number; bio?: string; verified?: boolean; mood?: number | null; close?: boolean; bestie?: boolean; since?: number; avatar?: string | null; lastSeen?: number | null; flame?: number; moodDrop?: { moji: number; text?: string } | null };
export type Conv = { e2ee?: boolean; id: string; title: string; group: boolean; members: CUser[]; folder: string | null; muted: boolean; mutedUntil?: number | null; pinned: boolean; locked: boolean; theme: string | null; wallpaper?: string | null; wallpaperUrl?: string | null; fadeSec: number | null; request: boolean; archived?: boolean; unread: number; last: { text: string; at: number; from: string } | null };
export type Msg = { starLabel?: string | null; forwarded?: boolean; forwardedMany?: boolean; editCount?: number; id: string; convId: string; from: string; kind: 'text' | 'poll' | 'post' | 'draft' | 'viewonce' | 'ping' | 'system' | 'file' | 'voice' | 'snap' | 'call' | 'contact'; status?: 'sent' | 'delivered' | 'read' | null; durationSec?: number | null; enc?: Enc | null; plain?: string; attachment?: { url: string | null; name?: string; size?: number; mime: string; kind: string; locked?: boolean; durationSec?: number } | null; pending?: boolean; progress?: number; failed?: string; text: string; replyTo: { id: string; text: string; from: string } | null;
  reactions: { moji: number; by: string }[]; starred: boolean; pinned: boolean; edited: boolean; deleted: boolean; at: number; expiresAt: number | null; sendAt: number | null;
  poll: { q: string; options: { text: string; votes: number }[]; myVote: number | null } | null; ref: { type: 'post' | 'loop' | 'lifereel' | 'contact'; id: string; title: string; hue: number; name?: string; handle?: string; stats?: { drops?: number; reactions?: number; friends?: number } } | null; opened: boolean };
export type StatusMedia = { url: string; kind: 'image' | 'video'; mime?: string; size?: number; durationSec?: number | null };
export type Status = { pending?: boolean; progress?: number; failed?: string; media?: StatusMedia | null; id: string; by: CUser | string; kind: 'text' | 'mood' | 'photo' | 'video'; text: string; moji: number | null; bg: string | null; audience: string; at: number; expiresAt: number };
export type Town = { id: string; name: string; open: boolean; hue: number; about: string; members: number; role: string | null; channels: { id: string; name: string }[]; board: { id: string; text: string; at: number }[]; invite: string | null;
  rules?: string | null; approval?: boolean; requested?: boolean; pending?: number | null };
export type TMsg = { id: string; from: CUser | string; text: string; at: number };
export type Profile = { profile_video?: string | null; name: string; handle: string; social_bio: string; chat_bio: string; hidden: boolean; who_can_message: 'everyone' | 'friends' | 'nobody'; ghost_hours: boolean; focus_social_muted: boolean; social_private: boolean; chat_read_receipts: boolean; handle_changed_at?: number | null; mood?: number | null; avatar_social?: string | null; avatar_chat?: string | null; cover?: string | null; state?: string; pronouns?: string; links?: string[]; last_seen_visible?: boolean; country?: string; lang?: string };

type S = {
  ready: boolean; error: string | null; profile: Profile | null;
  friends: CUser[]; incoming: { id: string; from: CUser; at: number }[]; outgoing: { id: string; to: CUser; at: number }[];
  convs: Conv[]; msgs: Record<string, Msg[]>; older: Record<string, boolean>; statuses: Status[]; towns: Town[]; townMsgs: Record<string, TMsg[]>; pulse: { social: number; chat: number; detail?: { messages: number; requests: number; notices: number } };
};
const init: S = { ready: false, error: null, profile: null, friends: [], incoming: [], outgoing: [], convs: [], msgs: {}, older: {}, statuses: [], towns: [], townMsgs: {}, pulse: { social: 0, chat: 0 } };
export const useChat = create<S>()(() => init);
const set = useChat.setState; const get = useChat.getState;
// Server sends `by`/`from` as "me" | userId plus a `user` object; the UI wants "me" | User.
const normS = (xs: any[]): Status[] => xs.map(x => ({ ...x, by: x.by === 'me' ? 'me' : x.user ?? x.by }));
const normT = (xs: any[]): TMsg[] => xs.map(x => ({ ...x, from: x.from === 'me' ? 'me' : x.user ?? x.from }));
const sync = chatSync<Msg>({
  page: (id, c) => call<Msg[]>('GET', `/conv/${id}/messages?limit=${PAGE}${c ? `&before=${c.at}&beforeId=${encodeURIComponent(c.id)}` : ''}`),
  get: id => get().msgs[id] ?? [], older: id => get().older[id], account: () => useSession.getState().activeId,
  set: (id, rows, older) => { set(s => ({ msgs: { ...s.msgs, [id]: rows }, older: { ...s.older, [id]: older } })); decryptAll(id, rows); },
});
const wrap = async <T,>(p: Promise<T>) => { try { const r = await p; set({ error: null }); return r; } catch (e: any) { set({ error: e.message }); throw e; } };

export const chat = {
  reset: () => { sync.reset(); set(init); },
  convsSorted: () => get().convs.filter(c => !c.request).sort((a, b) => (b.last?.at ?? 0) - (a.last?.at ?? 0)),
  /** Offline cache: restore the last synced chats for the active account (read old chats without internet). */
  async hydrate() { const id = useSession.getState().activeId; if (!id) return; try { const raw = await AsyncStorage.getItem(`vibeloop-chat-cache-${id}`); if (raw && !get().ready) set({ ...JSON.parse(raw), ready: true, error: 'Offline — showing saved chats' }); } catch {} },
  /** Load chat data if a chat screen is opened directly (deep link, notification, Smart Jump). */
  ensure() { if (!get().ready && online()) return chat.loadAll().catch((e: any) => set({ error: e?.message ?? 'Couldn’t load chats' })); return Promise.resolve(); },
  /** Start the Sealed machine once per signed-in account (web + features.sealed). */
  async ensureSealed(): Promise<boolean> {
    const { activeId, token } = useSession.getState() as any; if (!activeId || !token) return false;
    if ((chat as any)._sealedFor === activeId) return true;
    try { const S = require('./sealed/machine'); if (!S.sealedSupported() || !feature('sealed')) return false; const ok = await S.startSealed(`@${activeId}:vibeloop`, token); if (ok) (chat as any)._sealedFor = activeId; return !!ok; } catch { return false; }
  },
  async loadAll() {
    if (!online()) return;
    await chat.hydrate();
    // Each part loads on its own: one switched-off or failing endpoint (e.g. Towns off → 403) must not leave the whole
    // inbox stuck on "Offline — showing saved chats". Only a real network failure keeps the offline banner; an expired
    // session (401) says so instead of pretending to be offline.
    const r = await Promise.allSettled([
      call<any>('GET', '/friends'), call<Conv[]>('GET', '/conv'), call<Status[]>('GET', '/status'), call<Town[]>('GET', '/towns'), call<Profile>('GET', '/me/profile'), call<any>('GET', '/pulse'),
    ]);
    const ok = <T,>(i: number, d: T): T => (r[i].status === 'fulfilled' ? (r[i] as PromiseFulfilledResult<any>).value : d);
    const errs = r.filter(x => x.status === 'rejected').map(x => (x as PromiseRejectedResult).reason);
    const fr = ok<any>(0, null), convs = ok<Conv[] | null>(1, null);
    const expired = errs.some(e => e instanceof ApiError && e.status === 401);
    const offline = errs.length > 0 && errs.every(e => isNetworkError(e));
    set(st => ({
      ready: true,
      error: expired ? 'Your session ended — sign in again' : offline ? 'Offline — showing saved chats' : convs === null ? (errs[0]?.message ?? 'Could not load chats') : null,
      ...(fr ? { friends: fr.friends, incoming: fr.incoming, outgoing: fr.outgoing } : {}),
      ...(convs ? { convs } : {}),
      statuses: normS(ok<any[]>(2, st.statuses as any) as any), towns: ok<Town[]>(3, st.towns), profile: ok<Profile | null>(4, st.profile), pulse: ok<any>(5, st.pulse),
    }));
  },
  async pulse() { if (online()) set({ pulse: await call('GET', '/pulse') }); },
  async refreshConvs() { if (online()) set({ convs: await call('GET', '/conv') }); },
  openConv: (id: string) => wrap(sync.open(id)),
  /** The page before the oldest message on screen. Safe to call twice: the second call waits for the first. */
  loadOlder: (id: string): Promise<void> => (online() ? wrap(sync.loadOlder(id)) : Promise.resolve()),
  /** Reload everything on screen, so deletes and edits made while we weren't listening show. */
  resync: (id: string) => sync.resync(id),
  /** After acting on a message: the newest page, plus the page around it when it is further up. */
  refreshMsg: (id: string, mid: string) => sync.refreshMsg(id, mid),
  /** Read receipts: tell the server everything up to the newest message from others is read (blue ticks for them). */
  async markRead(id: string) { const last = [...(get().msgs[id] ?? [])].reverse().find(m => m.from !== 'me' && !m.pending); if (!last || !feature('readReceipts') || lastRead[id] === last.id) return; lastRead[id] = last.id; if (!rtSend({ type: 'read', convId: id, upTo: last.id })) call('POST', `/conv/${id}/read`, { upTo: last.id }).catch(() => {}); },
  typing(id: string, on: boolean) { if (feature('typing')) rtSend({ type: 'typing', convId: id, on }); },
  /** End-to-end encrypted 1:1 text (NaCl box). Falls back to a clear error — never silently sends plaintext. */
  /** replyTo / sendAt stay outside the ciphertext (routing metadata). Returns keyChanged so the UI can warn. */
  async sendEncrypted(convId: string, peerId: string, text: string, meta: { replyTo?: string; sendAt?: number } = {}) { const { enc, keyChanged } = await encryptFor(peerId, text); await wrap(call('POST', `/conv/${convId}/messages`, { id: 'm_' + Math.random().toString(36).slice(2, 12), kind: 'text', enc, ...meta })); await Promise.all([chat.openConv(convId), chat.refreshConvs()]); return { keyChanged }; },
  async openSnap(convId: string, id: string) { const r = await wrap(call<any>('POST', `/messages/${id}/open`)); await chat.refreshMsg(convId, id); return r as { message: Msg; mediaUrl: string }; },
  /** Send now if possible; otherwise queue in the outbox (shows as pending, sends automatically later). */
  async send(convId: string, body: { text: string; kind?: string; replyTo?: string; poll?: { q: string; options: string[] }; viewOnce?: boolean; sendAt?: number; durationSec?: number; enc?: any; expireAfterSec?: number; urgent?: boolean }, file?: UploadFile) {
    // Sealed on: this path can't seal (only sendText → sealMessage can), so refuse rather than send unencrypted.
    { const { unsealedSendBlock } = require('./sealed/policy'); const b = unsealedSendBlock((useConfig.getState().cfg.features as any)?.sealed === true); if (b) { set({ error: b }); throw new Error(b); } }
    const id = 'm_' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
    const full = { ...body, id };
    if (!file) {
      try { await call('POST', `/conv/${convId}/messages`, full); await Promise.all([chat.openConv(convId), chat.refreshConvs()]); return; }
      catch (e: any) { if (!isNetworkError(e)) { set({ error: e.message }); throw e; } }
    }
    enqueue({ id, kind: 'msg', path: `/conv/${convId}/messages`, body: { ...full, kind: body.kind ?? (file ? 'file' : 'text') }, file, fileField: file ? 'attachment' : undefined, label: file ? `${body.kind === 'voice' ? 'Voice note' : body.kind === 'snap' ? lexText('Snap') : file.mime.startsWith('image/') ? 'Photo' : file.mime.startsWith('video/') ? 'Video' : 'File'} · ${file.name}` : `Message · ${body.text.slice(0, 40)}` });
  },
  /** Pending (outbox) messages for a conversation, rendered after the synced ones. */
  pendingFor(convId: string): Msg[] {
    return useOutbox.getState().items.filter(i => i.kind === 'msg' && i.path === `/conv/${convId}/messages`).map(i => ({ id: i.id, convId, from: 'me', kind: i.body.kind ?? 'text', text: i.body.text, replyTo: null, reactions: [], starred: false, pinned: false, edited: false, deleted: false, at: i.at, expiresAt: null, sendAt: null, poll: null, ref: null, opened: false, pending: true, progress: i.progress, failed: i.status === 'failed' ? sendHelp(i.errorStatus, i.error) : undefined, attachment: i.file ? { url: i.file.uri, name: i.file.name, size: i.file.size, mime: i.file.mime, kind: i.file.mime.startsWith('image/') ? 'image' : i.file.mime.startsWith('video/') ? 'video' : 'file' } : null }));
  },
  async msgAction(convId: string, id: string, action: 'react' | 'star' | 'pin' | 'vote' | 'open', body?: any) { const r = await wrap(call<any>('POST', `/messages/${id}/${action}`, body)); await chat.refreshMsg(convId, id); return r; },
  async edit(convId: string, id: string, text: string) { await wrap(call('PATCH', `/messages/${id}`, { text })); await chat.refreshMsg(convId, id); },
  async undo(convId: string, id: string) { await wrap(call('DELETE', `/messages/${id}`)); await chat.refreshMsg(convId, id); },
  /** V7: Delete for me — hidden on this account only; everyone else keeps it. */
  async hideForMe(convId: string, id: string) { await wrap(call('POST', `/messages/${id}/hide`)); set({ msgs: { ...get().msgs, [convId]: (get().msgs[convId] ?? []).filter(m => m.id !== id) } }); },
  /** V7: shared photos & videos / files / links of one chat (newest first). */
  async convMedia(convId: string, kind: 'media' | 'files' | 'links', before?: number | null) { return call<{ items: any[]; next: number | null }>('GET', `/conv/${convId}/media?kind=${kind}${before ? `&before=${before}` : ''}`); },
  async forward(convId: string, id: string, to: string) { await wrap(call('POST', `/messages/${id}/forward`, { convId: to })); await chat.refreshConvs(); },
  async patchConv(id: string, body: Partial<{ folder: string | null; muted: boolean; muteForMin: number; pinned: boolean; locked: boolean; theme: string; wallpaper: string; fadeSec: number | null; accept: boolean }>) {
    const c = await wrap(call<Conv>('PATCH', `/conv/${id}`, body)); set(s => ({ convs: s.convs.map(x => (x.id === id ? { ...x, ...c } : x)) })); return c;
  },
  /** Server-side archive (Hush Control Room); GET /conv carries `archived`. */
  async archive(id: string, archived: boolean) { await wrap(call('POST', `/conv/${id}/archive`, { archived })); set(s => ({ convs: s.convs.map(x => (x.id === id ? { ...x, archived } : x)) })); },
  async newConv(members: string[], title?: string) { const c = await wrap(call<Conv>('POST', '/conv', { members, title })); await chat.refreshConvs(); return c; },
  async lookup(handle: string) { return wrap(call<CUser>('GET', `/users/lookup?handle=${encodeURIComponent(handle)}`)); },
  async friendRequest(handle: string) { await wrap(call('POST', '/friends/request', { handle })); await chat.loadFriends(); },
  async answer(id: string, ok: boolean) { await wrap(call('POST', `/friends/requests/${id}/${ok ? 'accept' : 'decline'}`)); await chat.loadFriends(); },
  async unfriend(id: string) { await wrap(call('DELETE', `/friends/${id}`)); await chat.loadFriends(); },
  async friendFlag(id: string, body: { close?: boolean; bestie?: boolean }) { await wrap(call('PATCH', `/friends/${id}`, body)); await chat.loadFriends(); },
  async loadFriends() { const fr = await call<any>('GET', '/friends'); set({ friends: fr.friends, incoming: fr.incoming, outgoing: fr.outgoing }); },
  async ping(to: string, moji: number, kind: 'wave' | 'heart' | 'ping') { await wrap(call('POST', '/pings', { to, moji, kind })); },
  /** Photo/video Moods upload through the outbox (resumable, survives offline) and then POST /status with attachment {url}. */
  async postStatus(body: { kind: 'text' | 'mood' | 'photo' | 'video' | 'voice'; text?: string; moji?: number; bg?: string; audience: string; audienceIds?: string[]; hideFrom?: string[] }, file?: UploadFile) {
    if (file) { const id = 'st_' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36); enqueue({ id, kind: 'post', path: '/status', body: { ...body, id }, file, fileField: 'attachment', label: `Mood · ${body.kind === 'video' ? 'Video' : body.kind === 'voice' ? 'Voice' : 'Photo'}` }); return; }
    await wrap(call('POST', '/status', body)); set({ statuses: normS(await call('GET', '/status')) });
  },
  async loadStatuses() { if (online()) set({ statuses: normS(await call('GET', '/status')) }); },
  /** Photo/video Moods still uploading (outbox) — shown first in the Moods grid with progress. */
  pendingStatuses(): Status[] {
    return useOutbox.getState().items.filter(i => i.path === '/status' && i.file).map(i => ({ id: i.id, by: 'me', kind: i.body.kind, text: i.body.text ?? '', moji: null, bg: i.body.bg ?? null, audience: i.body.audience, at: i.at, expiresAt: i.at + 86400_000, pending: true, progress: i.progress, failed: i.status === 'failed' ? sendHelp(i.errorStatus, i.error) : undefined, media: { url: i.file!.uri, kind: i.file!.mime.startsWith('video/') ? 'video' : 'image' } }));
  },
  async replyStatus(id: string, text: string) { { const b = require('./sealed/policy').unsealedSendBlock((useConfig.getState().cfg.features as any)?.sealed === true); if (b) throw new Error(b); } await wrap(call('POST', `/status/${id}/reply`, { text })); await chat.refreshConvs(); },
  async deleteStatus(id: string) { await wrap(call('DELETE', `/status/${id}`)); set({ statuses: normS(await call('GET', '/status')) }); },
  async loadTowns() { set({ towns: await call('GET', '/towns') }); },
  async createTown(name: string, open: boolean, about: string) { const t = await wrap(call<Town>('POST', '/towns', { name, open, about })); await chat.loadTowns(); return t; },
  async town(id: string) { const t = await wrap(call<Town>('GET', `/towns/${id}`)); set(s => ({ towns: s.towns.some(x => x.id === id) ? s.towns.map(x => (x.id === id ? t : x)) : [...s.towns, t] })); return t; },
  async joinTown(id: string, code?: string, acceptRules?: boolean) { const r = await wrap(call<any>('POST', `/towns/${id}/join`, { code, acceptRules })); await chat.loadTowns(); return r; },
  async leaveTown(id: string) { await wrap(call('POST', `/towns/${id}/leave`)); await chat.loadTowns(); },
  async townMsgs(id: string, cid: string) { const m = normT(await call<any[]>('GET', `/towns/${id}/channels/${cid}/messages`)); set(s => ({ townMsgs: { ...s.townMsgs, [`${id}/${cid}`]: m } })); },
  async townSend(id: string, cid: string, text: string) { await wrap(call('POST', `/towns/${id}/channels/${cid}/messages`, { text })); await chat.townMsgs(id, cid); },
  async townBoard(id: string, text: string) { await wrap(call('POST', `/towns/${id}/board`, { text })); await chat.town(id); },
  async townInvite(id: string) { await wrap(call('POST', `/towns/${id}/invite`)); return chat.town(id); },
  async townChannel(id: string, name: string) { await wrap(call('POST', `/towns/${id}/channels`, { name })); return chat.town(id); },
  async share(convId: string, type: 'post' | 'loop', id: string, note?: string) { await wrap(call('POST', '/bridge/share', { convId, type, id, note })); await chat.refreshConvs(); },
  async search(q: string, convId?: string, f: { sender?: string; since?: number; type?: string } = {}) {
    const extra = Object.entries(f).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => `&${k}=${encodeURIComponent(String(v))}`).join('');
    return wrap(call<Msg[]>('GET', `/search/messages?q=${encodeURIComponent(q)}${convId ? `&convId=${encodeURIComponent(convId)}` : ''}${extra}`)); },
  async saveProfile(p: Partial<Profile>) { const r = await wrap(call<Profile>('PATCH', '/me/profile', p)); set({ profile: r }); return r; },
  async changeHandle(handle: string) { const r = await wrap(call<any>('POST', '/me/handle', { handle })); await chat.loadAll(); return r; },
};
export const uname = (u: CUser | string | undefined, friends: CUser[] = []) => (typeof u === 'string' ? (u === 'me' ? 'You' : friends.find(f => f.id === u)?.name ?? '') : u?.name ?? '');
export const memberOf = (c: Conv, id: string) => c.members.find(m => m.id === id);

// Persist a compact cache per account so Hush works offline (last 200 messages per chat).
let saveT: any = null;
useChat.subscribe(st => {
  const id = useSession.getState().activeId; if (!id || !st.ready) return;
  clearTimeout(saveT); saveT = setTimeout(() => {
    const msgs = Object.fromEntries(Object.entries(st.msgs).map(([k, v]) => [k, v.slice(-200)]));
    AsyncStorage.setItem(`vibeloop-chat-cache-${id}`, JSON.stringify({ profile: st.profile, friends: st.friends, incoming: st.incoming, outgoing: st.outgoing, convs: st.convs, msgs, statuses: st.statuses, towns: st.towns, townMsgs: st.townMsgs })).catch(() => {});
  }, 800);
});
// When the outbox delivers a message, refresh that chat.
onSent(it => { if (it.path === '/status') chat.loadStatuses().catch(() => {}); if (it.kind === 'msg') { const conv = it.path.split('/')[2]; chat.openConv(conv).catch(() => {}); chat.refreshConvs().catch(() => {}); } });

// Live updates from the WebSocket gateway: refetch only what changed.
const live = new Set<string>(); export const watchConv = (id: string | null, on: boolean) => { if (id) on ? live.add(id) : live.delete(id); };
onEvent('message.new', ev => { if (live.has(ev.convId)) chat.openConv(ev.convId).then(() => chat.markRead(ev.convId)).catch(() => {}); else rtSend({ type: 'delivered', convId: ev.convId, upTo: ev.message?.id }); chat.refreshConvs().catch(() => {}); });
onEvent('message.updated', ev => { if (ev.message?.id) sync.put(ev.convId, ev.message); if (live.has(ev.convId)) chat.openConv(ev.convId).catch(() => {}); });
onEvent('receipt', ev => { if (live.has(ev.convId)) chat.openConv(ev.convId).catch(() => {}); });
onEvent('conv.updated', () => { chat.refreshConvs().catch(() => {}); });
// STUDIO-031: the inbox could keep "Offline — showing saved chats" after the connection came back (or after the app was
// recreated mid-load) until something else reloaded it. Reload once when we're online again or the app returns to the
// foreground while that offline banner is showing.
const OFFLINE_MSG = 'Offline — showing saved chats';
const retryIfStale = () => { const s = useChat.getState() as any; if (s.error === OFFLINE_MSG && online()) chat.loadAll().catch(() => {}); };
useOutbox.subscribe((st, prev) => { if (st.online && !prev.online) retryIfStale(); });
AppState.addEventListener('change', s => { if (s === 'active') retryIfStale(); });
setInterval(() => { if (useOutbox.getState().online) retryIfStale(); }, 15_000);  // NetInfo can stay 'online' while one load failed

// Back online after a dropped connection: whatever arrived, changed or was deleted in the gap was never pushed to us.
let wasLive = false;
useRealtime.subscribe((s, p) => {
  if (s.status === p.status) return;
  if (s.status === 'live') { if (wasLive) { sync.markStale(); live.forEach(id => chat.resync(id).then(() => chat.markRead(id)).catch(() => {})); chat.refreshConvs().catch(() => {}); } wasLive = true; }
});
// Without the socket, polling covers only the newest page. Older loaded pages are re-read one at a time (chatSync.sweep), never in the background.
setInterval(() => { if (AppState.currentState === 'active' && online() && useRealtime.getState().status !== 'live') live.forEach(id => { sync.sweep(id, Date.now()).catch(() => {}); }); }, 15_000);
