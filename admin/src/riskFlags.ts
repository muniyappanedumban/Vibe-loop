// Fraud flags (RiskFlags page): what each flag and number means, in words. Pure; test/staffDesks.test.ts. Server: routes_risk.py.
export const KINDS: Record<string, string> = {
  missed_bookings: 'Bookings missed or called off', driver_signs: 'Odd deliveries or lifts of a driver', invite_abuse: 'Invited accounts on one phone', new_accounts: 'Many new accounts on one phone', staff_refused: 'Odd changes by a staff member',
  payment_velocity: 'Too many or too large payments', repeat_refunds: 'Many refunds to one person', creator_refunds: 'Many sales refunded',
  circular_money: 'Two accounts paying each other', shared_device: 'Payer and creator on one device', earnings_spike: 'Sudden earnings', fake_engagement: 'Reactions from new accounts', ad_clicks: 'Odd ad clicks', coupon_abuse: 'One coupon, several accounts', failed_payments: 'Many payments that didn’t go through',
};
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const SAY: Record<string, (v: never) => string> = {
  ordersLastHour: (v: number) => `${v} paid orders in an hour`, spend24h: (v: number) => `${rs(v)} spent in 24 hours`, refunds30d: (v: number) => `${v} refunds in 30 days`,
  sales30d: (v: number) => `${v} sales in 30 days`, refunded30d: (v: number) => `${v} refunded`, ratio: (v: number) => `${Math.round(v * 100)}% refunded`,
  between: (v: string[]) => `between ${v.join(' and ')}`, payer: (v: string) => `payer ${v}`, orderId: (v: string) => `order ${v}`, devices: (v: number) => `${v} shared device${v === 1 ? '' : 's'}`,
  earned24h: (v: number) => `${rs(v)} earned in 24 hours`, avgDaily30d: (v: number) => `usually ${rs(v)} a day`, accountAgeDays: (v: number) => `account is ${v} days old`,
  reactions: (v: number) => `${v} reactions`, fromNewAccounts: (v: number) => `${v} from new accounts`, authorId: (v: string) => `author ${v}`,
  clicks: (v: number) => `${v} ad clicks in a day`, campaigns: (v: number) => `clicked ${v} campaigns in a day`,
  notCompleted24h: (v: number) => `${v} payments in 24 hours didn’t go through`,
  missed30d: (v: number) => `didn’t come ${v} times in 30 days`, calledOff30d: (v: number) => `called off ${v} times in 30 days`, sameTime: (v: number) => `booked ${v} stores for the same time`,
  farDrops30d: (v: number) => `${v} deliveries ended far from the address in 30 days`, farthestM: (v: number) => `farthest ${v.toLocaleString('en-IN')} m`, driverOff30d: (v: number) => `called off ${v} lifts after saying yes, in 30 days`,
  invited: (v: number) => `${v} people invited`, invitedOnePhone: (v: number) => `${v} of them on one phone`, ownPhone: () => 'on the inviter’s own phone', madeOnePhone24h: (v: number) => `${v} accounts made on one phone in 24 hours`,
  refused24h: (v: number) => `${v} changes refused in 24 hours`, nightChanges: (v: number) => `${v} changes between midnight and 5 am`,
  coupon: (v: string) => `code ${v}`, accountsOnDevice: (v: number) => `paid with by ${v} accounts on one device`,
};
export const evidence = (e: Record<string, unknown>): string =>
  Object.entries(e ?? {}).filter(([, v]) => v != null).map(([k, v]) => SAY[k] ? SAY[k](v as never) : `${k}: ${String(v)}`).join(' · ');

/** Decisions that fit a flag: a campaign or an order has no account behind it; suspending also needs the permission to change accounts. */
export const fits = (f: { subjectType: string; evidence: Record<string, unknown> }, act: string, perms: string[]): boolean =>
  ['dismiss', 'confirm'].includes(act) || (['user', 'creator'].includes(f.subjectType) || !!f.evidence?.authorId) && (act !== 'suspend' || perms.includes('users.write'));

/** [setting, label, how it is typed]. Money is kept in paise and typed in rupees; shares are kept 0–1 and typed in per cent. */
export type Unit = 'n' | 'rs' | 'pct';
export const LIMITS: [string, string, Unit][] = [
  ['scanEveryMin', 'Minutes between checks (5 or more)', 'n'], ['velocityOrdersPerHour', 'Paid orders in an hour by one person', 'n'], ['velocitySpend24h', 'Spent in 24 hours by one person (₹)', 'rs'],
  ['repeatRefunds30d', 'Refunds in 30 days to one person', 'n'], ['creatorRefundRatio', 'Share of a creator’s sales refunded (%)', 'pct'], ['creatorRefundMinSales', '… counted from this many sales', 'n'],
  ['spikeMultiplier', 'Earnings: times the usual day', 'n'], ['spikeMin24h', '… and at least (₹)', 'rs'], ['newAccountDays', 'New account: days', 'n'], ['newAccountEarnings', 'New account: earnings in 24 hours (₹)', 'rs'],
  ['fakeEngagementWindowH', 'Reactions: hours looked at', 'n'], ['fakeEngagementMinReactions', 'Reactions: at least', 'n'], ['fakeEngagementNewShare', 'Reactions: share from new accounts (%)', 'pct'],
  ['adClicksMin', 'Ad clicks: at least, in a day', 'n'], ['adClicksNewShare', 'Ad clicks: share from new accounts (%)', 'pct'], ['adClicksPerPerson', 'Ad clicks: campaigns one person clicks in a day', 'n'],
  ['bookingMissed30d', 'Bookings one person didn’t come to in 30 days', 'n'], ['bookingOff30d', 'Orders and lifts one person called off in 30 days', 'n'], ['bookingSameTime', 'Stores one person booked for the same time', 'n'],
  ['driverFarM', 'Delivery ended far away: from this many metres', 'n'], ['driverFar30d', '… this many times in 30 days', 'n'], ['driverOff30d', 'Lifts a driver called off after saying yes, in 30 days', 'n'],
  ['inviteOnePhone', 'Invited accounts on one phone', 'n'], ['signupOnePhone24h', 'Accounts made on one phone in 24 hours', 'n'], ['staffRefused24h', 'Changes refused to one staff member in 24 hours', 'n'], ['staffNightChanges', 'Changes by one staff member between midnight and 5 am', 'n'],
  ['couponAccounts', 'Coupons: accounts on one device that paid with the same code', 'n'], ['failedOrders24h', 'Payments of one person in 24 hours that didn’t go through', 'n'],
];
const K: Record<Unit, number> = { n: 1, rs: 100, pct: 0.01 };
export const shown = (v: number, u: Unit) => String(Number((v / K[u]).toFixed(2)));
export const kept = (v: string, u: Unit): number => u === 'pct' ? Number((Number(v) * K.pct).toFixed(4)) : Math.round(Number(v) * K[u]);
