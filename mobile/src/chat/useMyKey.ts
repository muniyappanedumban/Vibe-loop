import { useEffect, useState } from 'react';
import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';
import { useSession } from '../lib/api';
import { keyPlace, ownKey } from '../lib/ownKey';
import { myPublicKey } from './e2ee';

/** This account's own public key on this device, or null while there is none (then no screen may say "encrypted").
 *  Looks only: calling ensureKeys from several screens at once could make two different first keys. */
export function useMyKey(on: boolean) {
  const me = useSession(s => s.activeId);
  const [has, setHas] = useState<{ of: string | null; pk: string | null }>({ of: null, pk: null });
  useEffect(() => {
    let live = true; let t: ReturnType<typeof setTimeout> | undefined; if (!on || !me) return;
    const look = async () => {
      let pk: string | null = null;
      try { const raw = Platform.OS === 'web' ? globalThis.localStorage?.getItem(keyPlace(me)) : await SecureStore.getItemAsync(keyPlace(me)); pk = ownKey(myPublicKey(), raw); } catch { /* unreadable: no claim */ }
      if (!live) return; setHas(h => (h.of === me && h.pk === pk ? h : { of: me, pk }));
      if (!pk) t = setTimeout(look, 3000);   // a key may still be on its way; once seen, stop
    };
    look();
    return () => { live = false; if (t) clearTimeout(t); };
  }, [on, me]);
  return on && has.of === me ? has.pk : null;
}
