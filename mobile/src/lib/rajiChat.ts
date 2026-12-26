// The small rules of the RAJI chat screen, apart from the screen so they can be tested: which line can be asked again, and what a temporary
// chat sends along (its earlier lines live only on this phone).
export type ChatLine = { from: 'user' | 'rji'; text: string; source?: string };
/** The place of the person's last question when it can be asked again or changed: the server's last pair must be exactly this one, so an answer
 *  that came from the fixed rules or from this phone (never saved as a pair on the server) cannot be replaced there. -1: none. */
export function lastAsk(lines: ChatLine[]): number {
  for (let i = lines.length - 1; i >= 0; i--) if (lines[i].from === 'user') return i;
  return -1;
}
export const savedPair = (lines: ChatLine[]): boolean => { const i = lastAsk(lines); return i >= 0 && lines.length === i + 2 && lines[i + 1].from === 'rji' && !['rules', 'phone'].includes(lines[i + 1].source ?? ''); };
/** How long the person has waited, as the words to show: a longer wait says so and never looks frozen. */
export const waitStep = (sec: number): 'writing' | 'still' | 'slow' => sec < 4 ? 'writing' : sec < 12 ? 'still' : 'slow';
export const tempTurns = (lines: ChatLine[]) => lines.slice(-12).map(l => ({ from: l.from, text: l.text.slice(0, 4000) }));
