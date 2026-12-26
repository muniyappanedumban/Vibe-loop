import { inr } from '../lib/locale';

/** The admin's rule for cancelling, as the server keeps it on an order (cancelRules, OFF). backBps: how much comes back after the free time. */
export type CancelRule = { freeMin?: number; freeBeforeMin?: number; backBps: number; missBps?: number; fee?: number; text?: string };
type T = (key: string, words: string) => string;
const part = (bps: number) => `${bps / 100}%`;

/** The rule in plain sentences, the same before ordering and before cancelling. lift: LoopVib's fee of a lift, else an order of the shop. */
export function cancelWords(r: CancelRule, $t: T, lift = false): string {
  const free = [r.freeMin === undefined ? '' : (lift ? $t('app.cancel.free_min_lift', 'You can cancel free for {n} minutes after booking.') : $t('app.cancel.free_min', 'You can cancel free until the shop accepts, and for {n} minutes after ordering.')).replace('{n}', String(r.freeMin)),
    r.freeBeforeMin === undefined ? '' : $t('app.cancel.free_before', 'If you order for later, cancelling is free until {n} minutes before.').replace('{n}', String(r.freeBeforeMin))].filter(Boolean);
  if (!free.length && !lift) free.push($t('app.cancel.free_yes', 'You can cancel free until the shop accepts.'));
  const after = r.backBps >= 10_000 ? (r.fee ? '' : $t('app.cancel.all', 'After that everything comes back too.')) : r.backBps === 0 ? $t('app.cancel.none', 'After that nothing comes back.') : $t('app.cancel.part', 'After that {p} comes back.').replace('{p}', part(r.backBps));
  return [...free, after, r.fee && r.backBps > 0 ? $t('app.cancel.fee', 'A late cancelling fee of {a} is kept.').replace('{a}', inr(r.fee)) : '', lift ? (r.missBps ? $t('app.cancel.miss_part', 'If you are not at the pick up, {p} of the fee comes back.').replace('{p}', part(r.missBps)) : $t('app.cancel.miss_none', 'If you are not at the pick up, the fee doesn’t come back.')) : '', r.text ?? ''].filter(Boolean).join(' ');
}
