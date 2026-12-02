// R71 #47: suggest a ticket's category from what the person wrote. Keyword rules (English, Hinglish, Tanglish, Hindi/Tamil script),
// on the phone only. A SUGGESTION: the person's own pick always wins, and the chip says it was suggested. Switch features.ticketAutoCategory === true (OFF).
// No react-native imports (test/ticketCategory.test.ts).
export const CATS = ['account', 'login', 'payment', 'ads_billing', 'technical', 'privacy_help', 'feature_request', 'feedback'] as const;
export type Cat = typeof CATS[number];
const RULES: [Cat, string[]][] = [
  ['ads_billing', ['ad ', 'ads', 'campaign', 'boost', 'advert', 'lead', 'gst invoice', 'wallet']],
  ['payment', ['payment', 'paid', 'pay ', 'refund', 'charged', 'deducted', 'upi', 'card', 'paisa', 'paise', 'kat gaya', 'kaat', 'subscription', 'plan', 'renew', 'invoice', '₹', 'पैसे', 'भुगतान', 'பணம்']],
  ['login', ['login', 'log in', 'sign in', 'signin', 'otp', 'code', 'password', 'locked out', '2fa', 'two-factor', 'logout', 'लॉगिन', 'ओटीपी']],
  ['privacy_help', ['privacy', 'private', 'block', 'stalk', 'leak', 'data', 'delete my', 'location', 'screenshot', 'निजता']],
  ['account', ['account', 'username', 'handle', 'profile', 'verify', 'verification', 'name change', 'deactivate', 'हैंडल', 'खाता']],
  ['technical', ['crash', 'bug', 'error', 'not working', 'nahi chal', 'kaam nahi', 'slow', 'stuck', 'freeze', 'blank', 'upload fail', 'video', 'notification', 'वेल नहीं', 'वर्क नहीं', 'வேலை செய்யவில்லை']],
  ['feature_request', ['please add', 'feature', 'would be nice', 'wish', 'suggest', 'add option', 'can you add', 'idea']],
  ['feedback', ['love', 'great app', 'thank', 'feedback', 'hate', 'bad app', 'shukriya', 'dhanyavad']],
];
/** The best match by number of keyword hits (ties: the order above, money first). null when nothing matches. */
export function suggestCategory(text: string): Cat | null {
  const t = ` ${text.toLowerCase()} `; if (t.trim().length < 8) return null;
  let best: Cat | null = null, hits = 0;
  for (const [cat, words] of RULES) { const n = words.filter(w => t.includes(w)).length; if (n > hits) { best = cat; hits = n; } }
  return best;
}
