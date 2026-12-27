// The last message of a chat, in the chat list. A message without words is named for what it is, and never called a post when it isn't one.
// A locked (end-to-end) message shows its words only when this phone has opened it already; the server never has them.
import { shortWords } from './shortWords';
type T = (key: string, words: string) => string;
type Last = { text: string; at: number; what?: string };
type Here = { at: number; plain?: string; kind?: string; deleted?: boolean; sealedOnce?: boolean } | undefined;
/** The words of the last message if it is the same one, opened on this phone, and not to be seen only once. */
export const openedHere = (last: Last, here: Here, cant: string): string =>
  last.what === 'sealed' && here && here.at === last.at && !here.deleted && !here.sealedOnce && here.kind !== 'viewonce' && here.kind !== 'snap' && here.plain && here.plain !== cant ? here.plain : '';
export function lastLine(last: Last, here: Here, t: T, cant = ''): string {
  const words = last.text || openedHere(last, here, cant); if (words) return shortWords(words);
  const K = 'app.chat.lastLine.', n: Record<string, string> = { deleted: t(K + 'deleted', 'Message deleted'), once: t(K + 'once', 'To open once'), sealed: t(K + 'sealed', 'Locked message. Open to read it'), image: t(K + 'image', 'Photo'), video: t(K + 'video', 'Video'), audio: t(K + 'audio', 'Audio'),
    file: t(K + 'file', 'File'), voice: t(K + 'voice', 'Voice message'), contact: t(K + 'contact', 'Contact'), ping: t(K + 'ping', 'Nudge'), call: t(K + 'call', 'Call'), post: t(K + 'post', 'Shared a post'), thing: t(K + 'thing', 'Shared a card') };
  return Object.prototype.hasOwnProperty.call(n, last.what ?? '') ? n[last.what!] : t('app.chat.screens.ChatListV2.open_to_see', 'Open to see this message');
}
