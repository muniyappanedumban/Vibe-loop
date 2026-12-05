/** A call for help (Silent Check). `alerted` = how many it goes to, `sent` = for how many of them the push service has taken it (that isn't a phone, and not a person who saw it); only for the person who asked.
 *  Nothing here says somebody knows of it: an older server doesn't answer `sent`, and then nobody does. No phone in here (test/helpCall.test.ts): the screen gives the translations (words). */
export type Help = { answer: string | null; alerted: number; sent?: number | null; nobodyTold?: boolean };
let $t = (_key: string, english: string): string => english;
export const words = (f: (key: string, english: string) => string): void => { $t = f; };
const whole = (n: unknown): n is number => typeof n === 'number' && Number.isInteger(n) && n >= 0;
export const callLine = () => $t("app.lib.helpCall.call", "Call someone if you need help, or 112.");
export function helpLine(c: Help): string {
  if (!whole(c.alerted) || c.alerted === 0) return `${$t("app.lib.helpCall.nobody_set", "Nobody is set to be told.")} ${callLine()}`;
  if (c.nobodyTold === true) return $t("app.lib.helpCall.nobody_told", "No helper has been told. Call 112 now.");      // the server: no helper's phone can be reached, or nothing went out in 20 s
  if (!whole(c.sent)) return `${$t("app.lib.helpCall.not_confirmed", "Whether it was sent couldn’t be confirmed.")} ${callLine()}`;
  const n = $t("app.lib.helpCall.sent_to", "Sent to {n} of {all} so far.").replace('{n}', String(c.sent)).replace('{all}', String(c.alerted));
  return c.sent === 0 ? `${n} ${callLine()}` : `${n} ${$t("app.lib.helpCall.not_seen", "Nobody may have seen it yet. If nobody answers, call someone, or 112.")}`;
}
/** Two days ago or longer: the server stops counting after one. Not known = not old. */
export const isOld = (c: { answeredAt?: number | null }, now = Date.now()): boolean => typeof c.answeredAt === 'number' && now - c.answeredAt > 2 * 86_400_000;
/** Every 5 s at first, every 30 s after five minutes: one that can't be sent to stays open for a day. */
export const askAgainIn = (tries: number): number => (tries < 60 ? 5_000 : 30_000);
/** Asked again while the page is open, also when it was sent to all: the server takes the count back when a phone's service says no later. */
export const stillOut = (l: (Help & { answeredAt?: number | null })[] | null | undefined): boolean => (l ?? []).some(c => !isOld(c) && c.answer === 'need_help' && whole(c.alerted) && c.alerted > 0 && whole(c.sent));
/** No answer to the call for help itself. A refusal is the server's words; both send the person to the phone. */
export const helpLost = (e: any): string => `${e?.status >= 400 && e.status < 500 && e.message ? e.message : $t("app.lib.helpCall.lost", "We couldn’t confirm that your call for help was sent.")} ${callLine()}`;
