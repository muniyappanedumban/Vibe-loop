// The owner's own apps: opens one, or its page in the right store when it isn't on this phone (server own_apps.py, OFF). No name of an app is written here.
import { Linking, Platform } from 'react-native';
import { call } from './api';

export type OwnApp = { id: string; name: string; iconUrl: string | null; here: boolean; on: boolean; link: { url: string; kind: string; appUrl: string | null } | null };
export const ownApps = () => call<{ items: OwnApp[] }>('GET', `/own-apps?platform=${Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web'}`).then(r => r.items);
/** false: the app has no page for this phone, or the admin closed it here. */
export async function openOwn(id: string): Promise<boolean> {
  const l = (await ownApps()).find(x => x.id === id)?.link; if (!l) return false;
  if (l.appUrl && Platform.OS !== 'web') { try { await Linking.openURL(l.appUrl); return true; } catch { /* not installed: the store's page */ } }
  try { await Linking.openURL(l.url); return true; } catch { return false; }
}
