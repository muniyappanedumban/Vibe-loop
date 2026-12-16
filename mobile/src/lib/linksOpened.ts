// Links I opened (linksOpened, OFF): on this phone only, per account, 30 days, at most 200. The server never gets it; leaving the account takes it away.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onForgetAccount, useSession } from './api';
import { feature } from './config';
import { addLink, readLinks, type OpenedLink } from './moreParts';

const key = (id: string | null | undefined) => `vl.links.opened.${id || '-'}`; let turn: Promise<unknown> = Promise.resolve();
const inTurn = <T,>(f: () => Promise<T>): Promise<T> => { const p = turn.then(f, f); turn = p.catch(() => {}); return p; };      // one at a time, so two quick taps both stay
const mine = () => useSession.getState().activeId;
const read = async (id = mine()) => readLinks(await AsyncStorage.getItem(key(id)).catch(() => null), Date.now());
const write = (id: string | null | undefined, l: OpenedLink[]) => AsyncStorage.setItem(key(id), JSON.stringify(l)).catch(() => {});
export const openedLinks = () => inTurn(() => read());
export const rememberLink = (url: string) => { if (!feature('linksOpened')) return; const id = mine(); inTurn(async () => write(id, addLink(await read(id), url, Date.now()))); };
export const forgetLink = (url: string) => { const id = mine(); return inTurn(async () => write(id, (await read(id)).filter(x => x.url !== url))); };
export const forgetLinks = () => { const id = mine(); return inTurn(() => AsyncStorage.removeItem(key(id)).catch(() => {})); };
onForgetAccount(id => { AsyncStorage.removeItem(key(id)).catch(() => {}); });
