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
