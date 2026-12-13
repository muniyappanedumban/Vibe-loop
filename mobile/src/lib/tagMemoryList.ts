// L1633: the hashtags a person used before, newest first, so the make screen can offer them again. Pure (tested); storage in tagMemory.ts.
export const MAX_TAGS = 12;

/** The hashtags in a caption, lower case, each once, in the order written (no @mentions). */
export const hashtagsIn = (text: string): string[] => Array.from(new Set((text.match(/#[\w.]{2,30}/g) ?? []).map(t => t.toLowerCase())));

/** The list after a post: its hashtags go first, nothing twice, at most MAX_TAGS. */
export const withTags = (list: string[], text: string): string[] => {
  const used = hashtagsIn(text);
  return [...used, ...list.filter(t => !used.includes(t))].slice(0, MAX_TAGS);
};

/** The remembered hashtags the caption doesn't have yet. */
export const offerTags = (list: string[], text: string): string[] => {
  const have = hashtagsIn(text);
  return list.filter(t => !have.includes(t));
};

/** A tapped hashtag goes at the end of the caption, after a space, if it still fits. */
export const addTag = (text: string, tag: string, max: number): string => {
  const next = `${text.replace(/\s+$/, '')}${text.trim() ? ' ' : ''}${tag}`;
  return next.length <= max ? next : text;
};

export const readTags = (raw: string | null): string[] => {
  try { const v = JSON.parse(raw || '[]'); return Array.isArray(v) ? v.filter((t): t is string => typeof t === 'string' && /^#[\w.]{2,30}$/.test(t)).slice(0, MAX_TAGS) : []; } catch { return []; }
};
