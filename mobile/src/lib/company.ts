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
// "Ask about your company" (GET /ent/rji, POST /ent/rji/ask): the company's own figures and the Enterprise help pages; no AI model writes the answers.
export type AskInfo = { on: boolean; helpPages: number; topics: string[] };
export type Answer = { kind: string; answer: string | null; say?: string; sources?: { title?: string }[] };
/** The row shows only when the server lists the page for this person. */
export const canAsk = (sections: string[]): boolean => sections.includes('rji');
/** 2 to 500 characters, as the server takes it. */
export const askable = (q: string): boolean => { const n = q.trim().length; return n >= 2 && n <= 500; };
/** The titles of the help pages an answer came from. */
export const pagesOf = (a: Answer): string[] => (a.sources ?? []).map(s => s?.title).filter((t): t is string => typeof t === 'string' && !!t);
/** A decision about money: one question at a time, and it goes out only on a clear yes. Cancel, a tap outside, Back and a second tap while the question is open send nothing. */
export async function onlyOnYes(gate: { open: boolean }, ask: () => Promise<boolean>, go: () => Promise<void>): Promise<boolean> {
  if (gate.open) return false;
  gate.open = true;
  try { if (await ask() !== true) return false; } finally { gate.open = false; }
  await go(); return true;
}
