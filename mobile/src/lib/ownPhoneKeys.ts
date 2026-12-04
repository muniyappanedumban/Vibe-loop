// R72 slice 3: small things kept on the phone for one account (wishlist, hidden suggestions, the Flicks hint seen).
// Each key carries the account id, and forgetting the account on this phone removes them (like HushLock / comfortSync).
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';

const BASES = ['vl.kiosk.wishlist', 'vl.explore.hiddenSuggestions', 'vl.flicks.swipeHintSeen'] as const;
export type OwnBase = typeof BASES[number];
export const ownKey = (base: OwnBase, id: string | null = useSession.getState().activeId) => `${base}.${id ?? 'signedOut'}`;
onForgetAccount(id => { BASES.forEach(b => AsyncStorage.removeItem(ownKey(b, id)).catch(() => {})); });
