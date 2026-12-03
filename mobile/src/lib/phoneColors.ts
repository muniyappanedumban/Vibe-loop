// Curated 060 (features.phoneColors, OFF): one set per account, on this phone; it goes when the account is signed out of this phone.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';
import { useConfig } from './config';
import { Pal, Pals, readPals } from './phoneColorsRule';

const KEY = (id: string) => `vl.phoneColors.${id}`;
export const phoneColorsOn = () => (useConfig.getState().cfg.features as any)?.phoneColors === true;
export async function phonePals(id = useSession.getState().activeId): Promise<Pals> { return id ? readPals(await AsyncStorage.getItem(KEY(id))) : {}; }
/** null = no longer kept on the phone. */
export async function keepPal(id: string, m: 'glow' | 'hush', p: Pal | null): Promise<void> {
  const next = { ...(await phonePals(id)) }; if (p) next[m] = p; else delete next[m];
  if (Object.keys(next).length) await AsyncStorage.setItem(KEY(id), JSON.stringify(next)); else await AsyncStorage.removeItem(KEY(id));
}
export async function forgetPals(id = useSession.getState().activeId) { if (id) await AsyncStorage.removeItem(KEY(id)); }
onForgetAccount(id => { forgetPals(id).catch(() => {}); });
