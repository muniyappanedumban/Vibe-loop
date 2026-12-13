// "Hello RAJI" wake word (audit row 13): the matching rule, kept free of native code so it can be tested. The server strips the wake word the
// same way (rji_phone.strip_wake). Speech engines often write the name as "RJ", "RJJ" or "R J I", so the admin's list carries those spellings.
/** The command said after the wake word, or null when the text does not start with one. "Hello RAJI, set an alarm" → "set an alarm". */
export function afterWake(text: string, words: string[]): string | null {
  const t = (text || '').trim().toLowerCase().replace(/\s+/g, ' ');
  for (const w of [...words].sort((a, b) => b.length - a.length)) {
    const k = w.trim().toLowerCase(); if (!k) continue;
    if (t === k) return '';
    if (t.startsWith(k) && /[\s,.!:-]/.test(t[k.length])) return t.slice(k.length).replace(/^[\s,.!:-]+/, '');
  }
  return null;
}
/** May the phone listen now? Every yes is needed: the admin's switch, the person's own opt-in and microphone switch, the app in front, battery not low. */
export const mayListen = (x: { adminOn: boolean; optedIn: boolean; micOn: boolean; appActive: boolean; batteryLow: boolean }): boolean =>
  x.adminOn && x.optedIn && x.micOn && x.appActive && !x.batteryLow;
