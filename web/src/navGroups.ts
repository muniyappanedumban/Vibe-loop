// The menu in groups (owner 15 Dec, release 22 point 63): one long list of 20+ pages was hard to read. A page that isn't named here goes to the last group, so none is lost.
export const GROUPS: readonly (readonly [string, readonly string[]])[] = [
  ['', ['/', '/week', '/notifications']], ['Ads', ['/campaigns', '/create', '/ad-pictures', '/library', '/audiences', '/planner', '/ab-tests', '/compose']], ['Customers', ['/leads', '/forms']],
  ['Results', ['/analytics', '/website-check', '/ai', '/measure', '/installs']], ['Money', ['/billing', '/invoices']], ['Rules and help', ['/raji', '/trustcheck', '/policy', '/ad-library', '/learn', '/support']], ['Your business', ['/profile', '/team', '/settings']]];
export type Item = readonly [string, string];
export function grouped(items: readonly Item[]): [string, Item[]][] {
  const named = new Set(GROUPS.flatMap(([, ps]) => ps)), last = GROUPS.length - 1;
  return GROUPS.map(([name, ps], i): [string, Item[]] => [name, [...ps.flatMap(p => items.filter(x => x[0] === p)), ...(i === last ? items.filter(x => !named.has(x[0])) : [])]]).filter(([, xs]) => xs.length);
}
