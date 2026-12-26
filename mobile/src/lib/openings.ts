// The first 3 seconds of a video (owner 26 Dec; openingPlan, OFF): one idea, four openings that belong together, and a look before posting.
// Pure: nothing is sent, nothing is kept, nothing stops a post.
import type { Caption } from '../components/VideoClip';
import { fillHook, type HookTemplate } from './hookTemplates';

export const KINDS = ['say', 'text', 'picture', 'sound'] as const;
export type OpeningKind = (typeof KINDS)[number];
export type Line = HookTemplate & { kind?: OpeningKind; own?: boolean };
export type Opening = { kind: OpeningKind; line: Line; words: string; more: number };

const start = (topic: string) => [...topic.trim().toLowerCase()].reduce((a, c) => (a * 31 + (c.codePointAt(0) ?? 0)) % 9973, 7);

/** One line of each kind for this topic. The same topic begins with the same lines; `turn` moves one kind on by one ("Another"). A kind without lines is left out. */
export function openings(items: Line[], topic: string, turn: Partial<Record<OpeningKind, number>> = {}): Opening[] {
  if (!topic.trim()) return [];
  return KINDS.flatMap(kind => {
    const all = items.filter(x => (x.kind ?? 'text') === kind); if (!all.length) return [];
    const line = all[(start(topic) + (turn[kind] ?? 0)) % all.length]; const w = fillHook(line.pattern, topic);
    return [{ kind, line, words: w.charAt(0).toUpperCase() + w.slice(1), more: all.length - 1 }];
  });
}

export const FIRST_SEC = 1, MOST_WORDS = 6;
const HELLO = /^(hi+|hey+|hello|namaste|namaskar(am)?|vanakkam|namaskara|welcome back|what'?s up|guys|friends|வணக்கம்|नमस्ते|नमस्कार|నమస్తే|నమస్కారం|ನಮಸ್ಕಾರ|നമസ്കാരം|নমস্কার|নমস্তে|નમસ્તે|નમસ્કાર|ਸਤ ਸ੍ਰੀ ਅਕਾਲ|ନମସ୍କାର)(?=$|[\s,!.…])/iu;
export const saysHello = (s: string) => HELLO.test((s || '').trim());
const words = (s: string) => (s || '').trim().split(/\s+/).filter(Boolean);

export type LookId = 'words_there' | 'words_short' | 'no_hello' | 'topic_first' | 'cover' | 'all_words';
/** What can be seen from the post itself, each with yes or not yet. words_short is asked only when there are words at the start. */
export function lookOver(v: { caption: string; captions: Caption[]; trimStart: number; coverAt?: number }): { id: LookId; ok: boolean }[] {
  const first = v.captions.filter(c => c.text.trim() && c.at - v.trimStart <= FIRST_SEC && (c.until ?? Infinity) > v.trimStart).sort((a, b) => a.at - b.at)[0];
  const line = v.caption.trim().split('\n')[0] ?? ''; const said = words(line).filter(w => !w.startsWith('#') && !w.startsWith('@'));
  return [
    { id: 'words_there', ok: !!first },
    ...(first ? [{ id: 'words_short' as const, ok: words(first.text).length <= MOST_WORDS }] : []),
    { id: 'no_hello', ok: !saysHello(line) && !saysHello(first?.text ?? '') },
    { id: 'topic_first', ok: said.length >= 3 && said.length <= 16 },
    { id: 'cover', ok: v.coverAt != null },
    { id: 'all_words', ok: v.captions.filter(c => c.text.trim()).length >= 2 },
  ];
}
