// Vibe Reach §03: which pages a workspace role can use, by the permission the server asks for (backend/app/biz_access.py).
// `can` comes with the business account; an older server doesn't send it, and then every page shows as before.
const NEED: Record<string, string[]> = {   // any one of them is enough
  campaigns: ['campaigns.read'], create: ['campaigns.write'], library: ['creatives.read'], audiences: ['campaigns.read'], leads: ['leads.read'],
  analytics: ['reports.read'], installs: ['reports.read'], measure: ['reports.read'], 'ab-tests': ['reports.read'],
  billing: ['billing.read'], invoices: ['billing.read'], policy: ['creatives.read'],
};
const WRITE = /^\/campaigns\/(new|[^/]+\/(edit|duplicate))$/;
export const mayOpen = (can: readonly string[] | undefined, path: string): boolean => {
  if (!can) return true;
  if (WRITE.test(path)) return can.includes('campaigns.write');
  const need = NEED[path.split('/')[1] ?? '']; return !need || need.some(p => can.includes(p));
};
