// The ways to earn with one account (package page "Earn with LoopVib"): only those whose own switch is on, each to the page that is already there.
export type Way = { id: 'store' | 'driver' | 'lift' | 'helper' | 'creator'; route: string; icon: 'shop' | 'send' | 'pin' | 'home' | 'spark'; needs: string[] };
export const WAYS: Way[] = [
  { id: 'store', route: 'ShopStores', icon: 'shop', needs: ['shop'] },
  { id: 'driver', route: 'DriverWork', icon: 'send', needs: ['shop', 'shopDrivers'] },
  { id: 'lift', route: 'LiftWork', icon: 'pin', needs: ['lift'] },
  { id: 'helper', route: 'HomeServices', icon: 'home', needs: ['shop', 'shopHome'] },
  { id: 'creator', route: 'Earnings', icon: 'spark', needs: ['money', 'earn'] },
];
/** sectionOn is the page's own rule (lib/sectionSwitches); here: a way with a part that is off is not offered. */
export const waysFor = (features: Record<string, unknown> | undefined, sectionOn: (route: string) => boolean, not: Way['id'][] = []): Way[] =>
  WAYS.filter(w => !not.includes(w.id) && w.needs.every(k => features?.[k] === true) && sectionOn(w.route));
