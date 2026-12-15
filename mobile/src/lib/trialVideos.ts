const DAY = 86_400_000;
/** Which day of the trial it is, from 1; never past the last. */
export const trialDay = (at: number, until: number, now: number) => { const all = Math.max(1, Math.ceil((until - at) / DAY)); return { n: Math.min(all, Math.max(1, Math.floor((now - at) / DAY) + 1)), all }; };
/** A trial is for one video that everyone could see, posted now by somebody online. */
export const canTry = (on: boolean, x: { story: boolean; kind?: string; many: boolean; audience: string; planned: boolean; collab: string; online: boolean }) => on && !x.story && x.kind === 'video' && !x.many && x.audience === 'public' && !x.planned && !x.collab.trim() && x.online;
