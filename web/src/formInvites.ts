// What the owner of a lead form is told after inviting people (backend/app/lead_invites.py).
export type InviteCounts = Record<'pending' | 'accepted' | 'declined' | 'expired' | 'revoked' | 'failed', number>;
export type InviteSent = { queued: number; skipped: Record<string, number> };
const WHY: Record<string, string> = { already_member: 'already a member', blocked: 'can’t be invited', no_account: 'without a VibeLoop account', no_consent: 'didn’t agree to be contacted', duplicate: 'already invited', over_limit: 'over the limit for one go', full: 'no room left' };
export const inviteResult = (r: InviteSent) => [`${r.queued} invited`, ...Object.entries(r.skipped).filter(([, n]) => n > 0).map(([k, n]) => `${n} ${WHY[k] ?? 'skipped'}`)].join(' · ');
