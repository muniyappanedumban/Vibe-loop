// One list of plain words for the states and kinds the server sends. About 30 rows showed the server's own word to people:
// "Gold · past_due", "₹99 · captured", "ad topup", "REVOKED". Pages with their own better words (jobs, orders, bookings) keep them.
type T = (key: string, words: string) => string;
const same: T = (_key, words) => words;
const STATES: Record<string, string> = {
  pending: 'Waiting', waiting: 'Waiting', queued: 'Waiting', requested: 'Waiting for an answer', proposed: 'Waiting for an answer', invited: 'Invited', submitted: 'Sent', in_review: 'Being checked', pending_review: 'Being checked', asked: 'Waiting for an answer', review: 'Being checked', in_progress: 'Being worked on',
  processing: 'On its way', scheduled: 'Planned', running: 'Running', active: 'Active', open: 'Open', new: 'New', draft: 'Draft', paused: 'Paused', held: 'On hold', on_hold: 'On hold',
  approved: 'Approved', accepted: 'Accepted', granted: 'Allowed', verified: 'Checked', completed: 'Done', complete: 'Done', done: 'Done', resolved: 'Solved', closed: 'Closed', ended: 'Ended', expired: 'Ended', lapsed: 'Ended',
  rejected: 'Not accepted', refused: 'Not accepted', declined: 'Declined', withdrawn: 'Taken back', revoked: 'Taken back', reversed: 'Taken back', cancelled: 'Cancelled', canceled: 'Cancelled', failed: 'Did not work', suspended: 'Stopped for now', disabled: 'Switched off',
  created: 'Not paid yet', authorized: 'Being checked by the bank', captured: 'Paid', paid: 'Paid', refunded: 'Money sent back', partially_refunded: 'Part of the money sent back', partial_refund: 'Part of the money sent back', past_due: 'Payment needed', disputed: 'Being checked with the bank', settled: 'Settled',
};
const KINDS: Record<string, string> = { subscription: 'Plan', membership: 'Membership', product: 'Shop item', tip: 'Tip', gift: 'Gift', ad_topup: 'Money for ads', shop_wallet: 'Money for the shop', lift_fee: 'Lift fee', rji: 'RAJI', myday: 'My Day', early: 'Early look',
  apply_fee: 'Fee to apply', join_fee: 'Joining fee', join_second: 'Second account', edition_fee: 'Entry fee', ads_billing: 'Bills for ads', feature_request: 'An idea', privacy_help: 'Privacy' };
/** A word nobody listed: no underscores or dots, and a capital letter ("new_device.login" -> "New device login"). */
const tidy = (s: string) => { const w = s.replace(/[_.]+/g, ' ').trim(); return w.charAt(0).toUpperCase() + w.slice(1); };
const say = (list: Record<string, string>, part: string, v: unknown, t: T) => { const s = String(v ?? ''); return Object.hasOwn(list, s) ? t(`app.${part}.${s}`, list[s]) : tidy(s); };
/** What a state means, in people's words. `t` is the app's $t. */
export const plainState = (state: unknown, t: T = same): string => say(STATES, 'state', state, t);
/** What something is: a kind of payment, of request, of event. */
export const plainKind = (kind: unknown, t: T = same): string => say(KINDS, 'kind', kind, t);
