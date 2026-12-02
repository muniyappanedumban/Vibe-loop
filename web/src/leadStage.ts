// R113 batch 4: lead stages (vibeloop5 23d605a16). GET /business/leads rows carry stage new|contacted|won|lost (default new);
// PATCH /business/leads/{lid} {stage} → {id, stage}; owner only (403 team member), 404 another business's lead, 422 bad stage.
export const STAGES = ['new', 'contacted', 'won', 'lost'] as const;
export type Stage = typeof STAGES[number];
export const STAGE_LABEL: Record<Stage, string> = { new: 'New', contacted: 'Contacted', won: 'Won', lost: 'Lost' };
export const isStage = (s: unknown): s is Stage => typeof s === 'string' && (STAGES as readonly string[]).includes(s);
/** An older server sends no stage at all: then the column is not shown. */
export const hasStages = (leads: { stage?: unknown }[]) => leads.some(l => l.stage !== undefined);
export const stageOf = (l: { stage?: unknown }): Stage => isStage(l.stage) ? l.stage : 'new';
export const stagePill = (s: Stage) => ({ new: 'pill--muted', contacted: 'pill--warn', won: 'pill--ok', lost: 'pill--bad' } as const)[s];
/** The server's refusals, in words. */
export function stageError(status: number): string {
  if (status === 403) return 'Only the business owner can change a lead’s stage.';
  if (status === 404) return 'This lead isn’t in your business account (it may have been deleted). Refresh the list.';
  if (status === 422) return 'That stage isn’t one VibeLoop accepts. Choose New, Contacted, Won or Lost.';
  return 'The stage could not be saved. Try again.';
}
/** Owner check: /org myRole when team workspaces are on; a server without /org (404) is a single-owner account. */
export const canSetStage = (org: { myRole?: string } | null | 'none') => org === 'none' || (!!org && org.myRole === 'owner');
