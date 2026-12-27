import { owned } from '../lib/ownedStore';
import { create } from 'zustand';
import { immer } from 'zustand/middleware/immer';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { Loop, Reaction, Txn, Payout, ApprovalToken, Notice, Audit, Asset, Clip, Insight, Draft, Role } from './types';
import { uid, now, hash, DAY } from '../lib/util';
import { loopScore } from '../lib/score';
import { bg, must, replaceLoop } from '../lib/sync';
import { online } from '../lib/api';


type Settings = {
  pushLoops: boolean; pushReactions: boolean; pushEarnings: boolean; pushSystem: boolean; quietHours: boolean;
  biometric: boolean; mfa: boolean; whoCanJoin: 'invite' | 'request' | 'anyone'; defaultVisibility: 'public' | 'unlisted' | 'supporters';
  aiEnabled: boolean; aiMonthlyCap: number; renderQuality: '720p' | '1080p' | '4K'; autosaveSec: number; language: string; minPayout: number; currency: 'INR'; dark: boolean; showSettingsSearch?: boolean;
};
type State = {
  onboarded: boolean; user: { name: string; handle: string; role: Role }; loops: Loop[]; txns: Txn[]; payouts: Payout[];
  tokens: ApprovalToken[]; notices: Notice[]; audit: Audit[]; assets: Asset[]; clips: Clip[]; history: Clip[][]; future: Clip[][];
  insights: Insight[]; neverIdeas: string[]; settings: Settings; published: { loopId: string; at: number; visibility: string; approver: string; tokenId: string }[];
  briefs: { id: string; brief: string; at: number; out: { hooks: string[]; captions: string[]; formats: string[] } }[];
};
type Actions = {
  finishOnboarding: (name: string, handle: string) => void;
  createLoop: (p: { title: string; template: string; sizeLimit: number; minScore: number; draft: Draft; paidOnly?: boolean }) => string;
  addVersionB: (loopId: string, d: Draft) => Promise<void>;
  react: (loopId: string, r: Omit<Reaction, 'id' | 'at'>) => { ok: boolean; reason?: string };
  makeInvite: (loopId: string) => string;
  setLoopStatus: (loopId: string, s: Loop['status'], reason?: string) => void;
  toggleLoopFlag: (loopId: string, k: 'silent' | 'paidOnly') => void;
  addNote: (loopId: string, n: string) => void;
  cloneLoop: (loopId: string) => string;
  issueToken: (action: ApprovalToken['action'], payload: string) => ApprovalToken;
  consumeToken: (tokenId: string, payload: string) => { ok: boolean; reason?: string };
  publish: (loopId: string, visibility: string, tokenId: string) => { ok: boolean; reason?: string };
  withdraw: (loopId: string) => Promise<void>;
  requestPayout: (amount: number, tokenId: string) => { ok: boolean; reason?: string };
  readNotice: (id: string) => void; readAll: () => void;
  setSetting: <K extends keyof Settings>(k: K, v: Settings[K]) => void;
  addAssetVersion: (id: string, note: string) => void; toggleCore: (id: string) => void;
  clipOp: (fn: (c: Clip[]) => Clip[], label: string) => void; undo: () => void; redo: () => void;
  correctInsight: (id: string, text: string) => void; neverAgain: (idea: string) => void; noteInsight: (id: string, note: string) => void;
  saveBrief: (brief: string, out: State['briefs'][0]['out']) => void;
  log: (action: string, detail: string) => void;
  reset: () => void;
};

/** The settings "Reset to defaults" puts back (features.settingsReset, OFF): notifications, quiet hours, render quality and autosave only. Sign-in, privacy, AI and money settings are never reset in bulk. */
export const RESETTABLE = { pushLoops: true, pushReactions: true, pushEarnings: true, pushSystem: true, quietHours: false, renderQuality: '1080p', autosaveSec: 15 } as const;
const initial = (): State => ({
  onboarded: false, user: { name: '', handle: '', role: 'creator' }, loops: [], txns: [], payouts: [], tokens: [], notices: [], audit: [], assets: [], clips: [],
  history: [], future: [], insights: [], neverIdeas: [], published: [], briefs: [],
  settings: { ...RESETTABLE, biometric: true, mfa: false, whoCanJoin: 'invite', defaultVisibility: 'unlisted', aiEnabled: true, aiMonthlyCap: 500, language: 'Hinglish', minPayout: 500, currency: 'INR', dark: false },
});

const mine = owned<any>(() => useStore.getState().reset());
export const useStore = create<State & Actions>()(persist(immer((set, get) => ({
  ...initial(),
  log: (action, detail) => set(s => { s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action, detail }); }),
  finishOnboarding: (name, handle) => set(s => { s.onboarded = true; if (name) s.user.name = name; if (handle) s.user.handle = handle.startsWith('@') ? handle : '@' + handle; }),
  createLoop: p => {
    const id = uid('loop');
    set(s => {
      s.loops.unshift({ id, title: p.title, template: p.template, sizeLimit: Math.min(50, Math.max(8, p.sizeLimit)), minScore: p.minScore, windowHours: 24, members: [], drafts: [p.draft], reactions: [], status: 'testing', openedAt: now(), notes: [], silent: false, paidOnly: !!p.paidOnly, dna: { mood: 'New', energy: 50, depth: 50, pace: 50 } });
      s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'loop.create', detail: p.title });
    });
    bg('POST', '/loops', { id, title: p.title, template: p.template, sizeLimit: p.sizeLimit, minScore: p.minScore, paidOnly: !!p.paidOnly, draft: p.draft }, replaceLoop);
    return id;
  },
  addVersionB: async (loopId, d) => { if (online()) { replaceLoop(await must<any>('PATCH', `/loops/${loopId}`, { versionB: d })); return; }      // waited for: the page says "added" after it
    set(s => { const l = s.loops.find(x => x.id === loopId); if (l && l.drafts.length < 2) l.drafts.push({ ...d, version: 'B' }); }); },
  react: (loopId, r) => {
    const l = get().loops.find(x => x.id === loopId);
    if (!l) return { ok: false, reason: 'Loop not found' };
    if (l.status !== 'testing') return { ok: false, reason: 'This Loop is locked — reactions are closed.' };
    if (l.reactions.some(x => x.memberId === r.memberId && x.version === r.version)) return { ok: false, reason: 'You already reacted to this version.' };
    set(s => {
      const L = s.loops.find(x => x.id === loopId)!;
      L.reactions.push({ ...r, id: uid('r'), at: now() });
      if (!L.silent) s.notices.unshift({ id: uid('n'), kind: 'reaction', title: `New reaction on Version ${r.version}`, body: r.text ? `“${r.text}”` : 'Reaction without text', at: now(), read: false, route: 'LoopDetail', params: { id: loopId } });
    });
    bg('POST', `/loops/${loopId}/reactions`, r, replaceLoop);
    return { ok: true };
  },
  makeInvite: loopId => { bg('POST', `/loops/${loopId}/invite`, undefined, (inv: any) => set(s => { const l = s.loops.find(x => x.id === loopId); if (l) l.invite = inv; })); const code = uid('inv').slice(4, 12).toUpperCase(); set(s => { const l = s.loops.find(x => x.id === loopId); if (l) l.invite = { code, expiresAt: now() + DAY, used: false }; s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'loop.invite', detail: code }); }); return code; },
  setLoopStatus: (loopId, st, reason) => { bg('PATCH', `/loops/${loopId}`, { status: st, failReason: reason }, replaceLoop); set(s => { const l = s.loops.find(x => x.id === loopId); if (l) { l.status = st; if (reason) l.failReason = reason; } s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: `loop.${st}`, detail: loopId }); }); },
  toggleLoopFlag: (loopId, k) => { set(s => { const l = s.loops.find(x => x.id === loopId); if (l) l[k] = !l[k]; }); const l = get().loops.find(x => x.id === loopId); bg('PATCH', `/loops/${loopId}`, { [k]: l?.[k] }, replaceLoop); },
  addNote: (loopId, n) => { set(s => { const l = s.loops.find(x => x.id === loopId); if (l) l.notes.unshift(n); }); bg('PATCH', `/loops/${loopId}`, { note: n }, replaceLoop); },
  cloneLoop: loopId => { const id = uid('loop'); bg('POST', `/loops/${loopId}/clone`, { id }, replaceLoop); set(s => { const l = s.loops.find(x => x.id === loopId); if (l) s.loops.unshift({ ...JSON.parse(JSON.stringify(l)), id, title: l.title + ' (clone)', reactions: [], status: 'testing', openedAt: now(), failReason: undefined, demo: false }); }); return id; },
  issueToken: (action, payload) => {
    const tok: ApprovalToken = { id: uid('tok'), actor: get().user.handle, action, payloadHash: hash(payload), expiresAt: now() + 5 * 60_000, used: false };
    set(s => { s.tokens.unshift(tok); s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'token.issue', detail: `${action} · ${tok.id}` }); });
    return tok;
  },
  consumeToken: (tokenId, payload) => {
    const t = get().tokens.find(x => x.id === tokenId);
    if (!t) return { ok: false, reason: 'This approval isn’t valid. Please try again.' };
    if (t.used) return { ok: false, reason: 'This approval was already used. Please try again.' };
    if (t.expiresAt < now()) return { ok: false, reason: 'This approval has expired. Please try again.' };
    if (t.payloadHash !== hash(payload)) return { ok: false, reason: 'This changed after it was approved. Please approve it again.' };
    set(s => { s.tokens.find(x => x.id === tokenId)!.used = true; });
    return { ok: true };
  },
  publish: (loopId, visibility, tokenId) => {
    const l = get().loops.find(x => x.id === loopId); if (!l) return { ok: false, reason: 'Loop not found' };
    const sc = loopScore(l); if (sc === null || sc < l.minScore) return { ok: false, reason: `Loop Score must reach ${l.minScore}` };
    const c = get().consumeToken(tokenId, `publish:${loopId}:${visibility}`); if (!c.ok) return c;
    set(s => { const L = s.loops.find(x => x.id === loopId)!; L.status = 'released'; s.published.unshift({ loopId, at: now(), visibility, approver: s.user.handle, tokenId }); s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'publish', detail: `${L.title} · ${visibility}` }); });
    return { ok: true };
  },
  withdraw: async loopId => { const r: any = online() ? await must<any>('POST', `/loops/${loopId}/withdraw`) : null;      // waited for: a post still public is never called withdrawn
    set(s => { const l = s.loops.find(x => x.id === loopId); if (l) l.status = 'locked'; s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'publish.withdraw', detail: loopId }); }); if (r) replaceLoop(r); },
  requestPayout: (amount, tokenId) => {
    const st = get(); const bal = st.txns.reduce((a, t) => a + t.gross - t.fee, 0) - st.payouts.filter(p => p.status !== 'rejected').reduce((a, p) => a + p.amount, 0);
    if (amount < st.settings.minPayout) return { ok: false, reason: `Minimum payout is ${st.settings.minPayout}` };
    if (amount > bal) return { ok: false, reason: 'Amount exceeds available balance' };
    const c = get().consumeToken(tokenId, `payout:${amount}`); if (!c.ok) return c;
    set(s => { s.payouts.unshift({ id: uid('po'), amount, status: 'pending_review', at: now(), tokenId }); s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'payout.request', detail: String(amount) }); });
    return { ok: true };
  },
  readNotice: id => { bg('POST', '/notices/read', [id]); set(s => { const n = s.notices.find(x => x.id === id); if (n) n.read = true; }); },
  readAll: () => { bg('POST', '/notices/read'); set(s => { s.notices.forEach(n => (n.read = true)); }); },
  setSetting: (k, v) => { bg('PUT', '/settings', { [k]: v }); set(s => { (s.settings as any)[k] = v; s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'settings.change', detail: `${String(k)}=${String(v)}` }); }); },
  addAssetVersion: (id, note) => { bg('POST', `/assets/${id}/versions`, { note }); set(s => { const a = s.assets.find(x => x.id === id); if (a) a.versions.push({ v: a.versions.length + 1, at: now(), note }); }); },
  toggleCore: id => { bg('POST', `/assets/${id}/core`); set(s => { const a = s.assets.find(x => x.id === id); if (a) a.coreIdentity = !a.coreIdentity; }); },
  clipOp: (fn, label) => set(s => { s.history.push(JSON.parse(JSON.stringify(s.clips))); s.future = []; s.clips = fn(JSON.parse(JSON.stringify(s.clips))); s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'edit', detail: label }); }),
  undo: () => set(s => { const p = s.history.pop(); if (p) { s.future.push(s.clips); s.clips = p; } }),
  redo: () => set(s => { const f = s.future.pop(); if (f) { s.history.push(s.clips); s.clips = f; } }),
  correctInsight: (id, text) => { bg('PATCH', `/insights/${id}`, { text }); set(s => { const i = s.insights.find(x => x.id === id); if (i) { i.text = text; i.corrected = true; } }); },
  noteInsight: (id, note) => { bg('PATCH', `/insights/${id}`, { note }); set(s => { const i = s.insights.find(x => x.id === id); if (i) i.note = note; }); },
  neverAgain: idea => set(s => { if (!s.neverIdeas.includes(idea)) s.neverIdeas.unshift(idea); }),
  saveBrief: (brief, out) => set(s => { s.briefs.unshift({ id: uid('b'), brief, at: now(), out }); s.audit.unshift({ id: uid('au'), at: now(), actor: s.user.handle, action: 'copilot.generate', detail: brief.slice(0, 40) }); }),
  reset: () => set(() => initial()),
})), { name: 'vibeloop-v1', storage: createJSONStorage(() => AsyncStorage), ...mine, partialize: s => mine.partialize({ ...s, history: [], future: [], audit: s.audit.slice(0, 100), notices: s.notices.slice(0, 100) }) }));

export const balanceOf = (s: State) => s.txns.reduce((a, t) => a + t.gross - t.fee, 0) - s.payouts.filter(p => p.status !== 'rejected').reduce((a, p) => a + p.amount, 0);
