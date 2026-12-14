// appLayoutV2 (owner order, 8 Dec; R179): the Glow bottom bar is Home / Videos / Create / Messages / Library-Profile.
// Each tab opens an existing screen: Videos is the Flicks screen (Motion), Messages is the Hush chat list, and
// Library-Profile is Profile. Explore is not removed: it stays one tap away from Home (search), so nothing is lost.
// Pure: no React, no network. Shown only while features.appLayoutV2 is ON (default OFF); the classic bar stays otherwise.
export type GlowTab = { key: 'home' | 'videos' | 'create' | 'messages' | 'library'; label: string; route: string; space: 'social' | 'chat' };

export const GLOW_TABS: GlowTab[] = [
  { key: 'home', label: 'Home', route: 'Home', space: 'social' },
  { key: 'videos', label: 'Videos', route: 'Motion', space: 'social' },        // Flicks
  { key: 'create', label: 'Create', route: 'Create', space: 'social' },       // the composer
  { key: 'messages', label: 'Messages', route: 'Chats', space: 'chat' },      // the Hush chat list (its own tab space)
  { key: 'library', label: 'Library', route: 'Profile', space: 'social' },    // saved, downloads and settings live here
];

/** The tab for a route, or Home when the route isn't one of them (so the bar always has a tab selected). */
export const glowTabFor = (route: string | null | undefined): GlowTab => GLOW_TABS.find(t => t.route === route) ?? GLOW_TABS[0];
