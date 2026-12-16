// The rules of lazyPage.tsx without anything drawn, so they are tested in node.
export const pause = 30000;
/** 'Trips', 'default' or 'adsScreens.AdsMore' out of a fetched file. */
export const pick = (m: any, name: string): any => name.split('.').reduce((o, k) => o?.[k], m) ?? null;
/** Fetch the other pages quietly? Not while offline, not with data saver on, not on a slow connection. Browsers that don't say are taken as good. */
export const calm = (nav: any): boolean => nav?.onLine !== false && !nav?.connection?.saveData && ['4g', undefined].includes(nav?.connection?.effectiveType);
