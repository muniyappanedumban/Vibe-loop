// Ads Manager app (R176), the act rows bg vibeloop4 took (agreed with tab vibeloop4): archive / unarchive a campaign and a lead's
// stage, and pause / resume / cancel. Only what the server has (checked 7 Dec): POST /business/campaigns/{cid}/archive|unarchive
// (ads_goals.py), POST /business/campaigns/{cid}/{action} for pause|resume|cancel (routes_advertisers.business_action: a generic
// route), PATCH /business/leads/{lid} (routes_ad_creatives.py). There is no route for a running campaign's budget yet.
// Pure: no network, no React. The stage rules are the website's (web/src/leadStage.ts).

export const STAGES = ['new', 'contacted', 'won', 'lost'] as const;
export type Stage = typeof STAGES[number];
export const STAGE_LABEL: Record<Stage, string> = { new: 'New', contacted: 'Contacted', won: 'Won', lost: 'Lost' };
export const isStage = (s: unknown): s is Stage => typeof s === 'string' && (STAGES as readonly string[]).includes(s);
export const stageOf = (l: { stage?: unknown }): Stage => (isStage(l.stage) ? l.stage : 'new');

/** The server's refusals for a stage change, in words (as the website). */
export function stageError(status: number): string {
  if (status === 403) return 'Only the business owner can change a lead’s stage.';
  if (status === 404) return 'This lead isn’t in your business account (it may have been deleted). Refresh the list.';
  if (status === 422) return 'That stage isn’t one VibeLoop accepts. Choose New, Contacted, Won or Lost.';
  return 'The stage could not be saved. Try again.';
}

/** Owner check: /org myRole when team workspaces are on; a server without /org (404) is a single-owner account. */
export const canSetStage = (org: { myRole?: string } | null | 'none') => org === 'none' || (!!org && org.myRole === 'owner');

export type CampaignAction = 'pause' | 'resume' | 'cancel' | 'archive' | 'unarchive';
/** What a campaign in this status may do here, by the server's own rules: pause from approved or active, resume from paused (the
 *  server checks the money first), cancel unless completed or cancelled (and not offered for a draft, which is deleted instead, or an
 *  archived one, which cancelling would quietly take out of the archive), archive from finished, cancelled or rejected
 *  (ads_goals.ARCHIVABLE), unarchive when archived. Writers only (campaigns.write; no `can` = an older server). */
export const ARCHIVABLE = ['completed', 'cancelled', 'rejected'] as const;
export function campaignActions(status: string, can: readonly string[] | undefined): CampaignAction[] {
  if (can && !can.includes('campaigns.write')) return [];
  const out: CampaignAction[] = [];
  if (status === 'approved' || status === 'active') out.push('pause');
  if (status === 'paused') out.push('resume');
  if (!['completed', 'cancelled', 'draft', 'archived'].includes(status)) out.push('cancel');
  if ((ARCHIVABLE as readonly string[]).includes(status)) out.push('archive');
  if (status === 'archived') out.push('unarchive');
  return out;
}

/** What the confirm step says before each action. */
export const ACTION_WORDS: Record<CampaignAction, { button: string; confirm: string }> = {
  pause: { button: 'Pause', confirm: 'Pause this campaign? Ads stop showing until you resume it.' },
  resume: { button: 'Resume', confirm: 'Resume this campaign? Ads start showing again and spending from your wallet.' },
  cancel: { button: 'Cancel campaign', confirm: 'Cancel this campaign for good? It can’t be restarted; unspent budget stays in your wallet.' },
  archive: { button: 'Archive', confirm: 'Move this campaign to the archive? You can bring it back later.' },
  unarchive: { button: 'Bring back', confirm: 'Bring this campaign back from the archive?' },
};

// ---- R177 budget change (bg vibeloop3's refs/keep/vl3-budget 800c5c8a3, campaign_budget.py), behind adsBudgetChange (strict OFF) ----
//   PUT /business/campaigns/{cid}/budget {budget (paise, 100..100,000,000), reason (5..300)}
//   200 the campaign · 202 {approvalRequired, request} a large raise waits for a second person · 402 money · 403 a raise by a
//   non-owner · 409 below spent / unchanged / a status that can't change · 404 switch off or not yours
export const BUDGET_STATES = ['approved', 'active', 'paused'] as const;
export const budgetOn = (features: Record<string, unknown> | null | undefined) => features?.adsBudgetChange === true;
/** Who may open the budget editor at all: a campaign writer, on a campaign whose budget can change. */
export const mayEditBudget = (status: string, can: readonly string[] | undefined) =>
  (BUDGET_STATES as readonly string[]).includes(status) && (!can || can.includes('campaigns.write'));

export type BudgetCheck = { ok: true; paise: number; raise: boolean } | { ok: false; error: string };
/** The person's rupee text, checked before anything is sent: whole paise in the server's range, not below what is spent, not the
 *  same budget, a raise only for the owner (the server refuses it otherwise), and a reason of 5 to 300 letters. */
export function checkBudget(text: string, reason: string, c: { budget: number; spent: number }, owner: boolean): BudgetCheck {
  const t = text.replace(/[,₹\s]/g, '');
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return { ok: false, error: 'Enter the new budget in rupees, e.g. 2500 or 2500.50.' };
  const paise = Math.round(Number(t) * 100);
  if (paise < 100 || paise > 100_000_000) return { ok: false, error: 'A budget is between ₹1 and ₹10,00,000.' };
  if (paise === c.budget) return { ok: false, error: 'That is already the budget.' };
  if (paise < (c.spent || 0)) return { ok: false, error: 'The budget can’t be lower than what is already spent.' };
  const raise = paise > c.budget;
  if (raise && !owner) return { ok: false, error: 'Only the business owner can raise a budget. You can lower it.' };
  const r = reason.trim().length;
  if (r < 5 || r > 300) return { ok: false, error: 'Say why in a few words (5 to 300 letters).' };
  return { ok: true, paise, raise };
}
