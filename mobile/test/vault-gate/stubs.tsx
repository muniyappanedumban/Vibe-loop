// @ts-nocheck
import React from 'react';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
// The app's own session library, reading the stored session late, as on a phone.
export const useSession: any = create(persist(() => ({ activeId: null as any, accounts: [] as any[] }), { name: 'vibeloop-session', storage: createJSONStorage(() => ({ getItem: async () => { await new Promise(r => setTimeout(r, 60)); return JSON.stringify({ state: { activeId: 'A', accounts: [{ id: 'A' }, { id: 'B' }, { id: 'C' }, { id: 'D' }] }, version: 0 }); }, setItem: async () => {}, removeItem: async () => {} })) }));
export const useChat: any = create(() => ({ parts: { convs: true }, ready: true, convsOf: null as any, convs: [{ id: 'cv_v' }, { id: 'cv_a' }], msgs: { cv_v: [{ id: 'm1' }] } }));
export const calls: string[] = []; export const chat = { ensure: async () => { calls.push('ensure'); }, resync: async (id: string) => { calls.push('resync ' + id); }, openConv: async (id: string) => { calls.push('open ' + id); }, markRead: async (id: string) => { calls.push('read ' + id); } };
export const flags: any = { on: true, bp: null, screens: {} }; export const feature = () => flags.on; export const useFeature = () => flags.on;
export const disk: Record<string, string> = {}; export const io = { fail: false, wait: null as null | Promise<void>, writes: 0, failWrite: false, failKey: '', auth: true, delays: [] as number[] };
export const getItemAsync = async (k: string) => { if (io.wait) await io.wait; if (io.fail) throw new Error('keystore'); return disk[k] ?? null; };
export const setItemAsync = async (k: string, v: string) => { if (io.failWrite || (io.failKey && k === io.failKey)) throw new Error('full'); const ms = io.delays.shift(); if (ms) await new Promise(r => setTimeout(r, ms)); io.writes++; disk[k] = v; };
export const authenticateAsync = async () => ({ success: io.auth });
export const note: Record<string, string> = {}; export default { getItem: async (k: string) => note[k] ?? null, setItem: async (k: string, v: string) => { note[k] = v; } };
export const CC: any = { bg: '#fff', teal: '#000', ink: '#000', coral: '#f00', tealSoft: '#eee', inkSoft: '#999', line: '#ddd', surface: '#fff' };
const Box = (p: any) => <div>{p.children}</div>;
export const CScreen = Box, CCard = Box; export const CHeader = (p: any) => <h1>{p.title}</h1>; export const CBtn = (p: any) => <button onClick={p.onPress}>{p.title}</button>; export const ct: any = {}; export const ChatIcon = () => null;
export const LoadState = (p: any) => <div>{p.loading ? 'Loading' : p.err}</div>;
export const MissingParam = (p: any) => <div id="gone">missing {p.what}</div>;
export const call = async () => null, decrypt = async () => '';
export const useConfig = (f: any) => f({ cfg: { features: {}, screens: flags.screens, resolvedFor: {} } }); export const useBlueprint = () => flags.bp; export const BlueprintScreen = () => <div>LAYOUT</div>;
export const Screen = Box, Header = (p: any) => <h1>{p.title}</h1>, Btn = CBtn, Icon = () => null; export const C: any = {}, T: any = {};
export const t = (_k: string, words: string) => words, online = () => true, safeUrl = () => true, onForgetAccount = () => {};
export const HushLock = (p: any) => <>{p.children}</>;   // Lock Hush has its own tests (test/hushLock.test.ts); this page is about the vault
