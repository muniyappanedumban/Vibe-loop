// RAJI on this phone (owner go, 12 Dec): the admin names one model file; the person chooses to download it; after that RAJI can chat with
// no internet and nothing asked leaves the phone. This file is the whole phone side except the engine itself.
//
// The engine (the native code that runs a .gguf file) is lib/rjiEngine.ts, in app builds that have llama.rn. Where none is registered with
// setEngine() (the web, older builds), engineReady() is false, the settings card says so, and no download is offered, so nobody spends 1 GB
// on a file this app version cannot run.
import AsyncStorage from '@react-native-async-storage/async-storage';
import NetInfo from '@react-native-community/netinfo';
import { Directory, File, Paths } from 'expo-file-system';
import * as Battery from 'expo-battery';
import { call } from './api';
import { whyNot } from './rjiRoom';
import { tooHot } from './heat';

export type PhoneModel = { name: string; url: string; sizeMb: number; sha256: string; minRamGb: number; wifiOnly: boolean; system: string; maxTokens: number; note: string };
export type Engine = { load(path: string): Promise<void>; complete(system: string, turns: { from: 'user' | 'rji'; text: string }[], maxTokens: number): Promise<string>; unload(): Promise<void> };
export type LocalState = 'off' | 'no-engine' | 'not-downloaded' | 'ready';

const KEY = 'rji.local.v2';                       // { sha256, name } of the file the person downloaded
let engine: Engine | null = null; let loadedSha: string | null = null;
export function setEngine(e: Engine | null) { engine = e; loadedSha = null; }
export const engineReady = () => engine !== null;

const dir = () => new Directory(Paths.document, 'rji-model');
const fileFor = (m: { sha256: string }) => new File(dir(), `${m.sha256}.gguf`);

/** The admin's phone model, or null when it is off (404) or the person's AI Chat switch is off (403). */
export async function manifest(): Promise<PhoneModel | null> { try { return await call<PhoneModel>('GET', '/rji/model/phone'); } catch { return null; } }

async function saved(): Promise<{ sha256: string; name: string } | null> { try { const v = await AsyncStorage.getItem(KEY); return v ? JSON.parse(v) : null; } catch { return null; } }

/** Works with no internet: reads only what is on the phone. */
export async function localState(m?: PhoneModel | null): Promise<LocalState> {
  const s = await saved();
  if (m === null && !s) return 'off';
  if (!engine) return 'no-engine';
  const have = s ?? (m ? { sha256: m.sha256 } : null);
  return have && fileFor(have).exists && (!m || s?.sha256 === m.sha256) ? 'ready' : 'not-downloaded';
}

/** Download after the person said yes. Wi-Fi only when the admin set it. The file is kept only if its SHA-256 matches the admin's. */
export async function download(m: PhoneModel): Promise<void> {
  if (!engine) throw new Error('This app version cannot do this yet. It comes with an app update.');
  const net = await NetInfo.fetch();
  if (!net.isConnected) throw new Error('No internet right now.');
  if (m.wifiOnly && net.type !== 'wifi') throw new Error(`Connect to Wi-Fi first: the download is about ${m.sizeMb} MB.`);
  const bat = await Battery.getPowerStateAsync().catch(() => null); let free: number | null = null; try { free = Paths.availableDiskSpace; } catch {}
  const no = whyNot(m.sizeMb, free, bat?.batteryLevel ?? null, bat?.batteryState === Battery.BatteryState.CHARGING || bat?.batteryState === Battery.BatteryState.FULL); if (no) throw new Error(no);
  const d = dir(); if (!d.exists) d.create({ intermediates: true, idempotent: true });
  const f = fileFor(m); if (f.exists) f.delete();
  await File.downloadFileAsync(m.url, f, { idempotent: true });
  const got = f.exists ? await f.digest('SHA-256').catch(() => '') : '';      // read in pieces by the phone, never the whole file in memory
  if (!got || got.toLowerCase() !== m.sha256.toLowerCase()) { try { f.delete(); } catch {} throw new Error('The downloaded file did not match. Nothing was kept; please try again.'); }
  for (const old of d.list()) if (old instanceof File && old.uri !== f.uri) { try { old.delete(); } catch {} }      // one model at a time
  await AsyncStorage.setItem(KEY, JSON.stringify({ sha256: m.sha256, name: m.name })); loadedSha = null;
}

/** Delete the model from the phone. Always allowed, online or not. */
export async function remove(): Promise<void> {
  try { await engine?.unload(); } catch {} loadedSha = null;
  try { const d = dir(); if (d.exists) d.delete(); } catch {}
  await AsyncStorage.removeItem(KEY);
}

const FALLBACK_SYSTEM = 'You are RAJI, the assistant inside LoopVib. Answer briefly in the language the person writes in. You cannot send, post, pay or change anything. Never ask for passwords, OTPs or card numbers.';
/** One answer from the model on the phone, or null when it is not there. Nothing is sent anywhere. */
export async function answer(turns: { from: 'user' | 'rji'; text: string }[], m?: PhoneModel | null): Promise<string | null> {
  const s = await saved(); if (!engine || !s || tooHot()) return null;      // a hot phone: the server answers instead
  const f = fileFor(s); if (!f.exists) return null;
  try {
    if (loadedSha !== s.sha256) { await engine.load(f.uri); loadedSha = s.sha256; }
    const t = (await engine.complete(m?.system ?? FALLBACK_SYSTEM, turns.slice(-8), m?.maxTokens ?? 300)).trim();
    return t ? t.slice(0, 2000) : null;
  } catch { loadedSha = null; return null; }
}
