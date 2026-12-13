// RJI AI on this phone (owner go, 12 Dec): the admin names one model file; the person chooses to download it; after that RJI AI can chat with
// no internet and nothing asked leaves the phone. This file is the whole phone side except the engine itself.
//
// The engine (the native code that runs a .gguf file) is NOT in this build: it is a native package that has to be added and tried on a real
// phone in an app build. Until a build registers one with setEngine(), engineReady() is false, the settings card says so, and no download is
// offered, so nobody spends 1 GB on a file this app version cannot run.
import AsyncStorage from '@react-native-async-storage/async-storage';
import NetInfo from '@react-native-community/netinfo';
import { Directory, File, Paths } from 'expo-file-system';
import { call } from './api';

export type PhoneModel = { name: string; url: string; sizeMb: number; md5: string; minRamGb: number; wifiOnly: boolean; system: string; maxTokens: number; note: string };
export type Engine = { load(path: string): Promise<void>; complete(system: string, turns: { from: 'user' | 'rji'; text: string }[], maxTokens: number): Promise<string>; unload(): Promise<void> };
export type LocalState = 'off' | 'no-engine' | 'not-downloaded' | 'ready';

const KEY = 'rji.local.v1';                       // { md5, name } of the file the person downloaded
let engine: Engine | null = null; let loadedMd5: string | null = null;
export function setEngine(e: Engine | null) { engine = e; loadedMd5 = null; }
export const engineReady = () => engine !== null;

const dir = () => new Directory(Paths.document, 'rji-model');
const fileFor = (m: { md5: string }) => new File(dir(), `${m.md5}.gguf`);

/** The admin's phone model, or null when it is off (404) or the person's AI Chat switch is off (403). */
export async function manifest(): Promise<PhoneModel | null> { try { return await call<PhoneModel>('GET', '/rji/model/phone'); } catch { return null; } }

async function saved(): Promise<{ md5: string; name: string } | null> { try { const v = await AsyncStorage.getItem(KEY); return v ? JSON.parse(v) : null; } catch { return null; } }

/** Works with no internet: reads only what is on the phone. */
export async function localState(m?: PhoneModel | null): Promise<LocalState> {
  const s = await saved();
  if (m === null && !s) return 'off';
  if (!engine) return 'no-engine';
  const have = s ?? (m ? { md5: m.md5 } : null);
  return have && fileFor(have).exists && (!m || s?.md5 === m.md5) ? 'ready' : 'not-downloaded';
}

/** Download after the person said yes. Wi-Fi only when the admin set it. The file is kept only if its size and MD5 match the admin's. */
export async function download(m: PhoneModel): Promise<void> {
  if (!engine) throw new Error('This app version cannot run the model yet. It comes with an app update.');
  const net = await NetInfo.fetch();
  if (!net.isConnected) throw new Error('No internet right now.');
  if (m.wifiOnly && net.type !== 'wifi') throw new Error(`Connect to Wi-Fi first: the model is about ${m.sizeMb} MB.`);
  const d = dir(); if (!d.exists) d.create({ intermediates: true, idempotent: true });
  const f = fileFor(m); if (f.exists) f.delete();
  await File.downloadFileAsync(m.url, f, { idempotent: true });
  const info = f.info({ md5: true });
  if (!info.exists || (info.md5 ?? '').toLowerCase() !== m.md5.toLowerCase()) { try { f.delete(); } catch {} throw new Error('The downloaded file did not match. Nothing was kept; please try again.'); }
  for (const old of d.list()) if (old instanceof File && old.uri !== f.uri) { try { old.delete(); } catch {} }      // one model at a time
  await AsyncStorage.setItem(KEY, JSON.stringify({ md5: m.md5, name: m.name })); loadedMd5 = null;
}

/** Delete the model from the phone. Always allowed, online or not. */
export async function remove(): Promise<void> {
  try { await engine?.unload(); } catch {} loadedMd5 = null;
  try { const d = dir(); if (d.exists) d.delete(); } catch {}
  await AsyncStorage.removeItem(KEY);
}

const FALLBACK_SYSTEM = 'You are RJI AI, the assistant inside VibeLoop. Answer briefly in the language the person writes in. You cannot send, post, pay or change anything. Never ask for passwords, OTPs or card numbers.';
/** One answer from the model on the phone, or null when it is not there. Nothing is sent anywhere. */
export async function answer(turns: { from: 'user' | 'rji'; text: string }[], m?: PhoneModel | null): Promise<string | null> {
  const s = await saved(); if (!engine || !s) return null;
  const f = fileFor(s); if (!f.exists) return null;
  try {
    if (loadedMd5 !== s.md5) { await engine.load(f.uri); loadedMd5 = s.md5; }
    const t = (await engine.complete(m?.system ?? FALLBACK_SYSTEM, turns.slice(-8), m?.maxTokens ?? 300)).trim();
    return t ? t.slice(0, 2000) : null;
  } catch { loadedMd5 = null; return null; }
}
