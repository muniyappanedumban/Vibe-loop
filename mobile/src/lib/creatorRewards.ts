// Creator rewards (backend creator_rewards.py): what the person sees. Only checked views and minutes count; an amount is an estimate until the month is approved.
export type Got = { kind: 'level' | 'milestone' | 'campaign'; id: string; name: string; at: number; paise: number; why: string };
export type Aim = { id: string; name: string; paise: number; what: 'views' | 'watch'; goal: number; have: number; done: boolean };
export type SeasonAim = Aim & { from: string; to: string; rules: string; joined: boolean };
export type LevelAim = { id: string; name: string; paise: number; views: number; watch: number };
export type Rewards = { on: boolean; got: Got[]; levels: { now: string; month: { views: number; watch: number }; items: LevelAim[] } | null; milestones: Aim[] | null; seasons: SeasonAim[] | null };
/** Whole percent, never 100 before the goal is really reached. */
export const percent = (have: number, goal: number) => goal <= 0 || have >= goal ? 100 : Math.min(99, Math.max(0, Math.floor(have / goal * 100)));
export const nextLevel = (l: NonNullable<Rewards['levels']>) => l.items.find(x => l.month.views < x.views || l.month.watch < x.watch) ?? null;
export const levelName = (l: NonNullable<Rewards['levels']>) => l.items.find(x => x.id === l.now)?.name ?? null;
export const nothing = (r: Rewards) => !r.levels?.items.length && !r.milestones?.length && !r.seasons?.length;
