/** Owner 15 Dec: three round message-status styles of our own (features.msgMarks, OFF).
 *  Admin turns the master on and each style on or off; each person picks one of the allowed styles or keeps the classic ticks. */
export type MarkStyle = 'ticks' | 'rings' | 'face' | 'words' | 'loop';
export const MARK_STYLES = ['rings', 'face', 'words', 'loop'] as const;
const FLAG: Record<(typeof MARK_STYLES)[number], string> = { rings: 'msgMarksRings', face: 'msgMarksFace', words: 'msgMarksWords', loop: 'msgMarksLoop' };
export function allowedMarks(f: Record<string, any> | undefined): MarkStyle[] {
  if (!f || f.msgMarks !== true) return [];
  return MARK_STYLES.filter(k => f[FLAG[k]] === true);
}
/** The style this person sees: their own pick when the admin allows it, else the first allowed one; 'ticks' when off or when they chose ticks. */
export function markStyle(f: Record<string, any> | undefined, pref: MarkStyle | null | undefined): MarkStyle {
  const ok = allowedMarks(f); if (!ok.length || pref === 'ticks') return 'ticks';
  return pref && ok.includes(pref) ? pref : ok[0];
}
export const MARK_WORD: Record<string, string> = { pending: 'Sending', sent: 'Sent', delivered: 'Delivered', read: 'Seen' };
