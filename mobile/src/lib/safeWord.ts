// Safe word (owner 21 Dec Safety ideas; features.safeWord OFF). The word is kept on this phone only. When the person sends a message that is
// exactly their safe word, the app asks the server to alert their trusted contacts (POST /me/sos). The server never reads chats for it.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call } from './api';
import { useConfig } from './config';
const KEY = 'vl.safeWord';
let word: string | null | undefined;
export const norm = (t: string) => t.trim().toLowerCase().replace(/\s+/g, ' ');
export async function getSafeWord() { if (word === undefined) word = await AsyncStorage.getItem(KEY).catch(() => null); return word; }
export async function setSafeWord(w: string) { word = norm(w) || null; if (word) await AsyncStorage.setItem(KEY, word); else await AsyncStorage.removeItem(KEY); }
/** pure: is this message the safe word? (a word under 3 letters is never used) */
export const isSafeWord = (text: string, w: string | null | undefined) => !!w && w.length >= 3 && norm(text) === w;
export async function checkSafeWord(text: string) {
  if ((useConfig.getState().cfg.features as any)?.safeWord !== true) return;
  if (isSafeWord(text, await getSafeWord())) call('POST', '/me/sos', {}).catch(() => {});
}
