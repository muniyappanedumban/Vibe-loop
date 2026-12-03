// "Get the pass" with a coupon code in the field. Pure (tested).
export type Buy = { planId: string; coupon?: string };
/** 'check': a code stands there that the server hasn't accepted for this plan, so nobody pays the full price thinking it counted. */
export function buyStep(on: boolean, planId: string, code: string, accepted: string | null): Buy | 'check' {
  const c = on ? code.trim() : ''; if (!c) return { planId };
  return accepted === c ? { planId, coupon: c } : 'check';
}
