/** LoopVib for Enterprise: agreed prices. Pure rules for the admin Prices tab; the server (enterprise_money.py) checks every one again. */
import { rupees, toPaise } from './enterpriseDesk';

export type Tier = { from: number; to?: number | null; unit: number };
export type PriceModel = { type: string; unit?: number; amount?: number; tiers?: Tier[] } & Record<string, unknown>;
export type EntPrice = { id: string; companyId: string | null; brandId: string; module: string; zone: string; charge: string; model: PriceModel; on: boolean;
  startAt: number | null; endAt: number | null; by: string; approvedBy: string; at: number; applied: boolean };
export const CHARGE_NAMES: Record<string, [string, string]> = {
  view: ['Views', '1,000 views'], click: ['Clicks', 'click'], lead: ['Leads', 'lead'], join: ['Joins', 'join'], branch: ['Branches', 'branch'], package: ['Package', 'package'],
};
export const chargeName = (c: string) => CHARGE_NAMES[c]?.[0] ?? c;
export const unitName = (c: string) => CHARGE_NAMES[c]?.[1] ?? 'unit';
/** Only a price the server marks as applied changes a bill; the others answer a quote and charge nothing. */
export const billing = (p: { applied: boolean }) => p.applied ? 'Changes the bill' : 'Quote only';

/** The price in words. A kind this page cannot write is named by its type, never guessed. */
export function modelWords(m: PriceModel, charge: string): string {
  const u = unitName(charge);
  if (m.type === 'per_unit' && typeof m.unit === 'number') return `${rupees(m.unit)} per ${u}`;
  if (m.type === 'flat' && typeof m.amount === 'number') return `${rupees(m.amount)} fixed`;
  if (m.type === 'volume' && Array.isArray(m.tiers)) return m.tiers.map(t => `${t.from.toLocaleString('en-IN')}${t.to ? `–${t.to.toLocaleString('en-IN')}` : '+'}: ${rupees(t.unit)}`).join(' · ') + ` per ${u}`;
  return `Price of type "${m.type}"`;
}

export type Kind = 'rate' | 'steps' | 'fixed';
/** Views take one rate or volume steps (server rule); a fixed amount is for the other charges. */
export const kindsFor = (charge: string): Kind[] => charge === 'view' ? ['rate', 'steps'] : ['rate', 'steps', 'fixed'];
export const KIND_NAMES: Record<Kind, string> = { rate: 'One rate', steps: 'Steps by quantity', fixed: 'One fixed amount' };
export type StepRow = { upTo: string; rupees: string };

/** What staff typed, as the server's price model, or the reason it cannot be sent. Steps: each "up to" is larger than the one before; the last is left empty (no upper end). */
export function buildModel(kind: Kind, charge: string, amount: string, steps: StepRow[]): { model?: PriceModel; error?: string } {
  const money = (s: string) => { const p = toPaise(s); return p === null || p > 100_000_000 ? null : p; };
  const viewOk = (p: number) => charge !== 'view' || (p >= 100 && p <= 10_000_000);
  if (kind !== 'steps') {
    const p = money(amount); if (p === null) return { error: 'Write the amount in rupees, for example 120 or 120.50.' };
    if (!viewOk(p)) return { error: 'Views: ₹1 to ₹1,00,000 per 1,000 views.' };
    return { model: kind === 'rate' ? { type: 'per_unit', unit: p } : { type: 'flat', amount: p } };
  }
  if (!steps.length || steps.length > 20) return { error: 'Add 1 to 20 steps.' };
  const tiers: Tier[] = []; let from = 1;
  for (let i = 0; i < steps.length; i++) {
    const last = i === steps.length - 1; const p = money(steps[i].rupees); const t = steps[i].upTo.trim().replace(/,/g, '');
    if (p === null) return { error: `Step ${i + 1}: write the amount in rupees.` };
    if (!viewOk(p)) return { error: `Step ${i + 1}: views are ₹1 to ₹1,00,000 per 1,000 views.` };
    if (last) { if (t) return { error: 'Leave "up to" empty on the last step: it has no upper end.' }; tiers.push({ from, unit: p }); break; }
    if (!/^\d{1,9}$/.test(t) || Number(t) < from) return { error: `Step ${i + 1}: "up to" must be a whole number, ${from.toLocaleString('en-IN')} or more.` };
    tiers.push({ from, to: Number(t), unit: p }); from = Number(t) + 1;
  }
  return { model: { type: 'volume', tiers } };
}
/** The body of a change to an existing price: everything it has, with what is being changed. */
export const bodyOf = (p: EntPrice, change: Partial<Pick<EntPrice, 'on'>>, reason: string) =>
  ({ companyId: p.companyId, brandId: p.brandId, module: p.module, zone: p.zone, charge: p.charge, model: p.model, on: p.on, startAt: p.startAt, endAt: p.endAt, ...change, reason });
/** Whether a price holds today: on, started, not ended. */
export function state(p: EntPrice, now: number): 'on' | 'off' | 'not started' | 'ended' {
  if (p.endAt && p.endAt <= now) return 'ended'; if (!p.on) return 'off'; if (p.startAt && p.startAt > now) return 'not started'; return 'on';
}
export const dayMs = (d: string): number | null => /^\d{4}-\d{2}-\d{2}$/.test(d) ? new Date(d + 'T00:00:00+05:30').getTime() : null;
/** The brands a price may name: only the chosen company's own (the server refuses any other). */
export const brandsOf = <B extends { id: string; advertiserId: string | null }>(all: B[] | null | undefined, company: string): B[] => company ? (all ?? []).filter(b => b.advertiserId === company) : [];
/** What part of a company a price covers, in words; empty when it covers everything. */
export const partWords = (brand: string, zone: string, module: string) => [brand && `brand ${brand}`, zone.trim() && `zone ${zone.trim()}`, module === 'glow' ? 'Glow only' : module === 'hush' ? 'Hush only' : ''].filter(Boolean).join(', ');
