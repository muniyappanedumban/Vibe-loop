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
/** UX 45: a high-impact switch (money, rights, what protects people) is changed only after its word is typed. */
export const highImpact = (sensitivity: string | undefined): boolean => !!sensitivity && sensitivity !== 'normal';
export const typedOk = (typedText: string | null, word: string): boolean => typedText !== null && typedText.trim().toUpperCase() === word.trim().toUpperCase();
