// Where a finished sign-in goes (moved as it was from NewSignIn.verify, so the phone-first screen routes the same way):
// a deleted-in-grace account gets the keep-my-account screen; a number to confirm gets AddPhone; everybody else Home.
import { call } from './api';

export async function goHomeAfterLogin(navigation: any, r: { needsPhone?: boolean; requirePhone?: boolean } | null | undefined) {
  const del = await call<any>('GET', '/me/deletion').catch(() => null);
  const home = { name: 'Main' };
  const phoneAsk = r?.needsPhone && !del?.scheduled ? [{ name: 'AddPhone', params: { fromLogin: true, required: !!r.requirePhone } }] : [];
  const routes = del?.scheduled ? [home, { name: 'DeleteAccount' }] : [home, ...phoneAsk];
  navigation.reset({ index: routes.length - 1, routes });
}
