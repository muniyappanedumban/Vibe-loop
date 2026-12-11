// R172 Friends & Connections (features.connectionsCenter, strict OFF): the screen's tabs. Pure, tested.
export const connectionsOn = (features: unknown) => (features as Record<string, unknown>)?.connectionsCenter === true;
export type Tab = 'requests' | 'sent' | 'followers' | 'following' | 'contacts' | 'nearby' | 'invite' | 'blocked';
/** count: the key in GET /me/connections shown on the tab. Contacts and Nearby show only while their own switches are on. */
export const TABS: { key: Tab; label: string; count?: string }[] = [
  { key: 'requests', label: 'Requests', count: 'requests' }, { key: 'sent', label: 'Sent', count: 'sent' },
  { key: 'followers', label: 'Followers', count: 'followers' }, { key: 'following', label: 'Following', count: 'following' },
  { key: 'contacts', label: 'Contacts' }, { key: 'nearby', label: 'Nearby' }, { key: 'invite', label: 'Invite' }, { key: 'blocked', label: 'Blocked', count: 'blocked' },
];
