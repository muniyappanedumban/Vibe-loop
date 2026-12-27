// GST in the shop: what LoopVib pays itself (switch platformGst) and the rate by the price of one piece (switch gstPriceSteps). Nothing is filled in here: every rate and limit comes from the accountant.
// Server: backend/app/tax_rules.py. Pure, tested in test/shopTaxModel.test.ts.
import { paiseOf } from './refundModel';

export type Pays = { food: { on: boolean; bps: number | null; kinds: string[] }; delivery: { on: boolean; bps: number | null } };
export type Step = { upTo: number; bps: number; aboveBps: number };
/** One row as it is typed; '' = not chosen yet. */
export type StepRow = { kind: string; upTo: string; bps: string; above: string };

export const paysOf = (p?: Partial<Pays>): Pays => ({ food: { on: !!p?.food?.on, bps: p?.food?.bps ?? null, kinds: p?.food?.kinds ?? [] }, delivery: { on: !!p?.delivery?.on, bps: p?.delivery?.bps ?? null } });
export const rowsOf = (s?: Record<string, Step>): StepRow[] => Object.entries(s ?? {}).map(([kind, x]) => ({ kind, upTo: String(x.upTo / 100), bps: String(x.bps), above: String(x.aboveBps) }));
export const stepsOf = (rows: StepRow[]): Record<string, Step> => Object.fromEntries(rows.map(r => [r.kind, { upTo: paiseOf(r.upTo) ?? 0, bps: Number(r.bps), aboveBps: Number(r.above) }]));

/** What is wrong, or ''. pays and rows: only what was changed. */
export function shopTaxProblem(pays: Pays | undefined, rows: StepRow[] | undefined, caReference: string): string {
  if (pays?.food.on && pays.food.bps === null) return 'Choose the GST rate for food first.';
  if (pays?.food.on && !pays.food.kinds.length) return 'Tick which kinds of store the food rule counts for.';
  if (pays?.delivery.on && pays.delivery.bps === null) return 'Choose the GST rate for delivery first.';
  if (rows?.some(r => !r.kind || !paiseOf(r.upTo) || r.bps === '' || r.above === '')) return 'Fill in every field of a price rule, or take the rule away.';
  if (rows && new Set(rows.map(r => r.kind)).size < rows.length) return 'One price rule for each kind of product.';
  const some = !!pays && (pays.food.on || pays.delivery.on || pays.food.bps !== null || pays.delivery.bps !== null) || !!rows?.length;
  return some && !caReference.trim() ? 'Write the accountant’s reference: who pays the GST and at which rate comes from them.' : '';
}
