// Share out of LoopVib (owner 26 Dec; features.shareApps, OFF): people see only the apps the admin switched on, each with its own switch (backend/app/ideas26.py SHARE).
// Pure: which apps show and the address that opens each one with the words. No app is asked for anything and nothing is sent by itself. test/shareApps.test.ts.
export type ShareApp = { id: string; name: string; needs: string; copy?: boolean; open: (text: string) => string };
const e = encodeURIComponent;
export const SHARE_APPS: ShareApp[] = [
  { id: 'whatsapp', name: 'Chat app', needs: 'shareWhatsapp', open: t => `https://wa.me/?text=${e(t)}` },
  { id: 'instagram', name: 'Photo app', needs: 'shareInstagram', copy: true, open: () => 'https://www.instagram.com/' },      // it takes no words from outside: they are copied first
  { id: 'youtube', name: 'Video app', needs: 'shareYoutube', copy: true, open: () => 'https://www.youtube.com/' },
  { id: 'sms', name: 'SMS', needs: 'shareSms', open: t => `sms:?body=${e(t)}` },
  { id: 'mail', name: 'E-mail', needs: 'shareMail', open: t => `mailto:?subject=LoopVib&body=${e(t)}` },
];
/** These take no words from outside, so the words are copied first. */
export const copies = (a: ShareApp) => !!a.copy;
export const appsOn = (features: Record<string, unknown>): ShareApp[] => SHARE_APPS.filter(a => features[a.needs] === true);
export type ShareWhat = { message?: string; url?: string; title?: string };
/** Our own list, or the phone's? A file (a bill, a picture) always goes the phone's way: it is the person's own, and saving it is in that list too. */
export const ourList = (features: Record<string, unknown>, c: ShareWhat): boolean => features.shareApps === true && !(c.url && !/^https?:/i.test(c.url)) && !!(c.message || c.url);
export const wordsOf = (c: ShareWhat): string => [c.message, c.url && !(c.message ?? '').includes(c.url) ? c.url : ''].filter(Boolean).join('\n');
