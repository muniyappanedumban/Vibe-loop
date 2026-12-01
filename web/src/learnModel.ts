// R54 §9 / R53 §9 (owner approved 2 Dec, R62): the Ads Manager Learning Centre and the Ads & Promotion Guide are help-centre
// articles the admin writes and switches (no second content store). Pure, tested in test/learnModel.test.ts.
/** Help-centre category ids the Learn tab shows, in this order. The admin creates these categories and their articles. */
export const LEARN_CATEGORIES = ['ads-learn', 'ads-guide'] as const;
/** Feature switch for the tab (OFF until an admin turns it on; an unknown key is OFF on the server too). */
export const LEARN_FLAG = 'adworks.learn';
export type Card = { slug: string; title: string; summary?: string; category?: string | null };
export type Home = { categories?: { id: string; name: string; articles: Card[] }[] } | null | undefined;
/** Only the Learn categories, in the fixed order, empty ones dropped. */
export function learnSections(h: Home): { id: string; name: string; articles: Card[] }[] {
  const cats = h?.categories ?? [];
  return LEARN_CATEGORIES.map(id => cats.find(c => c.id === id)).filter((c): c is NonNullable<typeof c> => !!c && c.articles.length > 0);
}
export const learnOn = (features: Record<string, unknown> | null | undefined) => features?.[LEARN_FLAG] === true;
/** Article text as plain paragraphs (never HTML): blank lines split paragraphs, a leading "- " makes a list item. */
type Para = { kind: 'p' | 'li'; text: string };
export function paragraphs(body: string | null | undefined): Para[] {
  return (body ?? '').replace(/\r/g, '').split(/\n{2,}/).flatMap((block): Para[] => {
    const lines = block.split('\n').map(l => l.trim()).filter(Boolean);
    if (lines.length && lines.every(l => /^[-•*] /.test(l))) return lines.map(l => ({ kind: 'li' as const, text: l.replace(/^[-•*] /, '') }));
    return lines.length ? [{ kind: 'p' as const, text: lines.join(' ') }] : [];
  });
}
