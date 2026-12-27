// Where a finished sign-in goes (moved as it was from NewSignIn.verify, so the phone-first screen routes the same way):
// a deleted-in-grace account gets the keep-my-account screen; a number to confirm gets AddPhone; everybody else Home.
import { call } from './api';
import { loadConfig } from './config';

export async function goHomeAfterLogin(navigation: any, r: { needsPhone?: boolean; requirePhone?: boolean } | null | undefined) {
  const del = await call<any>('GET', '/me/deletion').catch(() => null);
  // the person's own settings first, 2.5 s at most: Home was drawn with the signed-out ones and then once more (the same request the sign-in started, not a second one)
  await Promise.race([loadConfig(), new Promise<void>(r => setTimeout(r, 2500))]).catch(() => {});
  const home = { name: 'Main' };
  const phoneAsk = r?.needsPhone && !del?.scheduled ? [{ name: 'AddPhone', params: { fromLogin: true, required: !!r.requirePhone } }] : [];
  const routes = del?.scheduled ? [home, { name: 'DeleteAccount' }] : [home, ...phoneAsk];
  navigation.reset({ index: routes.length - 1, routes });
}
