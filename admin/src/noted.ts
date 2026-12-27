/** Owner, 17 Dec: an ordinary setting is saved with one press and says "Saved successfully." Nobody is asked "Why?" for it.
 *  The history still gets who, when, the old and the new value, and this note, which says plainly that no reason was typed.
 *  Money, keys, staff rights, deleting, people's accounts and closing a whole part or website still ask. */
export const SAVED = 'Saved successfully.';
export const noted = async (what: string): Promise<string> => {
  const line = what.split('\n')[0].replace(/\s*\([^)]*(kept|recorded|saved) in[^)]*\)/i, '').replace(/^(why|reason for)\b:?\s*/i, '').trim();
  return `Changed in the admin, no reason typed: ${line}`.slice(0, 300);
};
/** Does this switch or page touch money, keys or rights? Then the question stays. */
export const careful = (text: string): boolean => /\b(pay|pays|paid|payments?|payouts?|money|wallets?|fees?|prices?|plans?|refunds?|tax|gst|cash|commission|keys?|staff|roles?|bank)\b/i.test(text.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/[_-]/g, ' '));
/** A switch about money, rights or what protects people: one Yes before it changes (owner, 27 Dec: no typed word, no "Why?"). Every other switch changes at once. */
const HIGH = ['money', 'high', 'protected', 'safety', 'privacy', 'security', 'staff'];
export const highImpact = (sensitivity: string | undefined): boolean => HIGH.includes(sensitivity ?? '');
/** The one question before a switch goes on, from what the server says about it (turn_on.py, asks), or null: nothing to ask. */
export type Asks = { key: string; name: string; why: string }[];
export const yesLine = (key: string, name: string, asks: Asks | undefined): string | null => {
  if (!asks?.length) return null; const own = asks.find(a => a.key === key), more = asks.filter(a => a.key !== key);
  return `Turn on ${name}?${own ? ` It is about ${own.why}.` : ''}${more.length ? ` It also turns on ${more.map(a => `${a.name} (${a.why})`).join(', ')}.` : ''}`;
};
export const typedOk = (typedText: string | null, word: string): boolean => typedText !== null && typedText.trim().toUpperCase() === word.trim().toUpperCase();
