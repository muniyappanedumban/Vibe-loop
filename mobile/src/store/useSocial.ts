import { buzz } from '../lib/comfort';      // a light buzz on every like/react (hapticControls switch + the person's choice)
import { owned } from '../lib/ownedStore';
import { create } from 'zustand';
import { immer } from 'zustand/middleware/immer';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { uid } from '../lib/util';
import { bg, replacePost, replaceChat } from '../lib/sync';
import { call, online } from '../lib/api';
import { prefsLoaded } from '../lib/prefsLoaded';
import { kindly } from '../lib/kindNudge';
import { arrived, retryId } from '../lib/retryId';
import { same, scope } from '../lib/accountScope';
import { resolveAuthor, type Author } from '../lib/authors';

export type Creator = { id: string; name: string; handle: string; hue: number; city: string; badge?: boolean; bio: string; followers: number };
export type Post = { authors?: Record<string, Author>; id: string; by: string; reactionsHidden?: boolean; aiMade?: boolean; likesOff?: boolean; commentsOff?: boolean; kind: 'photo' | 'carousel' | 'thought' | 'motion' | 'audio'; text: string; hue: number; slides?: number; mood: string; interest: string; place?: string; at: number; reactions: Record<string, number>; comments: { by: string; text: string; mediaUrl?: string | null; moji?: number | null }[]; shares: number; views: number; mine?: boolean; bg?: string;
  mediaUrl?: string | null; lens?: string | null; lat?: number | null; lng?: number | null; tags?: string[]; collab?: string | null; sound?: string | null; audience?: string;
  media?: { url: string; kind: 'image' | 'video'; /** the cover of a video */ poster?: string }[]; publishAt?: number | null; scheduled?: boolean; mediaKind?: string | null; edit?: any;
  canvas?: { audio?: { url: string; title?: string; durationSec?: number | null }; caption?: { text: string; color: string; y: number }; photos?: (any | null)[]; stickers?: any[]; drawing?: any[] } | null };
export type Spark = { id: string; by: string; hue: number; text: string; poll?: { q: string; a: string; b: string; va: number; vb: number }; close?: boolean; at: number; lens?: string | null; mediaUrl?: string | null; place?: string | null; expiresAt?: number };
export type Msg = { id: string; from: string; text: string; at: number; react?: number };
export type Chat = { id: string; title: string; members: string[]; group: boolean; pinned: boolean; muted: boolean; msgs: Msg[]; request?: boolean };
export type Tribe = { id: string; name: string; kind: string; members: number; hue: number; desc: string };
export type LiveEv = { id: string; by: string; title: string; at: number; hue: number };

type S = {
  creators: Creator[]; tribes: Tribe[]; lives: LiveEv[];
  posts: Post[]; sparks: Spark[]; chats: Chat[]; following: string[]; requested: string[]; saved: string[]; myReacts: Record<string, string>; joined: string[];
  blocked: string[]; restricted: string[]; reports: { id: string; target: string; reason: string; at: number }[]; seenSparks: string[]; votes: Record<string, 'a' | 'b'>;
  privacy: { privateAccount: boolean; teenSpace: boolean; hideLikes: boolean; commentGuard: boolean; guardWords: string[]; msgRequests: boolean; guardStrangers?: boolean; guardNew?: boolean; hideViews?: boolean; hideShares?: boolean; hideCommentCount?: boolean };
  reactionPack: number[]; lessons: string[]; reminders: string[]; profileMood: number; bio: string;
};
type A = {
  react: (postId: string, key: string) => void; save: (postId: string) => void; follow: (id: string) => void; comment: (postId: string, text: string, kept?: () => void) => void; share: (postId: string) => void;
  addPost: (p: Omit<Post, 'id' | 'at' | 'reactions' | 'comments' | 'shares' | 'views' | 'by'>) => void; deletePost: (id: string) => void;
  send: (chatId: string, text: string) => void; reactMsg: (chatId: string, msgId: string, moji: number) => void; togglePin: (id: string) => void; toggleMute: (id: string) => void; acceptRequest: (id: string) => void; deleteChat: (id: string) => void;
  join: (id: string) => void;
  seeSpark: (id: string) => void; vote: (id: string, v: 'a' | 'b') => void; setPrivacy: (k: keyof S['privacy'], v: any) => void;
  togglePack: (id: number) => void; doneLesson: (id: string) => void; remind: (id: string) => void; setMood: (id: number) => void; setBio: (b: string) => void;
};
/** Only what was changed is sent, and nothing is changed before the server's own values are here (offline: as before). */
const may = () => !online() || prefsLoaded();
const send = (...k: ('privacy' | 'reactionPack' | 'lessons' | 'profileMood' | 'bio')[]) => { const s = useSocial.getState(); bg('PUT', '/social-prefs', Object.fromEntries(k.map(x => [x, s[x]]))); };
const socialOwned = owned<any>(() => useSocial.setState(useSocial.getInitialState(), true));
export const useSocial = create<S & A>()(persist(immer(set => ({
  creators: [], tribes: [], lives: [],
  posts: [], sparks: [], chats: [], following: [], requested: [], saved: [], myReacts: {}, joined: [], blocked: [], restricted: [], reports: [], seenSparks: [], votes: {},
  privacy: { privateAccount: false, teenSpace: false, hideLikes: false, commentGuard: true, guardWords: ['spam', 'fake followers'], msgRequests: true },
  reactionPack: [7, 42, 118, 203, 77, 311], lessons: [], reminders: [], profileMood: 118, bio: '',
  react: (id, key) => { buzz(); bg('POST', `/posts/${id}/react`, { key, on: useSocial.getState().myReacts[id] !== key }, replacePost); set(s => { const p = s.posts.find(x => x.id === id), prev = s.myReacts[id]; if (!p) { if (prev === key) delete s.myReacts[id]; else s.myReacts[id] = key; return; } if (prev) p.reactions[prev]--; if (prev === key) delete s.myReacts[id]; else { p.reactions[key] = (p.reactions[key] || 0) + 1; s.myReacts[id] = key; } }); },
  save: id => { bg('POST', `/edges/save/${id}`); set(s => { s.saved = s.saved.includes(id) ? s.saved.filter(x => x !== id) : [id, ...s.saved]; }); },
  // Private accounts answer "requested" (Follow Knock): reflect the server's state instead of assuming "following".
  follow: id => {
    bg('POST', `/edges/follow/${id}`, undefined, (r: any) => set(s => {
      const st = r?.state ?? (r?.on ? 'following' : 'none');
      s.following = st === 'following' ? Array.from(new Set([...s.following, id])) : s.following.filter(x => x !== id);
      s.requested = st === 'requested' ? Array.from(new Set([...(s.requested ?? []), id])) : (s.requested ?? []).filter(x => x !== id);
    }));
    set(s => { if ((s.requested ?? []).includes(id)) { s.requested = s.requested.filter(x => x !== id); return; } s.following = s.following.includes(id) ? s.following.filter(x => x !== id) : [...s.following, id]; });
  },
  /** kept: the person chose to change the words (lib/kindNudge), so the box gets them back. */
  comment: (id, text, kept) => {
    const who = scope(), what = `${who.account}:${id}:${text}`; let shown = false;   // the word guard may keep it off the page
    bg('POST', `/posts/${id}/comments`, { id: retryId(what), text }, (r: any) => { arrived(what); replacePost(r.post); }, (m, p, b) => kindly(call)(m, p, b).catch((e: any) => {
      if (same(who)) { if (shown) set(s => { const c = s.posts.find(x => x.id === id)?.comments; const i = c ? c.map(x => x.by === 'me' && x.text === text).lastIndexOf(true) : -1; if (i >= 0) c!.splice(i, 1); }); kept?.(); }   // not posted: it doesn't stay on the page, and the words go back to the box
      throw e; })); set(s => { const p = s.posts.find(x => x.id === id); if (!p) return; const bad = s.privacy.commentGuard && s.privacy.guardWords.some(w => text.toLowerCase().includes(w.toLowerCase())); if (!bad) { p.comments.push({ by: 'me', text }); shown = true; } }); },
  share: id => { bg('POST', `/posts/${id}/share`); set(s => { const p = s.posts.find(x => x.id === id); if (p) p.shares++; }); },
  addPost: p => { const id = uid('p'); bg('POST', '/posts', { ...p, id }, replacePost); set(s => { s.posts.unshift({ ...p, id, by: 'me', at: Date.now(), reactions: { heart: 0, fire: 0, laugh: 0, touch: 0, clap: 0, boom: 0 }, comments: [], shares: 0, views: 0, mine: true }); }); },
  deletePost: id => { bg('DELETE', `/posts/${id}`); set(s => { s.posts = s.posts.filter(p => p.id !== id); }); },
  send: (cid, text) => { bg('POST', `/chats/${cid}/messages`, { text }, replaceChat); set(s => { const c = s.chats.find(x => x.id === cid); if (c) c.msgs.push({ id: uid('m'), from: 'me', text, at: Date.now() }); }); },
  reactMsg: (cid, mid, moji) => { bg('POST', `/chats/${cid}/messages/${mid}/react`, { moji }, replaceChat); set(s => { const m = s.chats.find(x => x.id === cid)?.msgs.find(x => x.id === mid); if (m) m.react = m.react === moji ? undefined : moji; }); },
  togglePin: id => { const c0 = useSocial.getState().chats.find(x => x.id === id); bg('PATCH', `/chats/${id}`, { pinned: !c0?.pinned }); set(s => { const c = s.chats.find(x => x.id === id); if (c) c.pinned = !c.pinned; }); },
  toggleMute: id => { const c0 = useSocial.getState().chats.find(x => x.id === id); bg('PATCH', `/chats/${id}`, { muted: !c0?.muted }); set(s => { const c = s.chats.find(x => x.id === id); if (c) c.muted = !c.muted; }); },
  acceptRequest: id => { bg('PATCH', `/chats/${id}`, { request: false }); set(s => { const c = s.chats.find(x => x.id === id); if (c) c.request = false; }); },
  deleteChat: id => set(s => { s.chats = s.chats.filter(c => c.id !== id); }),
  join: id => { bg('POST', `/edges/join/${id}`); set(s => { s.joined = s.joined.includes(id) ? s.joined.filter(x => x !== id) : [...s.joined, id]; }); },
  seeSpark: id => set(s => { if (!s.seenSparks.includes(id)) s.seenSparks.push(id); }),
  vote: (id, v) => { if (!useSocial.getState().votes[id]) bg('POST', `/sparks/${id}/vote`, { v }); set(s => { const sp = s.sparks.find(x => x.id === id); if (!sp?.poll || s.votes[id]) return; s.votes[id] = v; v === 'a' ? sp.poll.va++ : sp.poll.vb++; }); },
  setPrivacy: (k, v) => { if (!may()) return; set(s => { (s.privacy as any)[k] = v; }); bg('PUT', '/social-prefs', { privacy: { [k]: v } }); },
  togglePack: id => { if (!may()) return; set(s => { s.reactionPack = s.reactionPack.includes(id) ? s.reactionPack.filter(x => x !== id) : [...s.reactionPack, id].slice(-12); }); send('reactionPack'); },
  doneLesson: id => { if (!may()) return; set(s => { s.lessons = s.lessons.includes(id) ? s.lessons.filter(x => x !== id) : [...s.lessons, id]; }); send('lessons'); },
  remind: id => { bg('POST', `/edges/remind/${id}`); set(s => { s.reminders = s.reminders.includes(id) ? s.reminders.filter(x => x !== id) : [...s.reminders, id]; }); },
  setMood: id => { if (!may()) return; set(s => { s.profileMood = id; }); send('profileMood'); }, setBio: b => { if (!may()) return; set(s => { s.bio = b; }); send('bio'); },
})), { name: 'vibeloop-social-v1', storage: createJSONStorage(() => AsyncStorage), ...socialOwned, partialize: (x: any) => socialOwned.partialize({ ...x, posts: (x.posts ?? []).slice(0, 60), lives: (x.lives ?? []).slice(0, 20) }) }));   // speed: the saved copy keeps the newest 60 posts, so start-up reads and every save stay small; the server sends the rest

/** `sent` = the authors map that came with the post/Blink (server); used when the account isn't in the creators list. */
/** L1795: my own Drops show my real name and @ID (the signed-in account), never "You" / "@you". */
const meAs = () => { try { const s = require('../lib/api').useSession.getState(); const a = s.accounts?.find((x: any) => x.id === s.activeId); return a ? { name: a.name, handle: a.handle?.startsWith('@') ? a.handle : '@' + a.handle, hue: a.hue ?? 280 } : null; } catch { return null; } };
export const creator = (id: string, sent?: Record<string, Author> | null): any => resolveAuthor(id, useSocial.getState().creators, sent)
  ?? (id === 'me' ? { id, ...(meAs() ?? { name: 'You', handle: '@you', hue: 280 }), city: '', bio: '', followers: 0 } : { id, name: 'Unknown', handle: '@unknown', hue: 280, city: '', bio: '', followers: 0 });
export const compact = (n: number) => (n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k' : String(n));
/** Follow button label honouring Follow Knocks (private accounts): Following / Requested / Follow. */
export const followLabel = (s: { following: string[]; requested?: string[] }, id: string) => (s.following.includes(id) ? 'Following' : (s.requested ?? []).includes(id) ? 'Requested' : 'Follow');
