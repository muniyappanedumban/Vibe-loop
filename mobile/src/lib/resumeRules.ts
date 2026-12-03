// Reopen where you left off (features.resumeScreen, strict OFF): the phone closed the app while someone was creating or changing something.
// Only screens that open without parameters and hold nobody else's data: no chats, posts, calls, money or sign-in. Pure (test/resumeScreen.test.ts).
export const RESUMABLE: ReadonlySet<string> = new Set(['NewPost', 'StudioHub', 'JoinClips', 'Drafts', 'EditProfile', 'CreatorHub', 'BusinessCampaignNew', 'MyPlans', 'Wellbeing', 'Settings', 'SettingsHub']);
export const KEEP_MS = 30 * 60_000;
export type Left = { account: string; name: string; at: number };
/** What to remember now; null = forget. A screen that was just reopened is not remembered again, so one that crashes can't come back each time. */
export const toKeep = (name: string | null, account: string | null, reopened: string | null, now: number): Left | null =>
  (name && account && name !== reopened && RESUMABLE.has(name) ? { account, name, at: now } : null);
/** The screen to reopen, or null: another account, too long ago, or a damaged note. */
export function toOpen(raw: string | null, account: string | null, now: number): string | null {
  try { const v = JSON.parse(raw ?? 'null'); return v && account && v.account === account && RESUMABLE.has(v.name) && now - v.at >= 0 && now - v.at < KEEP_MS ? v.name : null; } catch { return null; }
}
