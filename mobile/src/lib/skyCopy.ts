// Plain names inside ordinary text (owner, 14 Dec: one name for one thing, everywhere). Every text on a screen passes `t` (lib/config.ts),
// and `t` passes it here while Skyline is ON, so no screen can show a coined word by forgetting to ask. The words come from the one list
// (SKY_NAMES, SKY_IN_TEXT in lexicon.ts); this file only makes them read well in a sentence. With Skyline OFF nothing changes.
import { SKY_IN_TEXT, SKY_NAMES } from './lexicon';

/** Whole phrases where word-for-word would read wrongly ("Post a Post", "your Friends sees"), or where Drop means something else. */
const PHRASES: [RegExp, string][] = ([
  ['Future Drop', 'Send Later'], ['Place Drop', 'Share Place'], ['Mystery Drop', 'Mystery message'], ['Place Note Drop', 'Place note'],
  ['Drop my mood', 'Share my mood'], ['Drop my role', 'Share my role'], ['Drop note', 'Leave note'], ['Drop in', 'Join in'],
  ['Post a Drop', 'Share a post'], ['Post as a Drop', 'Share as a post'], ['Post as an audio Drop', 'Share as an audio post'],
  ['Post as a Flick', 'Share as a video'], ['Post at least two Drops', 'Share at least two posts'], ['Post a few more Drops', 'Share a few more posts'],
  ['Follow Knocks', 'Follow requests'], ['Who can Whisper', 'Who can message'], ['your Squad sees', 'your friends see'],
  ['People not in your Squad', 'People who are not your friends'], ['Add friends (?:to your|in) Squad first', 'Add friends first'],
  ['your Squad reads', 'your friends read'], ['Your Squad hasn’t', 'Your friends haven’t'], ['your Squad drops a Mood', 'a friend shares a Mood'], ['not in your Squad', 'not your friend'],
  ['Save your Blinks as Glints', 'Pin your stories'], ['the Squad friends', 'the friends'], ['Squad reading', 'Friends reading'], ['your Yearbook', 'My Year'], ['Book Nook', 'Book Nook'],
  ['local Hoods', 'local groups'], ['Regional Hoods', 'Regional groups'], ['Hood Guard', 'Local group safety'], ['Pairclips of', 'Side by Side videos of'],
  ['Echoes are', 'Voice replies are'], ['Color Day Drop', 'Color Day post'], ['Blink Chain', 'Story chain'], ['an? Story chain', 'a story chain'], ['Hood Board', 'Local group board'], ['Reveal Mystery message', 'Reveal mystery message'],
] as [string, string][]).map(([a, b]) => [new RegExp(`\\b${a}\\b`, 'g'), b]);

/** Everyday nouns: small letters in the middle of a sentence. Names of places in the app (Ads Manager, My Year) keep their capitals. */
const NOUNS = new Set(['Post', 'Posts', 'Story', 'Stories', 'Video', 'Videos', 'Local group', 'Local groups', 'Friends', 'Follower', 'Followers', 'Chain', 'Chains',
  'Remake', 'Remakes', 'Shop', 'Cheers', 'Lounge', 'Lounges', 'Message', 'Notifications', 'Voice Replies', 'Pinned', 'Looks']);
const WORDS = new RegExp(`\\b(${SKY_IN_TEXT.join('|')})\\b`, 'g');
const MID = /[\p{L}\p{N},;&’')}] $/u;      // a word or comma before it: we are inside a sentence

export function skyCopy(s: string): string {
  if (typeof s !== 'string' || !/[A-Z]/.test(s)) return s;
  let out = s; for (const [rx, to] of PHRASES) out = out.replace(rx, to);
  return out.replace(WORDS, (w, _g, at: number) => {
    if (w === 'Nook' && out.slice(at - 5, at) === 'Book ') return w;
    const n = SKY_NAMES[w] ?? w; return NOUNS.has(n) && MID.test(out.slice(0, at)) ? n.toLowerCase() : n;
  });
}

/** The same for a translated text that still carries the coined word in English letters: the language's own word for it when the pack has one. */
export const skyPacked = (s: string, strings: Record<string, string> | undefined): string => typeof s !== 'string' || !/[A-Z]/.test(s) ? s
  : s.replace(WORDS, w => { const n = SKY_NAMES[w] ?? w; return strings?.[`name.${n}`] ?? n; });
