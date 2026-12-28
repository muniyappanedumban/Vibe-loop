/** The web app opens without a network (features.webOfflineShell, OFF): a small worker keeps this page and its own build files, nothing a person reads.
 *  Turned on when the admin's switch says so, turned off (and its store emptied) when the switch goes off again. Web only; a phone app has its own files. */
import { Platform } from 'react-native';
let state: boolean | null = null;
export function offlineShell(on: boolean, nav: any = (globalThis as any).navigator): 'on' | 'off' | 'none' {
  if (Platform.OS !== 'web' || !nav?.serviceWorker) return 'none';
  if (state === on) return on ? 'on' : 'off';
  state = on;
  if (on) { nav.serviceWorker.register('/sw.js').catch(() => { state = null; }); return 'on'; }
  nav.serviceWorker.getRegistrations?.().then((rs: any[]) => rs.forEach((r) => { r.active?.postMessage('lv-shell-off'); r.unregister(); })).catch(() => {});
  return 'off';
}
