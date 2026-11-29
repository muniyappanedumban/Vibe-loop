export const aliasOf = (map: Record<string, string> | undefined, k: string): string => (map && Object.prototype.hasOwnProperty.call(map, k) ? map[k] : k);
const HOME: Record<string, string> = { Today: 'Home', Inbox: 'Chats', VaultTab: 'HushVault' };
/** For checks by screen name: the V2 home tabs count as Home / Chats (announcements, full-screen promos show there), and the vault
 *  tab counts as HushVault, the same screen, so nothing may cover it. */
export const canonicalTab = (k: string | null): string | null => (k === null ? null : aliasOf(HOME, k));
/** A tab of this set by its own name. `set[name]` alone is also true for 'constructor'. */
export const isTab = (set: Record<string, unknown>, name: unknown): boolean => typeof name === 'string' && Object.prototype.hasOwnProperty.call(set, name);
