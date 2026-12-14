// Emergency page (owner 14 Dec 2026, TRAVEL_14DEC 6). The seven national numbers live inside the app, so the page works with no network.
// The server's list (and a state's own numbers from the admin) replaces them when it has been fetched once.
import AsyncStorage from '@react-native-async-storage/async-storage';

export type HelpNumber = { n: string; name: string };
export const NUMBERS: HelpNumber[] = [{ n: '112', name: 'All emergencies' }, { n: '108', name: 'Ambulance (most states)' }, { n: '101', name: 'Fire' }, { n: '181', name: 'Women helpline' },
  { n: '1033', name: 'Highway help' }, { n: '1363', name: 'Tourist helpline' }, { n: '1098', name: 'Child helpline' }];
const KEY = 'vibeloop.emergency';
/** Only real phone numbers are kept: digits, 3 to 11 long. */
export const clean = (a: unknown): HelpNumber[] => Array.isArray(a) ? a.filter(x => x && /^\d{3,11}$/.test(String(x.n)) && typeof x.name === 'string' && x.name.trim()).map(x => ({ n: String(x.n), name: String(x.name).trim().slice(0, 40) })).slice(0, 20) : [];
/** 112 is always there and always first, whatever was saved. */
export const withBuiltIn = (saved: HelpNumber[]): HelpNumber[] => { const list = saved.length ? saved : NUMBERS; return list.some(x => x.n === '112') ? [...list].sort((a, b) => Number(b.n === '112') - Number(a.n === '112')) : [NUMBERS[0], ...list]; };
export const tel = (n: string) => `tel:${n.replace(/\D/g, '')}`;
export type Kept = { numbers: HelpNumber[]; state: HelpNumber[] };
export const keptFrom = (raw: string | null): Kept => { try { const v = JSON.parse(raw ?? '{}'); return { numbers: withBuiltIn(clean(v?.numbers)), state: clean(v?.state) }; } catch { return { numbers: NUMBERS, state: [] }; } };
export const loadKept = () => AsyncStorage.getItem(KEY).then(keptFrom).catch(() => keptFrom(null));
export const keep = (k: Kept) => AsyncStorage.setItem(KEY, JSON.stringify(k)).catch(() => {});
