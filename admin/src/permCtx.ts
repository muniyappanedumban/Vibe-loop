import { createContext } from 'react';
/** What the signed-in member of staff may do, read once by the frame around every page (GET /admin/me/permissions). */
export type MyPerms = { role: string; perms: string[]; granular: boolean; closed?: string[]; /** helpers of the admin itself that are on for this person */ tools?: { savedFilters?: boolean; bulk?: boolean } };
export const PermCtx = createContext<MyPerms | null>(null);
