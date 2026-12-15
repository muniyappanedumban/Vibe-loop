// "Hello RAJI" with the screen off (owner OK 15 Dec; features.rjiVoice247 OFF + the person's own voice247 switch).
// Android: a microphone foreground service (Notifee) keeps an ongoing "RAJI is listening" notice the whole time, with a Stop button.
// The listener is Vosk on the phone (react-native-vosk, MIT; models Apache-2.0): only the words "hello raji" are matched, no audio
// is kept or sent anywhere. It never runs when the app is force-closed (Android stops it) and stops on low battery.
// iOS has no such service: there it stays the foreground listener in rjiWake.ts. People never see how this works, only the notice.
const os = () => { try { return require('react-native').Platform.OS as string; } catch { return 'unknown'; } };

export type AlwaysState = 'off' | 'listening' | 'unavailable';
export const WAKE = ['hello raji', 'hey raji', '[unk]'];
const CHANNEL = 'raji-listening';
let running = false; let vosk: any = null;

/** May "always listening" run on this phone? All must hold: admin switch, person's switch, Android, a model on the phone, battery ok. */
export function canRun(o: { admin: boolean; mine: boolean; os?: string; modelDir?: string | null; battery?: number | null }): boolean {
  return o.admin === true && o.mine === true && (o.os ?? os()) === 'android' && !!o.modelDir && (o.battery == null || o.battery >= 0.2);
}

/** Is a heard phrase the wake word? Vosk returns lower-case text. */
export const isWake = (said: string) => /\b(hello|hey)\s+raji\b/i.test(said || '');

export async function startAlways(o: { modelDir: string; title: string; body: string; stop: string; onWake: () => void }): Promise<AlwaysState> {
  if (running) return 'listening';
  let notifee: any, V: any;
  try { notifee = require('@notifee/react-native').default; V = require('react-native-vosk').default; } catch { return 'unavailable'; }
  try {
    await notifee.createChannel({ id: CHANNEL, name: o.title, importance: 2 });
    notifee.registerForegroundService(() => new Promise<void>(() => {}));   // lives until stopAlways()
    await notifee.displayNotification({ id: CHANNEL, title: o.title, body: o.body,
      android: { channelId: CHANNEL, asForegroundService: true, ongoing: true, foregroundServiceTypes: [128 /* microphone */], actions: [{ title: o.stop, pressAction: { id: 'raji-stop' } }] } });
    vosk = new V(); await vosk.loadModel(o.modelDir);
    vosk.onResult((r: any) => { if (isWake(typeof r === 'string' ? r : r?.text)) o.onWake(); });
    await vosk.start({ grammar: WAKE }); running = true; return 'listening';
  } catch { await stopAlways(); return 'unavailable'; }
}

export async function stopAlways(): Promise<void> {
  running = false;
  try { vosk?.stop?.(); vosk?.unload?.(); } catch {} vosk = null;
  try { const n = require('@notifee/react-native').default; await n.stopForegroundService(); await n.cancelNotification(CHANNEL); } catch {}
}
