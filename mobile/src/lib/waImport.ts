// An exported WhatsApp chat, read on this phone (features.waImport, OFF). Pure: text in, messages out. The file is somebody's, so nothing in it is trusted:
// lines we don't know are kept as words, never run, opened or looked up.
export type OldMsg = { at: number; by: string; text: string; file?: string };
export type OldChat = { msgs: OldMsg[]; people: string[]; first: number; last: number; cut: boolean };
export const MOST_MSGS = 200_000, MOST_TEXT = 60_000_000;
const HIDDEN = /[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g;      // marks WhatsApp puts in, and ones that could turn a name round
// "04/03/21, 9:41 am - Amma: text"  ·  "[04/03/21, 9:41:22 AM] Amma: text"
const LINE = /^\[?(\d{1,4})[/.-](\d{1,2})[/.-](\d{2,4}),? (\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?(?: ?([ap])\.? ?m\.?)?(?:\] ?| [-\u2013] )([\s\S]*)$/i;
const FILED = /^(.+?\.[a-z0-9]{2,5}) \([^()]{3,40}\)$/i, ATTACHED = /^<[^:<>]{3,30}: ?([^<>]+?\.[a-z0-9]{2,5})>$/i;

type Raw = { a: number; b: number; c: number; h: number; m: number; s: number; rest: string };
function head(line: string): Raw | null {
  const x = LINE.exec(line.replace(/[\u202f\u00a0]/g, ' ')); if (!x) return null;
  let h = +x[4]; const m = +x[5], s = +(x[6] ?? 0), half = x[7]?.toLowerCase(); if (half) h = (h % 12) + (half === 'p' ? 12 : 0);
  return h > 23 || m > 59 || s > 59 ? null : { a: +x[1], b: +x[2], c: +x[3], h, m, s, rest: x[8] };
}
/** Day first (India) unless the file itself shows the month is first: 3/25/21. */
export function parseChat(text: string): OldChat {
  const lines = text.slice(0, MOST_TEXT).replace(HIDDEN, '').split(/\r?\n/), raws: (Raw | null)[] = lines.map(head);
  let dayFirst = true; for (const r of raws) if (r && r.a <= 31 && r.a > 12) { dayFirst = true; break; } else if (r && r.b > 12) { dayFirst = false; break; }
  const msgs: OldMsg[] = [], people = new Set<string>(); let cur: OldMsg | null = null, cut = text.length > MOST_TEXT;
  for (let i = 0; i < lines.length; i++) {
    const r = raws[i];
    if (!r) { if (cur && cur.text.length < 20_000) cur.text += '\n' + lines[i]; continue; }
    const at = when(r, dayFirst); if (at === null) { if (cur) cur.text += '\n' + lines[i]; continue; }
    if (msgs.length >= MOST_MSGS) { cut = true; break; }
    const k = r.rest.indexOf(': '), alone = r.rest.endsWith(':') && k < 0 ? r.rest.length - 1 : k; const by = alone > 0 && alone <= 80 ? r.rest.slice(0, alone).trim() : '';
    cur = { at, by, text: by ? r.rest.slice(alone + 1).trim() : r.rest.trim() }; msgs.push(cur); if (by) people.add(by);      // no name: a line of WhatsApp's own ("Messages are end-to-end encrypted")
  }
  for (const m of msgs) {
    m.text = m.text.replace(/\s+$/, ''); const nl = m.text.indexOf('\n'), top = nl < 0 ? m.text : m.text.slice(0, nl), f = ATTACHED.exec(top) ?? FILED.exec(top);
    if (m.by && f && !/[\\/]/.test(f[1])) { m.file = f[1].trim(); m.text = nl < 0 ? '' : m.text.slice(nl + 1); }
  }
  let first = msgs[0]?.at ?? 0, last = first; for (const m of msgs) { if (m.at < first) first = m.at; if (m.at > last) last = m.at; }
  return { msgs, people: [...people], first, last, cut };
}
function when(r: Raw, dayFirst: boolean): number | null {
  const [y, mo, d] = r.a > 31 ? [r.a, r.b, r.c] : dayFirst ? [r.c, r.b, r.a] : [r.c, r.a, r.b]; const year = y < 100 ? 2000 + y : y;
  if (year < 2009 || year > 2100 || mo < 1 || mo > 12 || d < 1 || d > 31) return null;
  const t = new Date(year, mo - 1, d, r.h, r.m, r.s); return t.getMonth() === mo - 1 ? t.getTime() : null;
}

/** "WhatsApp Chat with Amma.txt" → Amma. iPhone: "WhatsApp Chat - Amma.zip". */
export const titleOf = (file: string): string => { const x = /^WhatsApp Chat (?:with|-) (.+?)(?: ?\(\d+\))?\.(?:txt|zip)$/i.exec(file.replace(HIDDEN, '').trim()); return (x?.[1] ?? '').slice(0, 80); };
/** The other person's name is on the file, so in a chat of two the rest is me. Otherwise the person says which one they are. */
export const guessMe = (people: string[], title: string): string | null => (people.length === 2 && people.includes(title) ? people.find(p => p !== title)! : null);
export const textFile = (names: string[]): string | null => names.find(n => /^_chat\.txt$/i.test(n)) ?? names.find(n => /^WhatsApp Chat.*\.txt$/i.test(n)) ?? (names.filter(n => /\.txt$/i.test(n)).length === 1 ? names.find(n => /\.txt$/i.test(n))! : null);

export type Sort = 'picture' | 'video' | 'voice';
const SORTS: Record<string, Sort> = { jpg: 'picture', jpeg: 'picture', png: 'picture', webp: 'picture', gif: 'picture', mp4: 'video', mov: 'video', '3gp': 'video', opus: 'voice', ogg: 'voice', m4a: 'voice', mp3: 'voice', aac: 'voice' };
export const sortOf = (name: string): Sort | null => SORTS[(/\.([a-z0-9]+)$/i.exec(name)?.[1] ?? '').toLowerCase()] ?? null;
/** The bytes must be what the name says. A web page or a program called photo.jpg is left out. */
export function trueKind(name: string, b: Uint8Array): boolean {
  const at = (o: number, s: string) => [...s].every((c, i) => b[o + i] === c.charCodeAt(0)); const k = sortOf(name); if (!k || b.length < 12) return false;
  if (k === 'picture') return (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) || (b[0] === 0x89 && at(1, 'PNG')) || at(0, 'GIF8') || (at(0, 'RIFF') && at(8, 'WEBP'));
  return at(4, 'ftyp') || (k === 'voice' && (at(0, 'OggS') || at(0, 'ID3') || (b[0] === 0xff && (b[1] & 0xe0) === 0xe0)));
}
export const sizeText = (n: number): string => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`);
