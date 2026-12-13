// The latest real captures of the app in the Skyline design, each in its three looks (owner, 13 Dec). Clean screens only: no sample
// people, no made-up numbers. Files: /screens/app/<file>-<light|dark|glass>.jpg (+ .webp), made from the app's own screenshot set.
export const LOOKS = [['light', 'Light'], ['dark', 'Dark'], ['glass', 'Glass']] as const;
export type LookKey = typeof LOOKS[number][0];
export const SIDES = [['all', 'Everything'], ['glow', 'Glow'], ['hush', 'Hush'], ['ads', 'Adworks']] as const;
export type SideKey = typeof SIDES[number][0];
export type AppShot = { file: string; side: Exclude<SideKey, 'all'>; title: string; caption: string; to: string; tag: string; icon: string };

export const APP_SHOTS: AppShot[] = [
  { file: 'make', side: 'glow', title: 'Make', caption: 'A Drop, a Thought or a Today post, with Looks for the cover.', to: '/features/vibe-studio', tag: 'Create', icon: 'studio' },
  { file: 'search', side: 'glow', title: 'Search', caption: 'People, Drops, Hoods, messages and VibeMoji in one place.', to: '/features/glow', tag: 'Find', icon: 'glow' },
  { file: 'saved', side: 'glow', title: 'Saved', caption: 'Keep Drops in stacks you name yourself.', to: '/features/glow', tag: 'Stacks', icon: 'pin' },
  { file: 'earn', side: 'glow', title: 'Earn', caption: 'Every rupee and every fee shown, with Ads Manager one tap away.', to: '/creators', tag: 'Creators', icon: 'creator' },
  { file: 'notifications', side: 'glow', title: 'Notifications', caption: 'Quiet hours and filters for what reaches you.', to: '/features/wellbeing', tag: 'Quiet hours', icon: 'bell' },
  { file: 'language-region', side: 'glow', title: 'Language and region', caption: 'Made for India: your state sets regional features.', to: '/help', tag: 'India', icon: 'globe' },
  { file: 'start-a-hush', side: 'hush', title: 'Start a Hush', caption: 'Find people by their exact @ID, or pick friends for a group.', to: '/features/hush', tag: 'Private', icon: 'hush' },
  { file: 'hush-privacy', side: 'hush', title: 'Hush privacy', caption: 'Who can Whisper you, last seen, ghost hours and read receipts.', to: '/features/hush', tag: 'Your rules', icon: 'lock' },
  { file: 'hush-notifications', side: 'hush', title: 'Hush notifications', caption: 'Pause for 30 minutes or a day, and hide message previews.', to: '/features/hush', tag: 'Pause', icon: 'bell' },
  { file: 'star-box', side: 'hush', title: 'Star Box', caption: 'Long-press a message and star it to find it again.', to: '/features/hush', tag: 'Starred', icon: 'spark' },
  { file: 'ring-log', side: 'hush', title: 'Ring Log', caption: 'Voice and face calls, started from any one-to-one chat.', to: '/features/hush', tag: 'Calls', icon: 'phone' },
  { file: 'security', side: 'hush', title: 'Security', caption: 'Two-factor sign-in, your devices and account activity.', to: '/safety', tag: 'Safety', icon: 'shield' },
  { file: 'ads-create', side: 'ads', title: 'Create a campaign', caption: 'A sponsored post, an app install campaign or a lead form.', to: '/advertisers', tag: 'Adworks', icon: 'megaphone' },
  { file: 'ads-audiences', side: 'ads', title: 'Audiences', caption: 'Built only from what people chose: interests, region, language.', to: '/advertisers', tag: 'Targeting', icon: 'people' },
  { file: 'ads-policy', side: 'ads', title: 'Ad policy', caption: 'What is never allowed, and what is shown to adults only.', to: '/advertisers', tag: 'Rules', icon: 'flag' },
];
export const shotSrc = (file: string, look: LookKey) => `/screens/app/${file}-${look}.jpg`;
export const shotsFor = (side: SideKey) => (side === 'all' ? APP_SHOTS : APP_SHOTS.filter(s => s.side === side));
