/** How many lines the words of a button may take: one, a little smaller when the room is short. A longer title of several words goes on a second line before it is cut
 *  (narrow phones, large letters, languages with long words). from: longer than this many letters. */
export const titleLines = (t: unknown, from = 20): 1 | 2 => { const s = typeof t === 'string' ? t.trim() : ''; return s.length > from && /\s/.test(s) ? 2 : 1; };
