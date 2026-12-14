// R177: change the budget of an approved, running or paused campaign (campaign_budget.py, features.adsBudgetChange, OFF). Pure; same rules as the app's actModel.ts.
export const canChangeBudget = (f: Record<string, unknown> | null | undefined, status: string) => f?.adsBudgetChange === true && ['approved', 'active', 'paused'].includes(status);
/** The typed rupees and reason -> paise, or the one thing to put right. The server checks again: owner, wallet, limits. */
export function newBudget(text: string, reason: string, c: { budget: number; spent: number }): number | string {
  const t = text.replace(/[,₹\s]/g, '');
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return 'Type the new budget in rupees.';
  const p = Math.round(Number(t) * 100);
  if (p < 100 || p > 100_000_000) return 'A budget is between ₹1 and ₹10,00,000.';
  if (p === c.budget) return 'That is already the budget.';
  if (p < (c.spent || 0)) return 'The budget can’t be lower than what is already spent.';
  const n = reason.trim().length; if (n < 5 || n > 300) return 'Say why in a few words (5 to 300 letters).';
  return p;
}
