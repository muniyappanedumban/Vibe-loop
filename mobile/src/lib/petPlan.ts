// Pets, part 2 (server switches petRoutine, petWeight, petHelp, petFamily; all OFF). The server decides; these are only its shapes and small words.
export type PlanParts = { routine: boolean; weight: boolean; help: boolean; family?: boolean };
export type CareItem = { id: string; kind: string; title: string; next: number; every: number; last: number | null };
export type Plan = { id: string; name: string; species: string; parts: PlanParts; kinds: string[]; care: CareItem[]; today: CareItem[]; weights: { kg: number; at: number }[]; people?: Helper[]; helper?: { ok: boolean; owner: string } };
export type Helper = { id: string; name: string; ok: boolean };
export const planTabs = (p: PlanParts) => (['routine', 'weight', 'family', 'help'] as const).filter(k => p[k]);
export const dueLine = (n: number) => (n === 1 ? '1 care item due' : `${n} care items due`);
