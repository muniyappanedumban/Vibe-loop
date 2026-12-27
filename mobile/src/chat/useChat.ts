// Chat module state. Server-backed only (Chat needs the API — offline demo shows an honest sign-in prompt).
// Real-time: WebSocket gateway (src/lib/realtime.ts) when the admin `realtime` flag is on; 5 s polling is the fallback.
import type { GroupKind } from './groupKinds';
import { blankRow, draftRow, quoteOf } from '../lib/draftMsg';
import { MEMBER_PAGE } from './groupMembers';
import { atMost } from '../lib/nearScreen';
import { CANT_OPEN } from '../lib/encryptionWords';
import { sendHelp } from '../lib/sendError';
import { sendOnce, shown, TAP_MS } from '../lib/sendOnce';
import { AppState } from 'react-native';
import { create } from 'zustand';
import { useShallow } from 'zustand/react/shallow';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { seal as sealCache, open as openCache, forget as forgetCacheKey } from './cacheSeal';
import { starredAllPath } from './starRules';
import { call, keepName, online, useSession, ApiError, onForgetAccount } from '../lib/api';
onForgetAccount(id => { forgetCacheKey(id).catch(() => {}); });   // L1512: every way out of an account takes its cache key (a sealed cache left behind can't be read)
import { enqueue, flush, isNetworkError, onSent, outGate, useOutbox } from '../lib/outbox';
import { textsWaiting } from '../lib/outOrder';
import { UploadFile } from '../lib/uploads';
import { feature, useConfig } from '../lib/config';
import { onEvent, rtSend, useRealtime } from '../lib/realtime';
import { encryptFor, decrypt, ensureKeys, lockOwn, openOwn, senderState, Enc } from './e2ee';
import { packMedia, parseMedia, type SealedFile } from './sealMediaCore';
import { CHAT_UNKNOWN } from '../lib/sealRule';
import { chatOf, dmWith, loaded, mayGoPlain, noteSealed, NOT_LOCKED, OLD_PLAIN, outKind, sealBy, toMyself } from './sealGate';
import { lexText } from '../lib/lexicon';
import { chatMayLoad } from '../lib/vaultState';
import { PAGE } from '../lib/msgPages';
import { keepSame } from '../lib/keepSame';
import { forDisk } from '../lib/diskMsgs'; import { keepHere, toTell } from '../lib/secretKeep';
import { chatSync } from '../lib/chatSync';
import { onLeave, same, scope, type Scope } from '../lib/accountScope';
import { openOnce } from './openOnce';
import { dropOnce } from './sealedOnce';
import { gateSync } from '../lib/gateSync';
const lastRead: Record<string, string> = {};
/** What encrypted messages say, by id. */
async function openWords(convId: string, todo: Msg[]) {
  const c = useChat.getState().convs.find(x => x.id === convId); const peer = c && !c.group ? c.members[0]?.id : null;
  const out: Record<string, string> = {}; const unv: Record<string, boolean> = {}; const keyNote: Record<string, 'first' | 'changed'> = {};
  let synced = false;   // new keys are fetched once for all of them
  for (const m of todo) {
    if ((m.enc as any)?.v === 3) {   // R23 Sealed (Megolm): 1:1 and groups; only where the engine runs (web today)
      const S = await import('./sealed/machine'); const me = useSession.getState().activeId ?? '';
      if (!synced && S.sealedReadyFor(me)) { await S.syncSealed().catch(() => {}); synced = true; }
      const r = S.sealedReadyFor(me) ? await S.openMessageInfo(convId, { id: m.id, senderId: m.from === 'me' ? me : m.from, at: m.at, enc: m.enc as any }, true) : null;
      out[m.id] = r?.text ?? CANT_OPEN; if (r?.unverified) unv[m.id] = true; continue;
    }
    if (!peer) continue; const txt = await decrypt(m.enc!, peer, m.from === 'me'); out[m.id] = txt ?? CANT_OPEN;
    if (txt != null && m.from !== 'me' && m.enc?.senderKey) { const st = await senderState(peer, m.enc.senderKey); if (st !== 'known') keyNote[m.id] = st; }      // R162: a first key on this phone, or a key that changed
  }
  return { c, out, unv, keyNote };
}
/** A sealed photo/video message: its caption is what the rest of the app reads (lists, catch-up, backup); the files go to the bubble. */
const words = (p: string) => { const md = parseMedia(p); return md ? { plain: md.text, media: md.files } : { plain: p }; };
async function decryptAll(convId: string, ms: Msg[]) {
  const mine = scope(); const todo = ms.filter(m => m.enc && m.plain === undefined); if (!todo.length) return;
  const { c, out, unv, keyNote } = await openWords(convId, todo);
  if (!same(mine)) return;
  if (Object.values(out).some(x => x !== CANT_OPEN)) noteSealed(useSession.getState().activeId, convId, !!c && chatOf(c).sealed === true).catch(() => {});
  useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: (s.msgs[convId] ?? []).map(m => (out[m.id] !== undefined ? { ...m, ...words(out[m.id]), ...(unv[m.id] ? { unverified: true } : {}), ...(keyNote[m.id] ? { keyState: keyNote[m.id] } : {}) } : m)) } }));
}

export type CUser = { id: string; handle: string; name: string; hue: number; bio?: string; verified?: boolean; mood?: number | null; close?: boolean; bestie?: boolean; since?: number; avatar?: string | null; lastSeen?: number | null; flame?: number; /** the last day I wrote to them, and they to me (friendRings) */ wrote?: [number | null, number | null]; moodDrop?: { moji: number; text?: string } | null };
export type ChatPrivacy = { offered: boolean; chosen: number | null; inForce: boolean; since?: number | null; options: number[]; words?: string };   // R44 #4 (vibeloop2 4e811732)
/** The chat list. A big group brings its first members and memberCount (R164, chat/groupMembers.ts); a server without the members table sends everybody. */
const CONVS = `/conv?memberLimit=${MEMBER_PAGE}`;
export type Conv = { /** a secret chat of two, since when (lib/secretKeep.ts) */ secretMode?: { mine: boolean; at: number } | null; /** messages go this many seconds after they are read (vanishLook) */ vanish?: { sec: number; how: 'Dust' | 'Melt' | 'Burn'; mine: boolean } | null; /** the chat of a shop order; store: only for the store's side */ shopOrder?: { order: string; part: string; store: string | null }; /** what the group is, said by its admins (groupKinds) */ kind?: GroupKind; /** kept private (privateChatMode): no forward, save or export; who turned it on */ privateMode?: { mine: boolean; by?: string[]; at?: number } | null; /** how many were unread when I opened this group just now (Catch me up) */ openedUnread?: number; /** everybody in a big group, me too; only when `members` is a part of them */ memberCount?: number; /** false: only admins and people they picked post here */ canPost?: boolean; /** this group's admins turned view once off */ noViewOnce?: boolean; moodBubbles?: Record<string, string>; module?: 'hush' | 'glow'; privacy?: ChatPrivacy; e2ee?: boolean; /** "Message yourself": nobody else is in it */ self?: boolean; id: string; title: string; group: boolean; members: CUser[]; folder: string | null; muted: boolean; mutedUntil?: number | null; pinned: boolean; locked: boolean; theme: string | null; wallpaper?: string | null; wallpaperUrl?: string | null; fadeSec: number | null; request: boolean; link?: { until: number; files: boolean; mine: boolean }; archived?: boolean; unread: number; last: { text: string; at: number; from: string; /** what it is when it has no words (routes_chat.last_kind) */ what?: string; kind?: string; /** chatSendFx: "hush" (the list says Hidden message) */ effect?: string } | null; /** chatRoomMood: my chat mood here (chat_moods) */ roomMood?: string | null };
export type Msg = { /** the server let it go, it is only on this phone (secret chat) */ onPhone?: boolean; wordLink?: { post: string; by: string; url: string }; sealedOnce?: boolean; automatic?: boolean; selfie?: boolean; round?: boolean; keyState?: 'first' | 'changed'; media?: SealedFile[]; forwarded?: boolean; forwardedMany?: boolean; editCount?: number; unverified?: boolean; silent?: boolean; starLabel?: string | null; id: string; convId: string; from: string; kind: 'text' | 'poll' | 'post' | 'draft' | 'viewonce' | 'ping' | 'system' | 'file' | 'voice' | 'snap' | 'call' | 'contact'; status?: 'sent' | 'delivered' | 'read' | null; durationSec?: number | null; enc?: Enc | null; plain?: string; attachment?: { url: string | null; name?: string; size?: number; mime: string; kind: string; locked?: boolean; durationSec?: number } | null; pending?: boolean; progress?: number; failed?: string; text: string; replyTo: { id: string; text: string; from: string } | null;
  /** tok: a LoopVib mood reaction (chatMoodSet), moji stays for older apps; effect: the send effect (chatSendFx) */ reactions: { moji: number; by: string; tok?: string }[]; effect?: string; starred: boolean; pinned: boolean; edited: boolean; deleted: boolean; at: number; expiresAt: number | null; sendAt: number | null;
  poll: { /** one answer is right (quizPolls); `right` comes after my own answer */ quiz?: boolean; right?: number; why?: string; q: string; options: { text: string; votes: number; pic?: string | null }[]; myVote: number | null } | null; ref: { type: 'post' | 'loop' | 'lifereel' | 'contact' | 'album' | 'mood' | 'photoChain' | 'profile' | 'learn'; id: string; title: string; /** LoopVib's message about a payment: its id in Transactions */ bill?: string; /** a shop order the store accepted */ order?: string; hue: number; gone?: boolean; name?: string; handle?: string; stats?: { drops?: number; reactions?: number; friends?: number } } | null; opened: boolean };
export type StatusMedia = { url: string; kind: 'image' | 'video'; mime?: string; size?: number; durationSec?: number | null; /** the look it is shown with (features.snapFirst) */ lens?: string };
export type Status = { /** I have opened it (the list only) */ seen?: boolean; city?: string; canReact?: boolean; canReply?: boolean; pending?: boolean; progress?: number; failed?: string; media?: StatusMedia | null; id: string; by: CUser | string; kind: 'text' | 'mood' | 'photo' | 'video'; text: string; moji: number | null; bg: string | null; audience: string; at: number; expiresAt: number };
export type Town = { id: string; name: string; open: boolean; hue: number; about: string; members: number; role: string | null; channels: { id: string; name: string }[]; board: { id: string; text: string; at: number }[]; invite: string | null;
  rules?: string | null; approval?: boolean; requested?: boolean; pending?: number | null };
export type TMsg = { id: string; from: CUser | string; text: string; at: number };
export type Profile = { profile_video?: string | null; moving_face?: unknown; name: string; handle: string; social_bio: string; chat_bio: string; hidden: boolean; who_can_message: 'everyone' | 'friends' | 'nobody'; ghost_hours: boolean; ghost_at?: { start: number; end: number; tz?: number } | null; focus_social_muted: boolean; social_private: boolean; chat_read_receipts: boolean; handle_changed_at?: number | null; mood?: number | null; avatar_social?: string | null; avatar_chat?: string | null; cover?: string | null; state?: string; pronouns?: string; links?: string[]; last_seen_visible?: boolean; country?: string; lang?: string };

/** What the server gives as one list (or one card) each. */
export type ChatPart = 'convs' | 'friends' | 'statuses' | 'towns' | 'profile';
type S = {
  /** Of each part: true once the server gave it to this account, or why it could not be read the last time. Missing: still on its way (the list may hold the copy saved on this phone). An empty list means "none" only with true (PartEnd). */
  parts: Partial<Record<ChatPart, true | string>>;
  /** Whose chat list `convs` is, when it came complete from the server. Null: none yet, from the saved copy, or a load that failed. */
  convsOf: Scope | null;
  ready: boolean; error: string | null; profile: Profile | null;
  friends: CUser[]; incoming: { id: string; from: CUser; at: number; /** the words in the request (findRequest) */ text?: string }[]; outgoing: { id: string; to: CUser; at: number }[];
  convs: Conv[]; msgs: Record<string, Msg[]>; older: Record<string, boolean>; statuses: Status[]; towns: Town[]; townMsgs: Record<string, TMsg[]>; pulse: { social: number; chat: number; detail?: { messages: number; requests: number; notices: number } };
};
let ensuring: Promise<any> | null = null;
const init: S = { parts: {}, convsOf: null, ready: false, error: null, profile: null, friends: [], incoming: [], outgoing: [], convs: [], msgs: {}, older: {}, statuses: [], towns: [], townMsgs: {}, pulse: { social: 0, chat: 0 } };
const newMsgId = () => 'm_' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
const once = sendOnce({ newId: newMsgId, now: Date.now, wait: ms => new Promise(r => setTimeout(r, ms)) });
const sendKey = (convId: string, body: object) => JSON.stringify([useSession.getState().activeId, convId, body]);
/** L1514 sealed sender (OFF): messages that came through my sealed mailbox live only on this phone; shown in their 1:1 chat. */
const shared = new Set<string>();
async function withSealedSender(convId: string) {
  if (!feature('sealedSender')) return;
  const c = useChat.getState().convs.find(x => x.id === convId); const peer = c && !c.group ? c.members[0]?.id : null; if (!peer) return;
  const S = await import('./sealedSender');
  const sk = `${useSession.getState().activeId}:${peer}`;
  if (!shared.has(sk)) { shared.add(sk); S.shareAccess(peer).catch(() => shared.delete(sk)); S.loadShared().catch(() => {}); }   // give them my key, pick up theirs
  const store = await S.pollInbox().catch(() => null); const extra = (store ?? {})[peer] ?? [];
  if (!extra.length) return;
  const rows: Msg[] = extra.map(m => ({ id: m.id, convId, from: m.from, kind: 'text', text: '', enc: m.enc, replyTo: null, reactions: [], starred: false, pinned: false, edited: false, deleted: false, at: m.at, expiresAt: null, sendAt: null, poll: null, ref: null, opened: true, status: null }));
  useChat.setState(s => { const have = new Set((s.msgs[convId] ?? []).map(m => m.id)); const add = rows.filter(r => !have.has(r.id)); return add.length ? { msgs: { ...s.msgs, [convId]: [...(s.msgs[convId] ?? []), ...add].sort((a, b) => a.at - b.at) } } : {}; });
  decryptAll(convId, rows);
}
// owner 22 Dec, speed: a text shows at once with a "sending" tick (pending); the list refresh after the send replaces it with the stored copy (same id)
const draftMsg = (convId: string, mid: string, b: { text: string; kind?: string; sendAt?: number; replyTo?: string; effect?: string }) => { if ((b.kind && b.kind !== 'text') || b.sendAt) return;
  useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: [...(s.msgs[convId] ?? []).filter(m => m.id !== mid), draftRow(convId, mid, b, Date.now(), s.msgs[convId] ?? [])] } })); };
const undraftMsg = (convId: string, mid?: string) => { if (mid) useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: (s.msgs[convId] ?? []).filter(m => !(m.id === mid && m.pending)) } })); };
const afterSend = (convId: string) => Promise.all([chat.openConv(convId), chat.refreshConvs()]);
export const useChat = create<S>()(() => init); loaded.msgs = () => useChat.getState().msgs;
/** The newest message of each chat that is loaded. */
export const useNewest = (): Record<string, Msg | undefined> => useChat(useShallow(s => Object.fromEntries(Object.entries(s.msgs).map(([id, l]) => [id, l[l.length - 1]]))));
/** Only these parts of the store: a screen is drawn again when one of them changes, not for a message in every other chat. */
export const useChatParts = <K extends keyof S>(...keys: K[]): Pick<S, K> => useChat(useShallow(s => Object.fromEntries(keys.map(k => [k, s[k]])) as Pick<S, K>));
const set = useChat.setState; const get = useChat.getState;
// Server sends `by`/`from` as "me" | userId plus a `user` object; the UI wants "me" | User.
export const normStatus = (x: any): Status => ({ ...x, by: x.by === 'me' ? 'me' : x.user ?? x.by });
const normS = (xs: any[]): Status[] => xs.map(normStatus);
const normT = (xs: any[]): TMsg[] => xs.map(x => ({ ...x, from: x.from === 'me' ? 'me' : x.user ?? x.from }));
/** peek: the same rows, and nothing is marked read. */
const page = (id: string, c?: Msg, peek = false) => call<Msg[]>('GET', `/conv/${id}/messages?planned=apart&limit=${PAGE}${c ? `&before=${c.at}&beforeId=${encodeURIComponent(c.id)}` : ''}${peek ? '&peek=1' : ''}`);
const sync = gateSync(chatSync<Msg>({
  page: (id, c) => page(id, c),
  get: id => get().msgs[id] ?? [], older: id => get().older[id], account: () => useSession.getState().activeId,
  set: (id, got, older) => { const rows = keepHere(get().msgs[id] ?? [], got, get().convs.find(c => c.id === id)?.secretMode?.at ?? null); set(s => (s.msgs[id] === rows && s.older[id] === older ? s : { msgs: { ...s.msgs, [id]: rows }, older: { ...s.older, [id]: older } })); decryptAll(id, rows); withSealedSender(id); },
}), chatMayLoad);
/** A read whose answer counts only for the account that asked. */
const take = async <T,>(p: Promise<T>, use: (r: T) => void): Promise<void> => { const mine = scope(); const r = await p; if (same(mine)) use(r); };
const wrap = async <T,>(p: Promise<T>) => { const mine = scope(); try { const r = await p; if (same(mine) && get().error !== null) set({ error: null }); return r; } catch (e: any) { if (same(mine)) set({ error: e.message }); throw e; } };
/** What a load brought, with the old objects where nothing changed; the very same state when all of it is as before, so no screen is drawn again for it. */
const fresh = (s: S, now: Partial<S>): S | Partial<S> => { const out: any = {}; for (const k of Object.keys(now) as (keyof S)[]) { const v = keepSame(s[k], now[k]); if (v !== s[k]) out[k] = v; } return Object.keys(out).length ? out : s; };
const got = (s: S, ...k: ChatPart[]): Pick<S, 'parts'> => ({ parts: { ...s.parts, ...Object.fromEntries(k.map(x => [x, true])) } });
export const cacheKey = (id: string) => `vibeloop-chat-cache-${id}`; let loads = 0, lists = 0; let saveT: any = null;

export const chat = {
  reset: () => { sync.reset(); for (const k of Object.keys(lastRead)) delete lastRead[k]; clearTimeout(saveT); saveT = null; set(init, true); },
  convsSorted: () => get().convs.filter(c => !c.request).sort((a, b) => (b.last?.at ?? 0) - (a.last?.at ?? 0)),
  /** Offline cache: restore the last synced chats for the active account (read old chats without internet). */
  async hydrate() { const id = useSession.getState().activeId, mine = scope(); if (!id) return; try { const stored = await AsyncStorage.getItem(cacheKey(id)); const raw = stored ? await openCache(id, stored) : null; if (!raw || get().ready || !same(mine)) return;   // L1512: sealed on the phone when features.sealedCache is on
    const { owner, ...saved } = JSON.parse(raw); if (owner !== id) { await AsyncStorage.removeItem(cacheKey(id)); return; }   // saved by an older build, which could put one account's chats under another's name
    set({ ...saved, convsOf: null, ready: true, error: 'Offline — showing saved chats' }); } catch {} },
  /** Load chat data if a chat screen is opened directly (deep link, notification, Smart Jump). */
  ensure() { if (!get().ready && online()) return (ensuring ??= chat.loadAll().catch((e: any) => set({ error: e?.message ?? 'Couldn’t load chats' })).finally(() => { ensuring = null; })); return Promise.resolve(); },   // screens that mount together share one load (call budget)
  async loadAll() {
    if (!online()) return; const mine = scope(), turn = ++loads;
    await chat.hydrate(); if (!same(mine)) return; const list = ++lists;
    // Each part loads on its own: one switched-off or failing endpoint (e.g. Towns off → 403) must not leave the whole
    // inbox stuck on "Offline — showing saved chats". Only a real network failure keeps the offline banner; an expired
    // session (401) says so instead of pretending to be offline.
    const r = await Promise.allSettled([
      call<any>('GET', '/friends'), call<Conv[]>('GET', CONVS), call<Status[]>('GET', '/status'), call<Town[]>('GET', '/towns'), call<Profile>('GET', '/me/profile'), call<any>('GET', '/pulse'),
    ]);
    if (!same(mine) || turn !== loads) return;
    const ok = <T,>(i: number, d: T): T => (r[i].status === 'fulfilled' ? (r[i] as PromiseFulfilledResult<any>).value : d);
    const errs = r.filter(x => x.status === 'rejected').map(x => (x as PromiseRejectedResult).reason);
    const fr = ok<any>(0, null), convs = ok<Conv[] | null>(1, null); const part = (i: number): true | string => (r[i].status === 'fulfilled' ? true : (r[i] as PromiseRejectedResult).reason?.message || 'Could not load');
    const expired = errs.some(e => e instanceof ApiError && e.status === 401);
    const offline = errs.length > 0 && errs.every(e => isNetworkError(e));
    set(st => fresh(st, {
      ready: true, parts: { friends: part(0), convs: part(1), statuses: part(2), towns: part(3), profile: part(4) },
      error: expired ? 'Your session ended — sign in again' : offline ? 'Offline — showing saved chats' : convs === null ? ((r[1] as PromiseRejectedResult).reason?.message ?? 'Could not load chats') : null,
      ...(fr ? { friends: fr.friends, incoming: fr.incoming, outgoing: fr.outgoing } : {}),
      ...(convs && (list === lists || !st.convsOf) ? { convs, convsOf: mine } : {}),   // a list asked for later wins
      statuses: normS(ok<any[]>(2, st.statuses as any) as any), towns: ok<Town[]>(3, st.towns), profile: ok<Profile | null>(4, st.profile), pulse: ok<any>(5, st.pulse),
    }));
  },
  async pulse() { if (!online()) return; const mine = scope(); const pulse = await call<any>('GET', '/pulse'); if (same(mine)) set(s => fresh(s, { pulse })); },
  async refreshConvs() { if (!online()) return; const mine = scope(), t = ++lists; const convs = await call<Conv[]>('GET', CONVS); if (same(mine) && t === lists) set(s => fresh(s, { convs, convsOf: mine, ...got(s, 'convs') })); },
  openConv: (id: string) => wrap(sync.open(id)),
  /** Starred messages of these chats (the newest page of each). peek: looking here marks nothing read. A chat that can't be loaded: what is on the phone, counted in `missed`. */
  async starred(ids: string[]): Promise<{ rows: Msg[]; missed: number }> {
    const mine = scope(), left = [...ids], out: Msg[] = []; let missed = 0;
    const work = async () => { for (let id = left.shift(); id && same(mine); id = left.shift()) try {
      const rows = (chatMayLoad(id) ? await page(id, undefined, true) : []).filter(m => m.starred), enc = rows.filter(m => m.enc);
      const w = enc.length ? (await openWords(id, enc)).out : {}; out.push(...rows.map(m => (w[m.id] === undefined ? m : { ...m, plain: w[m.id] })));
    } catch { missed++; if (same(mine)) out.push(...(get().msgs[id] ?? []).filter(m => m.starred)); } };
    await Promise.all(Array.from({ length: 6 }, work)); return same(mine) ? { rows: out, missed } : { rows: [], missed: 0 };
  },
  /** All my starred messages in one call (GET /me/starred), newest first. Each item is a message plus convId, convTitle and starLabel; next = the cursor for the page after, or null. */
  // Star Box (vibeloop6's GET /me/starred): one page of every starred message; encrypted ones are opened here, per chat, as the old per-chat path did
  async starredBox(before?: string): Promise<{ rows: Msg[]; next: string | null }> {
    const mine = scope(); const r = await chat.starredAll(before, 50); const enc: Record<string, Msg[]> = {};
    for (const m of r.items) if (m.enc) (enc[m.convId] ??= []).push(m);
    const w: Record<string, string> = {}; for (const [cid, list] of Object.entries(enc)) { try { Object.assign(w, (await openWords(cid, list)).out); } catch { /* stays locked: shown as before */ } }
    return same(mine) ? { rows: r.items.map(m => (w[m.id] === undefined ? m : { ...m, plain: w[m.id] })), next: r.next } : { rows: [], next: null };
  },
  starredAll: (before?: string, limit?: number): Promise<{ items: (Msg & { convId: string; convTitle: string; starLabel: string | null })[]; next: string | null }> => call('GET', starredAllPath(before, limit)),
  /** The Sealed engine is ready: what was loaded before it can be opened now. */
  openSealed: (id: string) => decryptAll(id, (get().msgs[id] ?? []).filter(m => (m.enc as any)?.v === 3 && (m.plain === undefined || m.plain === CANT_OPEN)).map(m => ({ ...m, plain: undefined }))),
  /** The page before the oldest message on screen. Safe to call twice: the second call waits for the first. */
  loadOlder: (id: string): Promise<void> => (online() ? wrap(sync.loadOlder(id)) : Promise.resolve()),
  /** Reload everything on screen, so deletes and edits made while we weren't listening show. */
  resync: (id: string) => sync.resync(id),
  /** After acting on a message: the newest page, plus the page around it when it is further up. */
  refreshMsg: (id: string, mid: string) => sync.refreshMsg(id, mid),
  /** Read receipts: tell the server everything up to the newest message from others is read (blue ticks for them). */
  async markRead(id: string) { if (!chatMayLoad(id)) return; const last = [...(get().msgs[id] ?? [])].reverse().find(m => m.from !== 'me' && !m.pending); if (!last || !feature('readReceipts') || lastRead[id] === last.id) return; lastRead[id] = last.id; if (!rtSend({ type: 'read', convId: id, upTo: last.id })) call('POST', `/conv/${id}/read`, { upTo: last.id }).catch(() => { if (lastRead[id] === last.id) delete lastRead[id]; }); },
  typing(id: string, on: boolean) { if (feature('typing')) rtSend({ type: 'typing', convId: id, on }); },
  /** End-to-end encrypted 1:1 text (NaCl box). Falls back to a clear error — never silently sends plaintext. */
  /** replyTo / sendAt stay outside the ciphertext (routing metadata). Returns keyChanged so the UI can warn. */
  async sendEncrypted(convId: string, peerId: string, text: string, { sendId, ...meta }: { replyTo?: string; sendAt?: number; viewOnce?: boolean; sendId?: string } = {}) {
    if (!sendId) heed(text);
    if (feature('sealedSender') && !meta.replyTo && !meta.sendAt && !meta.viewOnce && (await (await import('./sealedSender')).sendSealedSender(peerId, text))) { await withSealedSender(convId); return { keyChanged: false } as any; }   // L1514: without my name, when I hold their key
    const me = useSession.getState().activeId; const { enc, keyChanged } = await encryptFor(peerId, text, feature('messageFranking')); await wrap(once(sendKey(convId, { text, replyTo: meta.replyTo, sealed: 1 }), id => call('POST', `/conv/${convId}/messages`, { id: sendId ?? id, kind: 'text', enc, ...meta }), () => afterSend(convId))); await noteSealed(me, convId, true); return { keyChanged }; },
  /** features.e2eeMedia: photos/videos sealed on this phone, their keys inside one encrypted message. Needs the network: nothing waits in the outbox with a key in it. */
  async sendEncryptedMedia(convId: string, peerId: string, text: string, list: import('./sealMedia').ToSeal[], meta: { replyTo?: string; viewOnce?: boolean } = {}) { const me = useSession.getState().activeId; const at = scope();
    const { sealAndUpload } = await import('./sealMedia'); const files: SealedFile[] = [];
    for (const m of list) { files.push(await sealAndUpload(m)); if (!same(at)) throw new Error('Not sent'); }
    const { enc, keyChanged } = await encryptFor(peerId, packMedia(text, files));
    await wrap(once(sendKey(convId, { text: files.map(f => f.url).join(), replyTo: meta.replyTo, sealed: 1 }), id => call('POST', `/conv/${convId}/messages`, { id, kind: 'text', enc, encFiles: files.map(f => f.url), ...meta }), () => afterSend(convId))); await noteSealed(me, convId, true); return { keyChanged }; },
  /** Words in an encrypted chat: sent now, or, without a connection, kept locked on this phone in the order they were written. They are encrypted for the others only when they go, so a new security code is still asked about. */
  async sendOrKeep(convId: string, text: string, meta: { replyTo?: string; sendAt?: number; viewOnce?: boolean }, now: () => Promise<{ keyChanged?: boolean } | void>): Promise<{ keyChanged?: boolean }> {
    heed(text); const mine = scope(), may = !meta.sendAt && !meta.viewOnce, path = `/conv/${convId}/messages`; let id = newMsgId();
    const keep = () => { const lock = may && same(mine) ? lockOwn(text) : null; if (!lock) return false; enqueue({ id, kind: 'msg', path, body: { id, kind: 'text', lock, ...(meta.replyTo ? { replyTo: meta.replyTo } : {}) }, label: 'Message' }, mine.account); return true; };
    if (may && textsWaiting(useOutbox.getState().items, mine.account, path).length && keep()) return {};
    try { return (await now()) ?? {}; } catch (e: any) { id = e?.sendId ?? id; if (isNetworkError(e) && keep()) return {}; throw e; }
  },
  /** R23 Sealed (v3, Megolm) send: members read from the server (sealToConv). Throws NewDeviceError when someone has a new device. */
  async sendSealed(convId: string, text: string, { sendId, ...meta }: { replyTo?: string; sendAt?: number; viewOnce?: boolean; sendId?: string } = {}) { if (!sendId) heed(text); const S = await import('./sealed/machine'); const me = useSession.getState().activeId ?? '';
    const enc = await S.sealToConv(convId, me, text); await wrap(once(sendKey(convId, { text, replyTo: meta.replyTo, sealed: 3 }), id => call('POST', `/conv/${convId}/messages`, { id: sendId ?? id, kind: 'text', sealed: enc, ...meta }), () => afterSend(convId))); await noteSealed(me, convId, true); },
  /** features.sealedViewOnce: the receiver's "opened" ack. The server deletes the ciphertext and its files; this phone keeps only the tombstone. */
  async ackSealedOnce(convId: string, id: string) { await wrap(call('POST', `/messages/${id}/open`)); useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: dropOnce(s.msgs[convId] ?? [], id) } })); chat.refreshMsg(convId, id).catch(() => {}); },
  async openSnap(convId: string, id: string) { return openOnce(() => wrap(call<{ message: Msg; mediaUrl: string; showSec?: number; replaysLeft?: number; look?: { lens?: string | null; layers?: any[] } | null }>('POST', `/messages/${id}/open`)), () => chat.refreshMsg(convId, id)); },
  /** Send now if possible; otherwise queue in the outbox (shows as pending, sends automatically later). */
  async send(convId: string, body: { text: string; kind?: string; replyTo?: string; poll?: { q: string; options: string[]; pics?: (string | null)[] }; viewOnce?: boolean; sendAt?: number; durationSec?: number; enc?: any; expireAfterSec?: number; urgent?: boolean; silent?: boolean; selfie?: boolean; round?: boolean; effect?: string }, file?: UploadFile, told = false) {
    heed(body.text);
    const by = scope(); await mayGoPlain(get().convs.find(c => c.id === convId), outKind(body, file), told); if (!same(by)) throw new Error('Not sent');   // encrypted chats: words never leave from here
    let id = newMsgId(); const mine = scope();   // the author is whoever was active when it was sent
    const ahead = file || body.sendAt ? [] : textsWaiting(useOutbox.getState().items, mine.account, `/conv/${convId}/messages`);   // earlier words still wait: this goes behind them
    if (ahead.some(i => i.body.text === body.text && Date.now() - i.at < TAP_MS)) return;   // a double tap
    if (!file && !ahead.length) {
      const { sendAt: _at, ...words } = body;
      let sent: string | undefined;
      try { await once(sendKey(convId, words), mid => { sent = mid; draftMsg(convId, mid, body); return call('POST', `/conv/${convId}/messages`, { ...body, id: mid }); }, async () => { afterSend(convId).catch(() => {}); }); return; }
      catch (e: any) { undraftMsg(convId, sent); if (!isNetworkError(e)) { if (same(mine)) set({ error: e.message }); throw e; } id = e.sendId ?? id; }   // queued under the id that may already have arrived
    }
    const full = { ...body, id };
    enqueue({ id, kind: 'msg', path: `/conv/${convId}/messages`, body: { ...full, kind: body.kind ?? (file ? 'file' : 'text') }, file, fileField: file ? 'attachment' : undefined, label: file ? `${body.kind === 'voice' ? 'Voice note' : body.kind === 'snap' ? lexText('Snap') : file.mime.startsWith('image/') ? 'Photo' : file.mime.startsWith('video/') ? 'Video' : 'File'} · ${file.name}` : `Message · ${body.text.slice(0, 40)}` }, mine.account);
  },
  /** L1203 (features.chatMultiSend): several files of any type, uploaded first, then one request; the server stores all of them or none. */
  async sendBatch(convId: string, files: UploadFile[], meta: { text?: string; replyTo?: string; expireAfterSec?: number; album?: boolean; noForward?: boolean } = {}) {
    if (!online()) throw new Error('You are offline — try again when you are connected');
    const mine = scope(); const { uploadMedia } = await import('../lib/uploads'); const { batchItems } = await import('../lib/multiSend'); const urls: string[] = [];
    for (const f of files) { urls.push((await uploadMedia(f.uri, f.mime, f.name)).url); if (!same(mine)) throw new Error('Not sent'); }
    const items = batchItems(urls, files.map(() => newMsgId()), { caption: meta.text, replyTo: meta.replyTo, expireAfterSec: meta.expireAfterSec });
    await wrap(call('POST', `/conv/${convId}/messages/batch`, { items: meta.noForward ? items.map((x: any) => ({ ...x, noForward: true })) : items, ...(meta.album ? { album: true } : {}) })); await shown(afterSend(convId));   // M52: each file keeps the sender's ask
  },
  /** Pending (outbox) messages for a conversation, rendered after the synced ones. */
  pendingFor(convId: string): Msg[] {
    return useOutbox.getState().items.filter(i => i.account === useSession.getState().activeId && i.kind === 'msg' && i.path === `/conv/${convId}/messages`).map(i => ({ ...blankRow(convId, i.id, i.at), kind: i.body.kind ?? 'text', text: i.body.lock ? openOwn(i.body.lock) ?? '…' : i.body.text, replyTo: quoteOf(i.body.replyTo, get().msgs[convId] ?? []), progress: i.progress, failed: i.status === 'failed' ? sendHelp(i.errorStatus, i.error) : undefined, attachment: i.file ? { url: i.file.uri, name: i.file.name, size: i.file.size, mime: i.file.mime, kind: i.file.mime.startsWith('image/') ? 'image' : i.file.mime.startsWith('video/') ? 'video' : 'file' } : null }));
  },
  async msgAction(convId: string, id: string, action: 'react' | 'star' | 'pin' | 'vote' | 'open', body?: any) { const r = await wrap(action === 'react' ? call<any>('POST', `/messages/${id}/react`, body) : action === 'star' ? call<any>('POST', `/messages/${id}/star`, body) : action === 'pin' ? call<any>('POST', `/messages/${id}/pin`, body) : action === 'vote' ? call<any>('POST', `/messages/${id}/vote`, body) : call<any>('POST', `/messages/${id}/open`, body)); await shown(chat.refreshMsg(convId, id)); return r; },
  async edit(convId: string, id: string, text: string) { if (get().msgs[convId]?.find(m => m.id === id)?.enc) throw new Error('An encrypted message can’t be edited'); await mayGoPlain(get().convs.find(c => c.id === convId), 'share');
    await wrap(call('PATCH', `/messages/${id}`, { text })); await shown(chat.refreshMsg(convId, id)); },
  /** Its time is over (vanishLook): off the page now, the server has hidden it already. */
  dropGone(convId: string, id: string) { useChat.setState(s => ({ msgs: { ...s.msgs, [convId]: (s.msgs[convId] ?? []).filter(m => m.id !== id) } })); listSoon(); },
  async undo(convId: string, id: string) { await wrap(call('DELETE', `/messages/${id}`)); await shown(chat.refreshMsg(convId, id)); },
  /** V7: Delete for me — hidden on this account only; everyone else keeps it. */
  async hideForMe(convId: string, id: string) { await wrap(call('POST', `/messages/${id}/hide`)); set({ msgs: { ...get().msgs, [convId]: (get().msgs[convId] ?? []).filter(m => m.id !== id) } }); },
  /** V7: shared photos & videos / files / links of one chat (newest first). */
  async convMedia(convId: string, kind: 'media' | 'files' | 'links', before?: number | null) { return call<{ items: any[]; next: number | null }>('GET', `/conv/${convId}/media?kind=${kind}${before ? `&before=${before}` : ''}`); },
  /** Into an encrypted chat: text is sent encrypted, anything else asks first. An encrypted message can't be forwarded (the server says so; only its id is sent). */
  async forward(convId: string, id: string, to: string): Promise<{ keyChanged?: boolean } | void> {
    const c = get().convs.find(x => x.id === to), m = get().msgs[convId]?.find(x => x.id === id), by = c && sealBy(c);
    if (by && m?.kind === 'text' && !m.enc && m.text) { if (by === 'v3') return chat.sendSealed(to, m.text); return chat.sendEncrypted(to, c!.members[0].id, m.text); }
    if (!m?.enc) await mayGoPlain(c, 'share');
    await wrap(call('POST', `/messages/${id}/forward`, { convId: to })); await shown(chat.refreshConvs()); },
  /** Words made in the app (a call summary) into any chat: sealed where the chat is sealed. */
  async sendWords(to: string, text: string): Promise<void> { const c = get().convs.find(x => x.id === to), by = c && sealBy(c); if (by === 'v3') { await chat.sendSealed(to, text); return; } if (by) { await chat.sendEncrypted(to, c!.members[0].id, text); return; } await chat.send(to, { text }); },
  async patchConv(id: string, body: Partial<{ folder: string | null; muted: boolean; muteForMin: number; pinned: boolean; locked: boolean; theme: string; wallpaper: string; fadeSec: number | null; accept: boolean }>) {
    const c = await wrap(call<Conv>('PATCH', `/conv/${id}`, body)); set(s => ({ convs: s.convs.map(x => (x.id === id ? { ...x, ...c } : x)) })); return c;
  },
  /** Server-side archive (Hush Control Room); GET /conv carries `archived`. */
  async archive(id: string, archived: boolean) { await wrap(call('POST', `/conv/${id}/archive`, { archived })); set(s => ({ convs: s.convs.map(x => (x.id === id ? { ...x, archived } : x)) })); },
  /** R44 #5: one chat per pair whichever side starts it; `module` only labels where a NEW chat began (server 50b3e311). */
  async newConv(members: string[], title?: string, module: 'hush' | 'glow' = 'hush') { const c = await wrap(call<Conv>('POST', '/conv', { members, title, module }).catch(async e => {
    // firstMsgKey (OFF): the person asks strangers for 4 digits. Asked once, then the chat opens as usual.
    if (e?.body?.detail?.code !== 'message_key' || members.length !== 1) throw e; const { askForKey } = await import('./MoreChat'); if (!(await askForKey(members[0]))) throw e; return call<Conv>('POST', '/conv', { members, title, module }); })); await shown(chat.refreshConvs()); if (!get().convs.some(x => x.id === c.id)) set(s => ({ convs: [c, ...s.convs] })); return c; },
  async lookup(handle: string) { return wrap(call<CUser>('GET', `/users/lookup?handle=${encodeURIComponent(handle)}`)); },
  async friendRequest(handle: string, text?: string) { await wrap(call('POST', '/friends/request', text ? { handle, text } : { handle })); await shown(chat.loadFriends()); },
  async answer(id: string, ok: boolean) { await wrap(call('POST', `/friends/requests/${id}/${ok ? 'accept' : 'decline'}`)); await shown(chat.loadFriends()); },
  async unfriend(id: string) { await wrap(call('DELETE', `/friends/${id}`)); await shown(chat.loadFriends()); },
  async friendFlag(id: string, body: { close?: boolean; bestie?: boolean }) { await wrap(call('PATCH', `/friends/${id}`, body)); await shown(chat.loadFriends()); },
  async loadFriends() { await take(call<any>('GET', '/friends'), fr => set(s => fresh(s, { friends: fr.friends, incoming: fr.incoming, outgoing: fr.outgoing, ...got(s, 'friends') }))); },
  async ping(to: string, moji: number, kind: 'wave' | 'heart' | 'ping') { await wrap(call('POST', '/pings', { to, moji, kind })); },
  /** Photo/video Moods upload through the outbox (resumable, survives offline) and then POST /status with attachment {url}. */
  async postStatus(body: { kind: 'text' | 'mood' | 'photo' | 'video' | 'voice'; text?: string; moji?: number; bg?: string; audience: string; audienceIds?: string[]; hideFrom?: string[]; hours?: number; lens?: string }, file?: UploadFile) {
    if (file) { const id = 'st_' + Math.random().toString(36).slice(2, 12) + Date.now().toString(36); enqueue({ id, kind: 'post', path: '/status', body: { ...body, id }, file, fileField: 'attachment', label: `Mood · ${body.kind === 'video' ? 'Video' : body.kind === 'voice' ? 'Voice' : 'Photo'}` }); return; }
    await wrap(call('POST', '/status', body)); await shown(chat.loadStatuses());
  },
  /** The page before the oldest Mood on the phone (the server gives at most 100 at a time). Returns how many came. */
  async loadOlderStatuses(): Promise<number> { const have = get().statuses; const at = Math.min(...have.map(s => s.at)); if (!online() || !have.length || !isFinite(at)) return 0; const r = await call<any[]>('GET', `/status?before=${at}`); const ids = new Set(have.map(s => s.id)); const more = normS(r).filter(s => !ids.has(s.id)); if (more.length) set(s => ({ statuses: [...s.statuses, ...more] })); return r.length; },
  async loadStatuses() { if (online()) await take(call<any[]>('GET', '/status'), r => set(s => fresh(s, { statuses: normS(r), ...got(s, 'statuses') }))); },
  /** Photo/video Moods still uploading (outbox) — shown first in the Moods grid with progress. */
  pendingStatuses(): Status[] {
    return useOutbox.getState().items.filter(i => i.account === useSession.getState().activeId && i.path === '/status' && i.file).map(i => ({ id: i.id, by: 'me', kind: i.body.kind, text: i.body.text ?? '', moji: null, bg: i.body.bg ?? null, audience: i.body.audience, at: i.at, expiresAt: i.at + 86400_000, pending: true, progress: i.progress, failed: i.status === 'failed' ? sendHelp(i.errorStatus, i.error) : undefined, media: { url: i.file!.uri, kind: i.file!.mime.startsWith('video/') ? 'video' : 'image' } }));
  },
  async replyStatus(id: string, text: string, to: string) { await mayGoPlain(dmWith(get().convs, to), 'share'); await wrap(call('POST', `/status/${id}/reply`, { text })); await shown(chat.refreshConvs()); },
  async deleteStatus(id: string) { await wrap(call('DELETE', `/status/${id}`)); await shown(chat.loadStatuses()); },
  async loadTowns() { await take(call<Town[]>('GET', '/towns'), towns => set(s => fresh(s, { towns, ...got(s, 'towns') }))); },
  async createTown(name: string, open: boolean, about: string) { const t = await wrap(call<Town>('POST', '/towns', { name, open, about })); await shown(chat.loadTowns()); return t; },
  async town(id: string) { const t = await wrap(call<Town>('GET', `/towns/${id}`)); set(s => ({ towns: s.towns.some(x => x.id === id) ? s.towns.map(x => (x.id === id ? t : x)) : [...s.towns, t] })); return t; },
  async joinTown(id: string, code?: string, acceptRules?: boolean) { const r = await wrap(call<any>('POST', `/towns/${id}/join`, { code, acceptRules })); await shown(chat.loadTowns()); return r; },
  async leaveTown(id: string) { await wrap(call('POST', `/towns/${id}/leave`)); await shown(chat.loadTowns()); },
  async townMsgs(id: string, cid: string) { await take(call<any[]>('GET', `/towns/${id}/channels/${cid}/messages`), r => set(s => ({ townMsgs: { ...s.townMsgs, [`${id}/${cid}`]: normT(r) } }))); },
  async townSend(id: string, cid: string, text: string) { await wrap(call('POST', `/towns/${id}/channels/${cid}/messages`, { text })); await shown(chat.townMsgs(id, cid)); },
  async townBoard(id: string, text: string) { await wrap(call('POST', `/towns/${id}/board`, { text })); await shown(chat.town(id)); },
  async townInvite(id: string) { await wrap(call('POST', `/towns/${id}/invite`)); return chat.town(id); },
  async townChannel(id: string, name: string) { await wrap(call('POST', `/towns/${id}/channels`, { name })); return chat.town(id); },
  async share(convId: string, type: 'post' | 'loop' | 'mood' | 'profile' | 'learn' | 'thing', id: string, note?: string) { await mayGoPlain(get().convs.find(c => c.id === convId), 'share'); await wrap(call('POST', '/bridge/share', { convId, type, id, note })); await shown(chat.refreshConvs()); },
  async search(q: string, convId?: string, f: { sender?: string; since?: number; type?: string } = {}) {
    const extra = Object.entries(f).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => `&${k}=${encodeURIComponent(String(v))}`).join('');
    return wrap(call<Msg[]>('GET', `/search/messages?q=${encodeURIComponent(q)}${convId ? `&convId=${encodeURIComponent(convId)}` : ''}${extra}`)); },
  async saveProfile(p: Partial<Profile>) { const r = await wrap(call<Profile>('PATCH', '/me/profile', p)); set(s => ({ profile: r, ...got(s, 'profile') })); keepName(r as any); return r; },
  async changeHandle(handle: string) { const r = await wrap(call<any>('POST', '/me/handle', { handle })); await shown(chat.loadAll()); return r; },
};
/** The safe word (features.safeWord, OFF; the word is only on this phone). Asked for all words the person sends, in every kind of chat; not again when kept words go out later. */
function heed(text?: string) { if (text) import('../lib/safeWord').then(m => m.checkSafeWord(text)).catch(() => {}); }
export const uname = (u: CUser | string | undefined, friends: CUser[] = []) => (typeof u === 'string' ? (u === 'me' ? 'You' : friends.find(f => f.id === u)?.name ?? '') : u?.name ?? '');
export const memberOf = (c: Conv, id: string) => c.members.find(m => m.id === id);

onLeave(chat.reset);   // before another account is active: nothing of this one may be shown, saved or sent as the next
// Persist a compact cache per account so Hush works offline (last 200 messages per chat).
useChat.subscribe(st => {
  const id = useSession.getState().activeId, mine = scope(); if (!id || !st.ready || mine.account !== id) return;
  clearTimeout(saveT); saveT = setTimeout(() => {
    if (!same(mine)) return;
    const msgs = Object.fromEntries(Object.entries(st.msgs).map(([k, v]) => [k, v.slice(-200).map(forDisk)]));
    sealCache(id, JSON.stringify({ owner: id, profile: st.profile, friends: st.friends, incoming: st.incoming, outgoing: st.outgoing, convs: st.convs, msgs, statuses: st.statuses.filter(x => x.audience !== 'ghost'), towns: st.towns, townMsgs: st.townMsgs })).then(v => same(mine) ? AsyncStorage.setItem(cacheKey(id), v).then(() => { if (same(mine)) tellHere(st); }) : undefined).catch(() => {});
  }, 800);
});
/** A secret chat: only what is written down on this phone is said to have arrived, once. If saying so fails it is said again after the next save. */
const told = new Set<string>();
function tellHere(st: S) {
  for (const c of st.convs) { const ids = c.secretMode ? toTell(st.msgs[c.id] ?? [], c.secretMode.at).filter(x => !told.has(x)) : []; if (!ids.length) continue;
    ids.forEach(x => told.add(x)); call<{ gone: number }>('POST', `/conv/${c.id}/secret/got`, { ids }).then(r => { if (r.gone) return chat.openConv(c.id); }).catch(() => ids.forEach(x => told.delete(x))); }
}
// Words waiting in the queue for a chat that is encrypted by now are kept and explained, not sent. (A chat that isn't in the loaded list: the server refuses it.)
let asking = false;
const askList = () => { if (!asking) { asking = true; chat.refreshConvs().then(() => { if (get().convsOf) flush(); }).catch(() => {}).finally(() => { asking = false; }); } return ''; };
outGate.locked = async it => {
  const id = it.path.split('/')[2], c = get().convs.find(x => x.id === id), by = sealBy(c); if (feature('e2ee')) await ensureKeys(); const text = openOwn(it.body.lock), m = { replyTo: it.body.replyTo, sendId: it.id };
  if (!c || !by || text == null) throw new ApiError(409, NOT_LOCKED);
  try { return await (by === 'v3' ? chat.sendSealed(id, text, m) : chat.sendEncrypted(id, c.members[0].id, text, m)); } catch (e: any) { if (typeof e?.status === 'number') throw e; throw new ApiError(409, e?.message ?? 'Not sent'); }   // a No to a new security code, or a new device: kept and explained, asked again on Retry
};
outGate.no = it => {
  if (it.body?.lock) { if (!get().convsOf) return askList(); const c = get().convs.find(x => it.path === `/conv/${x.id}/messages`), s = c && chatOf(c).sealed; return s === true ? null : s === false ? NOT_LOCKED : CHAT_UNKNOWN; }
  if (it.kind === 'msg' && !it.body?.enc && !it.body?.sealed && (useConfig.getState().cfg.features as any).sealed === true) { if (!get().convsOf) return askList(); return toMyself(get().convs.find(x => it.path === `/conv/${x.id}/messages`)) ? null : OLD_PLAIN; }   // waited offline while Sealed was switched on; "Message yourself" has nobody to encrypt to: its photos and its waiting words go (mayGoPlain let them in)
  if (it.kind !== 'msg' || it.file || it.body?.enc || !['text', 'viewonce'].includes(outKind(it.body ?? {}))) return null;
  if (!get().convsOf) return askList();   // after a restart: the chat list first, then the queue
  const c = get().convs.find(x => it.path === `/conv/${x.id}/messages`), s = c && chatOf(c).sealed; return !c || s === false ? null : s === true ? OLD_PLAIN : CHAT_UNKNOWN;
};
// When the outbox delivers a message, refresh that chat.
onSent(it => { if (it.path === '/status') chat.loadStatuses().catch(() => {}); if (it.kind === 'msg') { const conv = it.path.split('/')[2]; chat.openConv(conv).catch(() => {}); chat.refreshConvs().catch(() => {}); } });

// Live updates from the WebSocket gateway: refetch only what changed.
const listSoon = atMost(() => { chat.refreshConvs().catch(() => {}); }, 1000);   // a busy group: the list once a second, not once a message
const live = new Set<string>(); export const watchConv = (id: string | null, on: boolean) => { if (id) on ? live.add(id) : live.delete(id); };
onEvent('message.new', ev => { if (live.has(ev.convId) && chatMayLoad(ev.convId)) chat.openConv(ev.convId).then(() => chat.markRead(ev.convId)).catch(() => {}); else rtSend({ type: 'delivered', convId: ev.convId, upTo: ev.message?.id }); listSoon(); });
onEvent('message.updated', ev => { if (ev.message?.id) sync.put(ev.convId, ev.message); if (live.has(ev.convId)) chat.openConv(ev.convId).catch(() => {}); });
onEvent('receipt', ev => { if (live.has(ev.convId)) chat.openConv(ev.convId).catch(() => {}); });
onEvent('conv.updated', listSoon);
onEvent('conv.vanish', ev => { if (!ev?.goes) return; useChat.setState(s => ({ msgs: { ...s.msgs, [ev.convId]: (s.msgs[ev.convId] ?? []).map(m => (ev.goes[m.id] ? { ...m, expiresAt: ev.goes[m.id] } : m)) } })); });      // read: their time starts, on both phones
// STUDIO-031: the inbox could keep "Offline — showing saved chats" after the connection came back (or after the app was
// recreated mid-load) until something else reloaded it. Reload once when we're online again or the app returns to the
// foreground while that offline banner is showing.
const OFFLINE_MSG = 'Offline — showing saved chats';
const retryIfStale = () => { const s = useChat.getState() as any; if (s.error === OFFLINE_MSG && online()) chat.loadAll().catch(() => {}); };
useOutbox.subscribe((st, prev) => { if (st.online && !prev.online) retryIfStale(); });
AppState.addEventListener('change', s => { if (s === 'active') retryIfStale(); });
setInterval(() => { if (useOutbox.getState().online && AppState.currentState !== 'background') retryIfStale(); }, 15_000);  // NetInfo can stay 'online' while one load failed; paused in the background (vibeloop8)

// Back online after a dropped connection: whatever arrived, changed or was deleted in the gap was never pushed to us.
let wasLive = false;
const ghostsGone = (id?: string) => { if (useChat.getState().statuses.some(x => x.audience === 'ghost')) useChat.setState(s => ({ statuses: s.statuses.filter(x => x.audience !== 'ghost' || typeof x.by === 'string' || x.by.id === useSession.getState().activeId || (!!id && x.by.id !== id)) })); };
onEvent('presence', ev => { if (!ev.online) ghostsGone(ev.userId); });   // MO7: a Ghost Mood goes when its author does, or when we can't hear that any more
useRealtime.subscribe((s, p) => {
  if (s.status === p.status) return;
  if (p.status === 'live') ghostsGone();
});
const readAnew = () => { sync.markStale(); live.forEach(id => chat.resync(id).then(() => chat.markRead(id)).catch(() => {})); chat.refreshConvs().catch(() => {}); };
onEvent('reconnected', (ev: any) => { if (wasLive) { for (const k of Object.keys(lastRead)) delete lastRead[k];   /* a read mark may have been lost with the connection */
  if (ev?.full) readAnew(); else live.forEach(id => { chat.markRead(id); }); } wasLive = true; });
onEvent('resync', () => { setTimeout(() => { if (online()) readAnew(); }, Math.random() * 5000); });   // the server may have lost some for many people at once: not all of them ask in the same second
// Without the socket, polling covers only the newest page. Older loaded pages are re-read one at a time (chatSync.sweep), never in the background.
setInterval(() => { if (AppState.currentState === 'active' && online() && useRealtime.getState().status !== 'live') live.forEach(id => { sync.sweep(id, Date.now()).catch(() => {}); }); }, 15_000);
