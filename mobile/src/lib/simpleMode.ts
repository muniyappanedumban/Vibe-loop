// Simple LoopVib (owner 13 Dec 2026): an easy app for everyone. features.simpleMode is the admin's switch (OFF = today's app,
// unchanged); a person turns "More tools" on for themselves (settings.moreTools) and gets today's full app back. Nothing is removed:
// every route stays reachable. Pure: no React, no network. The hook is in simple.ts.
export const simpleOn = (features: any, settings: any): boolean => features?.simpleMode === true && settings?.moreTools !== true;

export type SimpleTab = { key: string; label: string; route: string; icon: string; centre?: boolean };
/** Glow: five tabs. Search is the Explore screen, Videos the Motion screen, + the composer. */
export const SIMPLE_GLOW: SimpleTab[] = [
  { key: 'home', label: 'Home', route: 'Home', icon: 'home' },
  { key: 'search', label: 'Search', route: 'Explore', icon: 'search' },
  { key: 'create', label: 'New', route: 'Create', icon: 'plus', centre: true },
  { key: 'videos', label: 'Videos', route: 'Motion', icon: 'play' },
  { key: 'profile', label: 'Profile', route: 'Profile', icon: 'user' },
];
/** Hush: four tabs. Groups and Hoods stay in the chat list and its filters; nothing is lost. */
export const SIMPLE_HUSH: SimpleTab[] = [
  { key: 'chats', label: 'Chats', route: 'Chats', icon: 'chats' },
  { key: 'updates', label: 'Updates', route: 'Vibes', icon: 'vibes' },      // Moods, then Channels (vibeloop3). Alerts are under the bell in the header.
  { key: 'calls', label: 'Calls', route: 'CallLog', icon: 'phone' },
  { key: 'you', label: 'Me', route: 'ChatMe', icon: 'me' },
];
/** The tab for a route, or the first one, so the bar always has a tab selected. */
export const simpleTabFor = (tabs: SimpleTab[], route: string | null | undefined): SimpleTab => tabs.find(t => t.route === route) ?? tabs[0];
/** What the + opens, in this order. */
export const SIMPLE_CREATE = ['Post', 'Story', 'Video', 'Live'] as const;
/** The floating chat button is one door too many in Simple: the header switch is the one way between Glow and Hush. */
export const showFloatingChat = (features: any, settings: any, chatModule: boolean): boolean => chatModule && features?.chatBubble !== false && !simpleOn(features, settings);
