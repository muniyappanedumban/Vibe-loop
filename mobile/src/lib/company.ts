/** LoopVib for Enterprise in the app (features.enterprise, OFF): the small sums and choices of the company page. The server decides; this only shows. */
export type Limits = { total: number | null; daily: number | null; monthly: number | null };
export type Bud = Limits & { id: string; level: string; ref: string; name: string; spent: number; spentDay: number; spentMonth: number };
export type Ask = { id: string; kind: string; amount: number; data: any; status: string; by: string; mine: boolean; note: string; at: number; canDecide: boolean };
export const TABS = ['home', 'branches', 'ads', 'budgets'] as const;
export type Tab = (typeof TABS)[number];
const NEED: Record<Tab, string> = { home: 'dashboard', branches: 'branches', ads: 'ads', budgets: 'budgets' };
/** Pages this person may open, as the server listed them. */
export const tabsOf = (sections: string[]): Tab[] => TABS.filter(t => sections.includes(NEED[t]));
/** 0 to 100; a limit of 0 is full, no limit is null. */
export const used = (spent: number, limit: number | null): number | null => limit == null ? null : limit <= 0 ? 100 : Math.max(0, Math.min(100, Math.floor(spent * 100 / limit)));
export const level = (pct: number): 'ok' | 'near' | 'full' => pct >= 100 ? 'full' : pct >= 80 ? 'near' : 'ok';
/** The limits a budget has, the ones nobody set left out. */
export const meters = (b: Bud): { key: 'total' | 'monthly' | 'daily'; spent: number; limit: number }[] =>
  ([['total', b.spent], ['monthly', b.spentMonth], ['daily', b.spentDay]] as const).flatMap(([key, spent]) => b[key] == null ? [] : [{ key, spent, limit: b[key] as number }]);
/** Requests this person can answer come first, then their own, then the rest; newest first. */
export const order = (xs: Ask[]) => [...xs].sort((a, b) => Number(b.canDecide) - Number(a.canDecide) || Number(b.mine) - Number(a.mine) || b.at - a.at);
/** What a person may do with a campaign now. Parts in review are cancelled by a stop, running ones pause. */
export const actions = (status: string, parts: { status: string }[]) => ({ send: status === 'draft', stop: parts.some(p => ['approved', 'active', 'pending', 'changes'].includes(p.status)), resume: parts.some(p => p.status === 'paused') });
type Key = 'total' | 'monthly' | 'daily';
export type Change = { level: string; ref: string; parts: { key: Key; from: number | null; to: number | null }[] };
/** What a budget request changes, every line of it, so nobody approves new limits without seeing them. */
export const changes = (a: Ask): Change[] => a.kind !== 'budget' ? [] : ((a.data?.items ?? []) as any[]).map(i => ({ level: i.level, ref: i.ref, parts: (['total', 'monthly', 'daily'] as const).filter(k => (i[k] ?? null) !== (i.before?.[k] ?? null)).map(key => ({ key, from: i.before?.[key] ?? null, to: i[key] ?? null })) }));
