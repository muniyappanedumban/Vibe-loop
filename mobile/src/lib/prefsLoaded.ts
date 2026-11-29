import { same, scope, type Scope } from './accountScope';
/** Whose preferences are in useSocial, as the server has them. Before that the store holds defaults (or what this phone saved some day): changing or sending
 *  those would overwrite what the person has set, a private account among it. No imports but the scope. */
let of: Scope | null = null;
export const prefsLoaded = (): boolean => of !== null && of.account !== null && same(of);
export const markPrefsLoaded = (s: Scope = scope()): void => { of = s; };
