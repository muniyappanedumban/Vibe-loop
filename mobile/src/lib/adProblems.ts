// Ad problem cards (features.adProblemCards, OFF): what stops a campaign now, read only from the campaign the server sent (its status, spend,
// hold state and numbers). Nothing is guessed: a campaign without such a state has no card. Pure.
export type AdProblem = 'budget' | 'money' | 'numbers';
type C = { status: string; budget?: number; spent?: number | null; reviewNote?: string | null; impressions?: number | null; state?: { key?: string; by?: string } | null };
const RAN = ['approved', 'active', 'paused', 'completed'];

export function adProblems(c: C): AdProblem[] {
  const out: AdProblem[] = [];
  if ((c.budget ?? 0) > 0 && (c.spent ?? 0) >= (c.budget ?? 0) && RAN.includes(c.status)) out.push('budget');      // the whole budget is spent
  if ((c.state?.key === 'held' && c.state.by === 'money') || (c.status === 'paused' && /^Paused: not enough wallet/.test(c.reviewNote ?? ''))) out.push('money');      // ad_hold: paused for the wallet
  if (['active', 'paused', 'completed'].includes(c.status) && c.impressions === null) out.push('numbers');      // ad_numbers: held back until enough people saw it
  return out;
}
