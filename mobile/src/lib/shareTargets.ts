// CAT10K M097.A07 default share target + A08 recent share targets (vibeloop4): device-local, per account; nothing is sent
// anywhere. ShareToChat lists your default chat first, then the chats you shared to most recently, then the rest.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { useSession } from './api';
import { catalogOn, itemId } from './catalog10k';

type S = { recent: string[]; def: string | null };
export const useShareTargets = create<S>(() => ({ recent: [], def: null }));
const key = () => `vibeloop.shareTargets.${useSession.getState().activeId ?? 'anon'}`;
export const loadShareTargets = () => AsyncStorage.getItem(key()).then(v => useShareTargets.setState(v ? JSON.parse(v) : { recent: [], def: null })).catch(() => {});
const save = () => AsyncStorage.setItem(key(), JSON.stringify(useShareTargets.getState())).catch(() => {});
export function noteShared(convId: string) {
  if (!catalogOn(itemId(97, 8, 1), 'hush')) return;
  useShareTargets.setState(s => ({ recent: [convId, ...s.recent.filter(x => x !== convId)].slice(0, 8) })); save();
}
export function setDefaultTarget(convId: string | null) { useShareTargets.setState({ def: convId }); save(); }
export function orderTargets<T extends { id: string }>(convs: T[]): T[] {
  const { recent, def } = useShareTargets.getState();
  const useDef = catalogOn(itemId(97, 7, 1), 'hush'), useRec = catalogOn(itemId(97, 8, 1), 'hush');
  const rank = (c: T) => (useDef && c.id === def ? -100 : useRec && recent.includes(c.id) ? recent.indexOf(c.id) - 50 : 0);
  return [...convs].sort((a, b) => rank(a) - rank(b));
}
