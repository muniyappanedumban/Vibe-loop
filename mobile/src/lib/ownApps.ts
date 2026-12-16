// Our own apps on this phone (App Family): is it here, and open it or its store page. The rules are in sisterApps.ts.
import { Linking, Platform } from 'react-native';
import { call } from './api';
import { isHere, onPhone, openWith, type Fam, type Phone } from './sisterApps';

const android = () => require('expo-intent-launcher') as typeof import('expo-intent-launcher');
const phone: Phone = {
  can: u => Linking.canOpenURL(u), open: u => Linking.openURL(u),
  ...(Platform.OS === 'android' ? { launch: (pkg: string) => android().openApplication(pkg),
    // The launcher has no "is it here" of its own: asking for the picture fails with PackageNotFound when it isn't. Any other fault is "not known".
    has: (pkg: string) => android().getApplicationIconAsync(pkg).then(() => true, (e: any) => { if (/not.?found/i.test(`${e?.code} ${e?.message}`)) return false; throw e; }) } : {}),
};
/** Is this app on the phone? null = this phone can't say (every iPhone for now). */
export const ownAppHere = (it: Fam) => (Platform.OS === 'web' ? Promise.resolve(null) : isHere(it, phone));
/** Open the app, or its page in the right store. Counts the tap. */
export function openOwnApp(it: Fam, step?: Parameters<typeof openWith>[2]) {
  call('POST', `/apps/family/${it.id}/open`, { platform: Platform.OS === 'ios' || Platform.OS === 'android' ? Platform.OS : 'web' }).catch(() => {});
  return openWith(Platform.OS === 'web' ? { ...it, link: it.link ? { url: it.link.url } : null } : it, phone, step);
}
export const ownAppsAsked = (items: Fam[]) => onPhone(items, phone.can, undefined, phone.has);
/** Open one of our apps when only its id is known (RAJI, My lunch week). false: it has no page for this phone, or it isn't open here. */
export async function openOwnById(id: string): Promise<boolean> {
  const l = await call<{ items: Fam[] }>('GET', `/own-apps?platform=${Platform.OS === 'ios' || Platform.OS === 'android' ? Platform.OS : 'web'}`); const it = l.items.find(x => x.id === id);
  return !!it?.link && (await openOwnApp(it)) !== 'none';
}
