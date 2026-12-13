// Lead-form applicant fee on the form screen (server: lead_billing POST /f/{code}/fee; refund on turn-down or close).
export type MyFee = { paid: boolean; refund: { status: string; amount: number } | null };
export const rupeeText = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
export const payLabel = (paise: number) => `Pay fee ${rupeeText(paise)}`;
/** What the footer button does: pay first while a fee is set and not paid, otherwise send. */
export const footerMode = (fee: number | null | undefined, mine: MyFee | undefined): 'pay' | 'send' => (fee && !mine?.paid ? 'pay' : 'send');
export function feeLine(fee: number, mine: MyFee | undefined): string {
  const r = mine?.refund;
  if (r) return r.status === 'processed' ? `Your fee of ${rupeeText(r.amount)} was returned.`
    : r.status === 'failed' ? `Returning your fee of ${rupeeText(r.amount)} didn't go through yet. Our team will sort it out.`
    : `Your fee of ${rupeeText(r.amount)} is being returned.`;
  if (mine?.paid) return `Fee paid (${rupeeText(fee)}). You can send your answers now.`;
  return `This form asks for a fee of ${rupeeText(fee)} to apply. If they turn your application down or close the form first, it comes back to you.`;
}
export const NOT_CONFIRMED = "Your fee payment isn't confirmed yet. Finish paying, or wait a minute and try again.";
