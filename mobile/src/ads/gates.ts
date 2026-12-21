// Ads Manager app (R176): which read screens a person may open, the same rules as the website.
// Role: web/src/roleMenu.ts mayOpen (the permission the server asks for, from `can` on /business/account; no `can` = an older
// server, every page shows). Page switch: the website's own flags read from /app-config (learnModel, measureModel, aiModel):
// a page with a flag shows only while that flag is exactly true. Pure: no network, no React.

const NEED: Record<string, string[]> = {   // any one of them is enough (web/src/roleMenu.ts)
  campaigns: ['campaigns.read'], create: ['campaigns.write'], library: ['creatives.read'], audiences: ['campaigns.read'], leads: ['leads.read'],
  analytics: ['reports.read'], installs: ['reports.read'], measure: ['reports.read'], 'ab-tests': ['reports.read'],
  billing: ['billing.read'], invoices: ['billing.read'], policy: ['creatives.read'],
};
NEED.notifications = ['campaigns.read'];      // the app's own page: the server asks campaigns.read for /business/notifications (biz_access)
const WRITE = /^\/campaigns\/(new|[^/]+\/(edit|duplicate))$/;

export const mayOpen = (can: readonly string[] | undefined, path: string): boolean => {
  if (!can) return true;
  if (WRITE.test(path)) return can.includes('campaigns.write');
  const need = NEED[path.split('/')[1] ?? '']; return !need || need.some(p => can.includes(p));
};

/** The page's own switch on the website, where it has one (others show whenever the role allows). */
export const PAGE_FLAG: Record<string, string> = { learn: 'adworks.learn', 'ad-library': 'adworks.adLibrary', ai: 'adworks.ai', measure: 'adworks.measure' };

export const pageOn = (features: Record<string, unknown> | null | undefined, page: string): boolean => {
  const f = PAGE_FLAG[page]; return !f || features?.[f] === true;
};

/** The read screens of the app's More tab, in the website's order; each shows only while both the switch and the role allow it. */
export const READ_PAGES = [
  { page: 'library', path: '/library', title: 'Creatives' },
  { page: 'leads', path: '/leads', title: 'Leads' },
  { page: 'analytics', path: '/analytics', title: 'Reports' },
  { page: 'billing', path: '/billing', title: 'Billing summary' },
  { page: 'invoices', path: '/invoices', title: 'Invoices' },
  { page: 'ad-library', path: '/ad-library', title: 'Ad library' },
  { page: 'ai', path: '/ai', title: 'RAJI insights' },
  { page: 'learn', path: '/learn', title: 'Learn' },
  { page: 'notifications', path: '/notifications', title: 'Notifications' },
] as const;

export const shownPages = (features: Record<string, unknown> | null | undefined, can: readonly string[] | undefined) =>
  READ_PAGES.filter(p => pageOn(features, p.page) && mayOpen(can, p.path));
