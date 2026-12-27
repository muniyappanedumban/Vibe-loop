// Finance Centre additions (pages/FinanceHome.tsx): the money pages, grouped, and the shapes of the two statements. Pure, so it can be tested.
/** [admin page key, name, group]. Each key is a page in App.tsx's list; a test checks they all exist. */
export const MONEY_PAGES: [string, string, string][] = [
  ['myupi', 'Payments', 'Payments'], ['burnrate', 'Burn Rate', 'Payments'], ['txmon', 'Payment monitor', 'Payments'], ['paymethods', 'Ways to pay', 'Payments'], ['money', 'Money switches', 'Payments'], ['recon', 'Match payments', 'Payments'], ['cashflow', 'Cashflow', 'Payments'],
  ['refunds', 'Refunds', 'Refunds and disputes'], ['disputes', 'Disputes', 'Refunds and disputes'],
  ['taxdesk', 'GST & invoices', 'Tax and books'], ['earn', 'Earn & Books', 'Tax and books'], ['costs', 'What LoopVib costs', 'Tax and books'],
  ['payouts', 'Payouts', 'Creators'], ['kyc', 'Payout identity checks (KYC)', 'Creators'], ['monetization', 'Earning eligibility', 'Creators'], ['creatorincome', 'Creators’ income', 'Creators'], ['brandbooks', 'Books of our brands', 'Tax and books'],
  ['subsdesk', 'Subscriptions', 'Plans and prices'], ['workpricing', 'All prices (price book)', 'Plans and prices'], ['coupons', 'Coupon codes', 'Plans and prices'], ['compare', 'Price Comparison', 'Plans and prices'], ['accessdesk', 'Access & Credits', 'Plans and prices'],
  ['adsdesk', 'Ads Desk', 'Ads'], ['adspricing', 'Ad prices and rates', 'Ads'], ['promocentre', 'Promotion Centre', 'Ads'],
  ['approvals', 'Approvals', 'Approvals'], ['settingsapprovals', 'Settings Approvals', 'Approvals'],
];
type Line = { account: string; label: string; amount: number };
export type Statements = { pnl: { income: Line[]; costs: Line[]; totalGivenBack?: number; totalIncome: number; totalCosts: number; profit: number }; bs: { assets: Line[]; liabilities: Line[]; profitKept: number; totalAssets: number; totalLiabilities: number; balanced: boolean } };
export const rupees = (p: number) => `${p < 0 ? '−' : ''}₹${(Math.abs(p) / 100).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
/** Today in India as YYYY-MM-DD. */
export const todayIST = (now = Date.now()) => new Date(now + 330 * 60_000).toISOString().slice(0, 10);
