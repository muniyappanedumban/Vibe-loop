// appLayoutV2 (owner order, 8 Dec): Hush has five bottom tabs, like WhatsApp: Chats, Updates, Calls, Communities, You.
// Nothing is removed: each tab opens an existing screen; the extras stay one tap deeper. Pure: no React, no network.
// Shown only while features.appLayoutV2 is ON (default OFF). The classic Hush list stays when it is OFF.
export type HushTab = { key: 'chats' | 'updates' | 'calls' | 'communities' | 'you'; label: string; route: string };

export const HUSH_TABS: HushTab[] = [
  { key: 'chats', label: 'Chats', route: 'Chats' },            // the modern chat list (ChatListV2) first
  { key: 'updates', label: 'Updates', route: 'Notifications' },   // alerts, requests and what changed
  { key: 'calls', label: 'Calls', route: 'CallLog' },           // the call history
  { key: 'communities', label: 'Communities', route: 'Towns' }, // Hoods and groups
  { key: 'you', label: 'You', route: 'ChatMe' },                 // profile, settings and the extras
];

/** The tab for a route, or the first tab when the route isn't one of them (so the bar always has a place). */
export const tabFor = (route: string | null | undefined): HushTab => HUSH_TABS.find(t => t.route === route) ?? HUSH_TABS[0];
