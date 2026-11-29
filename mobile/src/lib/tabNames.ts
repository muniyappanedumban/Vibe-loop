export const aliasOf = (map: Record<string, string> | undefined, k: string): string => (map && Object.prototype.hasOwnProperty.call(map, k) ? map[k] : k);
const HOME: Record<string, string> = { Today: 'Home', Inbox: 'Chats' };
/** The V2 home tabs count as Home / Chats for things that show only there (announcements, full-screen promos). */
export const canonicalTab = (k: string | null): string | null => (k === null ? null : aliasOf(HOME, k));
