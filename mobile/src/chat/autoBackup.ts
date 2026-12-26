// Hush · automatic chat backup (vl5 audit #3, 13 Dec). Behind features.chatAutoBackup (OFF) on top of chatBackup.
// Daily, on this phone only: a passphrase-locked .vlbackup in the app's own folder, the passphrase kept in the phone's
// secure store. Optional Wi-Fi only and media copies. Nothing goes to LoopVib or a cloud (cloud backup needs OAuth: owner-blocked).
// It runs when Hush opens and a day has passed; there is no background job (no new package).
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { Conv, Msg } from './useChat';
import { count } from '../lib/plural';

export type AutoPrefs = { on: boolean; wifiOnly: boolean; media: boolean; lastAt: number; lastNote?: string };
export const AUTO_KEY = 'vl.chatBackup.auto';
export const PASS_KEY = 'vl_chatbackup_auto_pass';
export const KEEP = 7;
export const DAY_MS = 20 * 3600_000;   // "daily": at most once in 20 hours, so a backup made at 9pm doesn't wait until 9pm tomorrow
const DEF: AutoPrefs = { on: false, wifiOnly: true, media: false, lastAt: 0 };

export const isDue = (p: AutoPrefs, now = Date.now()) => p.on && now - (p.lastAt || 0) >= DAY_MS;
export const backupName = (at: number) => `auto-${new Date(at).toISOString().slice(0, 10)}.vlbackup`;
/** Which files to delete so only the newest `keep` automatic backups stay (names sort by date). */
export const toPrune = (names: string[], keep = KEEP) => names.filter(n => /^auto-\d{4}-\d{2}-\d{2}\.vlbackup$/.test(n)).sort().reverse().slice(keep);
/** Media this phone can copy as is: plain links only. `chats` must already be the vault-filtered list (callers use shownChat). Sealed (end-to-end) files stay sealed and are listed by name. */
export const mediaOf = (msgs: Record<string, Msg[]>, chats: Conv[]) => chats.flatMap(c => (msgs[c.id] ?? [])
  .filter(m => !m.deleted && !(m as any).sealedOnce && (m as any).attachment?.url && /^https?:/.test((m as any).attachment.url) && !(m as any).attachment?.sealed)
  .map(m => ({ id: m.id, url: (m as any).attachment.url as string, name: String((m as any).attachment.name || m.id).replace(/[^\w.\-]+/g, '_').slice(0, 80) })));

export async function loadPrefs(): Promise<AutoPrefs> {
  try { const v = await AsyncStorage.getItem(AUTO_KEY); return v ? { ...DEF, ...JSON.parse(v) } : DEF; } catch { return DEF; }
}
export async function savePrefs(p: AutoPrefs) { await AsyncStorage.setItem(AUTO_KEY, JSON.stringify(p)); }

function fs() { return require('expo-file-system') as typeof import('expo-file-system'); }
function secure() { return require('expo-secure-store') as typeof import('expo-secure-store'); }
export function folder() { const { Directory, Paths } = fs(); return new Directory(Paths.document, 'hush-backups'); }

export async function setPass(pass: string | null) {
  const S = secure(); if (pass) await S.setItemAsync(PASS_KEY, pass); else await S.deleteItemAsync(PASS_KEY);
}
export async function hasPass() { try { return !!(await secure().getItemAsync(PASS_KEY)); } catch { return false; } }

/** The automatic backups on this phone, newest first. */
export function listAuto(): { name: string; uri: string }[] {
  try { const d = folder(); if (!d.exists) return []; return d.list().filter((f: any) => /\.vlbackup$/.test(f.name)).map((f: any) => ({ name: f.name, uri: f.uri })).sort((a, b) => b.name.localeCompare(a.name)); }
  catch { return []; }
}

export type RunResult = 'made' | 'off' | 'not-due' | 'wait-wifi' | 'offline' | 'no-pass' | 'empty';
/** Make today's backup if due. `convs` = what the vault lets show now (the same list as the manual backup). `force` = "Back up now". Records the outcome in prefs.lastNote. */
export async function runAuto(convs: Conv[], msgs: Record<string, Msg[]>, force = false): Promise<RunResult> {
  const p = await loadPrefs(); if (!p.on) return 'off'; if (!force && !isDue(p)) return 'not-due';
  const NetInfo = require('@react-native-community/netinfo').default; const net = await NetInfo.fetch().catch(() => null);
  if (!net?.isConnected) return 'offline';
  if (p.wifiOnly && net.type !== 'wifi') { await savePrefs({ ...p, lastNote: 'Waiting for Wi-Fi' }); return 'wait-wifi'; }
  const pass = await secure().getItemAsync(PASS_KEY).catch(() => null); if (!pass) return 'no-pass';
  const { collect, lock } = require('./backup') as typeof import('./backup'); const { File, Directory } = fs();
  const data = await collect(convs); if (!data.convs.length) return 'empty';   // never let an empty file push out a good one
  const text = await lock(data, pass);
  const d = folder(); if (!d.exists) d.create({ intermediates: true, idempotent: true });
  const now = Date.now(); const f = new File(d, backupName(now)); if (f.exists) f.delete(); f.create(); f.write(text);
  let copied = 0;
  if (p.media) {
    const md = new Directory(d, 'media'); if (!md.exists) md.create({ intermediates: true, idempotent: true });
    for (const m of mediaOf(msgs, convs)) {
      const out = new File(md, `${m.id}-${m.name}`); if (out.exists) continue;   // already copied on an earlier day
      try { await File.downloadFileAsync(m.url, out); copied++; } catch { /* a link that expired stays listed by name */ }
    }
  }
  for (const n of toPrune(d.list().map((x: any) => x.name))) { try { new File(d, n).delete(); } catch {} }
  await savePrefs({ ...p, lastAt: now, lastNote: `${count(data.convs.length, 'chat', 'chats')}${data.missed ? `, ${data.missed} not read in full` : ''}${p.media ? ` · ${copied} new media` : ''}` });
  return 'made';
}
