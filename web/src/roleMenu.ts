// Vibe Reach §03: which pages a workspace role can use, by the permission the server asks for (backend/app/biz_access.py).
// `can` comes with the business account; an older server doesn't send it, and then every page shows as before.
const NEED: Record<string, string[]> = {   // any one of them is enough
  campaigns: ['campaigns.read'], create: ['campaigns.write'], library: ['creatives.read'], audiences: ['campaigns.read'], planner: ['campaigns.read'], leads: ['leads.read'],
  analytics: ['reports.read'], installs: ['reports.read'], measure: ['reports.read'], 'ab-tests': ['reports.read'],
  notifications: ['campaigns.read'], billing: ['billing.read'], invoices: ['billing.read'], policy: ['creatives.read'],
};
const WRITE = /^\/(easy|offer|festivals|ad-pictures|campaigns\/(new|[^/]+\/(edit|duplicate)))$/;
export const mayOpen = (can: readonly string[] | undefined, path: string): boolean => {
  if (!can) return true;
  if (WRITE.test(path)) return can.includes('campaigns.write');
  const need = NEED[path.split('/')[1] ?? '']; return !need || need.some(p => can.includes(p));
};

// vibeloop7's admin-switch audit: released Ads Manager pages with their own switch. ON unless the server says exactly false (so an older
// server without the key keeps every page); the server refuses the audiences and library calls too while off.
export const PAGE_KEYS: Record<string, string> = { '/create': 'adworks.newCampaigns', '/compose': 'adworks.compose', '/audiences': 'adworks.audiences', '/installs': 'adworks.installs',
  '/library': 'adworks.creativeLibrary', '/team': 'adworks.team', '/leads': 'adworks.leadsInbox' };
export const pageOn = (f: Record<string, unknown> | null | undefined, key: string) => f?.[key] !== false;
