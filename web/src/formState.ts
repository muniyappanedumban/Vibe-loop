// Lead-form state labels (R114 port of formState from 130835d9a, owner decision via vibeloop1), on vibeloop8's lead-form review
// (3b1ae214c, features.leadFormReview OFF by default): status held | active | refused | closed, plus refused: reason. Pure; tested.
export type FormState = { status: string; refused?: string | null; expiresAt?: number | null; targetCount?: number | null; responses?: number };
export type Shown = { label: string; tone: 'ok' | 'warn' | 'bad' | 'muted'; live: boolean; why: string | null };
export function formState(f: FormState, now: number): Shown {
  if (f.status === 'held') return { label: 'Waiting for review', tone: 'warn', live: false, why: 'Nobody can see or answer it until VibeLoop has checked it.' };
  if (f.status === 'refused') return { label: 'Not shown', tone: 'bad', live: false, why: f.refused ? `VibeLoop's reason: ${f.refused}` : 'VibeLoop did not approve it. Edit it to send it for review again.' };
  if (f.status === 'closed') return { label: 'Closed', tone: 'muted', live: false, why: null };
  if (f.status !== 'active') return { label: 'Not live', tone: 'muted', live: false, why: null };
  if (f.expiresAt && f.expiresAt <= now) return { label: 'Ended', tone: 'muted', live: false, why: 'Its end date has passed.' };
  if (f.targetCount && (f.responses ?? 0) >= f.targetCount) return { label: 'Full', tone: 'muted', live: false, why: 'It has all the responses it was set to take.' };
  return { label: 'Live', tone: 'ok', live: true, why: null };
}
