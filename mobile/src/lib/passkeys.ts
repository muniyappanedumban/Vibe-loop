// Passkeys need the browser (navigator.credentials). The Android and iPhone apps have nothing for it yet: they can list and remove, not add or sign in.
import { Platform } from 'react-native';
import { ApiError, call } from './api';
import { addOptions, added, useOptions, used } from './passkeyWire';
const cred = () => (globalThis as any).navigator?.credentials;
export const passkeysHere = (): boolean => Platform.OS === 'web' && !!(globalThis as any).PublicKeyCredential && !!cred()?.create;
export type Passkey = { id: string; name: string; at: number; lastUsedAt: number | null };

/** Both calls need proof that it's the person; asked once, so the token is kept for the second call. */
export async function addPasskey(name: string): Promise<Passkey> {
  let proof = 'none'; let o: any;
  try { o = await call('POST', '/me/passkeys/begin', {}, 12000, proof); }
  catch (e: any) {
    const d = e instanceof ApiError ? e.body?.detail : null; if (d?.code !== 'step_up_required') throw e;
    const { requestStepUp } = require('../components/StepUpHost');
    const tok = await requestStepUp('passkey', Array.isArray(d.methods) ? d.methods : ['password']); if (!tok) throw Object.assign(new Error(''), { name: 'AbortError' });
    proof = tok; o = await call('POST', '/me/passkeys/begin', {}, 12000, proof);
  }
  return call<Passkey>('POST', '/me/passkeys', added(name, await cred().create(addOptions(o))), 12000, proof);
}
/** The server's sign-in answer; lib/sync finishes it like every other sign-in. */
export async function passkeyAnswer(): Promise<any> {
  const o = await call('POST', '/auth/passkey/begin', {});
  return call('POST', '/auth/passkey/finish', used(await cred().get(useOptions(o))));
}
