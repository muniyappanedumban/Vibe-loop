// The watermark card's pure parts (test/watermark.test.ts). Same settings as backend entitlements.WATERMARK; the server checks again (watermark.problem).
export type Mark = { enabled: boolean; brand: boolean; person: boolean; choice: boolean; name: string; design: string; date: string; place: string; placeText: string; from: string; to: string; position: string; size: number; opacity: number };
export const MARK: Mark = { enabled: true, brand: true, person: true, choice: false, name: 'LoopVib', design: 'pill', date: 'off', place: 'off', placeText: '', from: '', to: '', position: 'bottom_right', size: 0.12, opacity: 0.6 };
const WORDS = /^[A-Za-z0-9\u0900-\u0D7F\u1C50-\u1C7F\uABC0-\uABFF\uAAE0-\uAAFF][A-Za-z0-9 .,&'@+_()\-\u0900-\u0D7F\u1C50-\u1C7F\uABC0-\uABFF\uAAE0-\uAAFF\u200C\u200D]*$/;
export function markProblem(m: Mark): string | null {
  if (m.name.length > 30 || !WORDS.test(m.name)) return "Name: 1 to 30 letters or numbers, in English or an Indian language; spaces and . , & ' @ + _ - ( ) are fine.";
  if (m.place === 'admin' && !m.placeText.trim()) return 'Write the place, or choose “Not shown”.';
  if (m.placeText && (m.placeText.length > 40 || !WORDS.test(m.placeText))) return "Place: up to 40 letters or numbers; spaces and . , & ' @ + _ - ( ) are fine.";
  return m.from && m.to && m.to < m.from ? 'The last day is before the first day.' : null;
}
/** What the preview says: the same order as the server's mark. */
export const markParts = (m: Mark): string[] => [...(m.person ? ['@creator'] : []), m.name, ...(m.date === 'date' ? ['16 Dec 2026'] : m.date === 'time' ? ['16 Dec 2026, 4:00 pm'] : []),
  ...(m.place === 'admin' && m.placeText ? [m.placeText] : m.place === 'poster' ? ['Place on the post'] : [])];
