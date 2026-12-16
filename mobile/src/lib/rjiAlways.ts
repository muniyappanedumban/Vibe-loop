// "Hello RAJI" with the screen off (owner OK 15 Dec; features.rjiVoice247 OFF + the person's own voice247 switch).
// Android: a microphone foreground service (Notifee) keeps an ongoing "RAJI is listening" notice the whole time, with a Stop button.
// The listener is Vosk on the phone (react-native-vosk, MIT; models Apache-2.0): only "hello raj(i)" and "hey raj(i)" are matched, no audio
// is kept or sent anywhere. It never runs when the app is force-closed (Android stops it) and stops on low battery.
// iOS has no such service: there it stays the foreground listener in rjiWake.ts. People never see how this works, only the notice.
import { onLeave } from './accountScope';
const os = () => { try { return require('react-native').Platform.OS as string; } catch { return 'unknown'; } };

export type AlwaysState = 'off' | 'listening' | 'unavailable';
// The word file doesn't know "raji"; its nearest known word is "raj". Vosk leaves out an unknown word, so "hello raji" here would become "hello" alone.
export const WAKE = ['hello raj', 'hey raj', '[unk]'];
const CHANNEL = 'raji-listening';
let running = false; let vosk: any = null; let subs: any[] = [];

/** May "always listening" run on this phone? All must hold: admin switch, person's switch, Android, a model on the phone, battery ok. */
export function canRun(o: { admin: boolean; mine: boolean; os?: string; modelDir?: string | null; battery?: number | null }): boolean {
  return o.admin === true && o.mine === true && (o.os ?? os()) === 'android' && !!o.modelDir && (o.battery == null || o.battery >= 0.2);
}

/** Is a heard phrase the wake word? Vosk returns lower-case text. */
export const isWake = (said: string) => /\b(hello|hey)\s+raji?\b/i.test(said || '');

export type WakeModel = { version: string; files: { path: string; url: string; sha256: string }[] };
/** Admin's fetch rules (owner 15 Dec): quiet = fetch by itself; cellular = mobile data allowed too; userButton = a setup row in settings. */
export type WakeFetch = { quiet: boolean; cellular: boolean; userButton: boolean };
export const FETCH_DEFAULT: WakeFetch = { quiet: true, cellular: false, userButton: true };

/** May a fetch start now? Quiet fetch: on Wi-Fi (or any network when the admin allows mobile data) and only while charging. A tap from the person (now=true) skips the charging rule but still needs a network the admin allows. */
export function mayFetch(f: WakeFetch, net: { type?: string; isConnected?: boolean | null }, charging: boolean, now = false): boolean {
  if (!net.isConnected && net.type !== 'wifi') return false;
  if (net.type !== 'wifi' && !f.cellular) return false;
  if (now) return f.userButton;
  return f.quiet && charging;
}

/** Fetch the admin's wake-word files: each file kept only if its SHA-256 matches. Returns the folder or null (try again later, quietly). */
export async function ensureModel(m: WakeModel | null | undefined, f: WakeFetch = FETCH_DEFAULT, now = false): Promise<string | null> {
  if (!m?.version || !m.files?.length || m.files.some(f => f.path.split('/').includes('..'))) return null;
  try {
    const { File, Directory, Paths } = require('expo-file-system'); const NetInfo = require('@react-native-community/netinfo').default;
    const Battery = require('expo-battery'); const { sha256Hex } = require('./sha256Bytes');
    const root = new Directory(Paths.document, 'raji-wake', m.version.replace(/[^A-Za-z0-9._-]/g, '_'));
    const done = new File(root, '.ok');
    if (done.exists) return root.uri.replace(/^file:\/\//, '');
    const net = await NetInfo.fetch(); const st = await Battery.getBatteryStateAsync();
    if (!mayFetch(f, net, st === Battery.BatteryState.CHARGING || st === Battery.BatteryState.FULL, now)) return null;
    for (const f of m.files) {
      const parts = f.path.split('/'); const d = parts.length > 1 ? new Directory(root, ...parts.slice(0, -1)) : root;
      if (!d.exists) d.create({ intermediates: true, idempotent: true });
      const out = new File(d, parts[parts.length - 1]); if (out.exists) out.delete();
      await File.downloadFileAsync(f.url, out, { idempotent: true });
      const bytes: Uint8Array = await out.bytes(); const sub = (globalThis as any).crypto?.subtle;
      const hex = sub ? Array.from(new Uint8Array(await sub.digest('SHA-256', bytes)), (b: number) => b.toString(16).padStart(2, '0')).join('') : sha256Hex(bytes);
      if (hex !== f.sha256.toLowerCase()) { try { root.delete(); } catch {} return null; }
    }
    done.create(); done.write(m.version);
    const top = new Directory(Paths.document, 'raji-wake'); for (const old of top.list()) if (old instanceof Directory && old.uri !== root.uri) { try { old.delete(); } catch {} }
    return root.uri.replace(/^file:\/\//, '');
  } catch { return null; }
}

export async function startAlways(o: { modelDir: string; title: string; body: string; stop: string; onWake: () => void }): Promise<AlwaysState> {
  if (running) return 'listening';
  let notifee: any, V: any;
  try { notifee = require('@notifee/react-native').default; V = require('react-native-vosk'); } catch { return 'unavailable'; }
  try {
    await notifee.createChannel({ id: CHANNEL, name: o.title, importance: 2 });
    notifee.registerForegroundService(() => new Promise<void>(() => {}));   // lives until stopAlways()
    await notifee.displayNotification({ id: CHANNEL, title: o.title, body: o.body,
      android: { channelId: CHANNEL, asForegroundService: true, ongoing: true, foregroundServiceTypes: [128 /* microphone */], actions: [{ title: o.stop, pressAction: { id: 'raji-stop' } }] } });
    notifee.onForegroundEvent((e: any) => { if (e?.detail?.pressAction?.id === 'raji-stop') stopAlways(); });
    vosk = V; await V.loadModel(o.modelDir);
    subs = [V.onResult((r: any) => { if (isWake(typeof r === 'string' ? r : r?.text)) o.onWake(); })];
    try { const B = require('expo-battery'); subs.push(B.addBatteryLevelListener(({ batteryLevel }: any) => { if (batteryLevel < 0.2) stopAlways(); })); } catch {}   // stops on low battery
    await V.start({ grammar: WAKE }); running = true; return 'listening';
  } catch { await stopAlways(); return 'unavailable'; }
}

export async function stopAlways(): Promise<void> {
  running = false;
  for (const x of subs) { try { x?.remove?.(); } catch {} } subs = [];
  try { vosk?.stop?.(); vosk?.unload?.(); } catch {} vosk = null;
  try { const n = require('@notifee/react-native').default; await n.stopForegroundService(); await n.cancelNotification(CHANNEL); } catch {}
}

onLeave(() => { if (running) stopAlways(); });      // signed out or another account: the microphone stops; it starts again when its owner opens RAJI

/** Is it running right now? (for the settings screen and the listening sign) */
export const isRunning = () => running;

/** Bring the listener in line with the switches: admin + person ON and the files on the phone → start; otherwise stop. Quiet on failure. */
export async function syncAlways(t: { title: string; body: string; stop: string; onWake: () => void }): Promise<AlwaysState> {
  try {
    const { call } = require('./api'); const Battery = require('expo-battery');
    const cap = await call('GET', '/rji/voice/capabilities'); const a = cap?.always ?? {};
    if (!(a.admin === true && a.mine === true)) { await stopAlways(); return 'off'; }
    const modelDir = await ensureModel(a.model, { ...FETCH_DEFAULT, ...(a.fetch ?? {}) }); const battery = await Battery.getBatteryLevelAsync().catch(() => null);
    if (!canRun({ admin: a.admin, mine: a.mine, modelDir, battery })) { await stopAlways(); return 'unavailable'; }
    return await startAlways({ modelDir: modelDir!, ...t });
  } catch { await stopAlways(); return 'off'; }
}

/** The person tapped "Set up now" in settings: fetch over the network the admin allows, then start. Returns 'ready' | 'nonet' | 'off'. */
export async function setupNow(t: { title: string; body: string; stop: string; onWake: () => void }): Promise<'ready' | 'nonet' | 'off'> {
  try {
    const { call } = require('./api');
    const cap = await call('GET', '/rji/voice/capabilities'); const a = cap?.always ?? {};
    if (!(a.admin === true && a.mine === true)) return 'off';
    const dir = await ensureModel(a.model, { ...FETCH_DEFAULT, ...(a.fetch ?? {}) }, true);
    if (!dir) return 'nonet';
    await syncAlways(t); return 'ready';
  } catch { return 'nonet'; }
}

/** Are the current word files already on this phone? Quiet check, no network. */
export function modelReady(m: WakeModel | null | undefined): boolean {
  if (!m?.version) return false;
  try { const { File, Directory, Paths } = require('expo-file-system'); return new File(new Directory(Paths.document, 'raji-wake', m.version.replace(/[^A-Za-z0-9._-]/g, '_')), '.ok').exists; } catch { return false; }
}
