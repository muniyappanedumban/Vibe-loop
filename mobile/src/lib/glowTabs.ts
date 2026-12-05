// R171 (features.glowProfileTabs): Saved and Liked are owner-only tabs.
export type Face = 'account' | 'public';
export const OWNER_TABS = ['saved', 'liked'] as const;
/** Which extra tabs show: only on my own profile, only on the account face, only with the switch on. */
export const extraTabs = (on: boolean, face: Face, own: boolean) => (on && own && face === 'account' ? [...OWNER_TABS] : []);
