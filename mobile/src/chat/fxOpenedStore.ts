/** Hidden messages (chatSendFx hide group) this person opened stay opened on this phone: the ids are kept per account (the newest 500,
 *  lib/sendFxRule OPENED_MAX), read once when a chat first opens (never at app start), and they go when the account leaves this phone (every way
 *  out, like the chat's own cache: lib/api onForgetAccount). Switching accounts empties the list in memory (lib/accountScope onLeave). */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from '../lib/api';
import { onLeave } from '../lib/accountScope';
import { forgetOpened, loadOpened, onOpened, openedIds } from '../lib/sendFxRule';

const KEY = (id: string) => `vl.hushOpened.${id}`;
let readFor: string | null = null; let ready = false;
/** Once per account and app run, the first chat that opens reads the list. */
export function readOpened() {
  const id = useSession.getState().activeId; if (!id || readFor === id) return;
  readFor = id; ready = false;
  AsyncStorage.getItem(KEY(id)).then(v => {
    if (readFor !== id || useSession.getState().activeId !== id) return;
    let ids: unknown[] = []; try { const x = JSON.parse(v || '[]'); if (Array.isArray(x)) ids = x; } catch { /* a broken list is an empty one */ }
    ready = true; loadOpened(ids);
  }).catch(() => { if (readFor === id) ready = true; });
}
onOpened(() => { const id = useSession.getState().activeId; if (id && readFor === id && ready) AsyncStorage.setItem(KEY(id), JSON.stringify(openedIds())).catch(() => {}); });
onLeave(() => { readFor = null; ready = false; forgetOpened(); });
onForgetAccount(id => { AsyncStorage.removeItem(KEY(id)).catch(() => {}); });
