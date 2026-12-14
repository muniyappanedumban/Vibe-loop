// The latest real captures of the app in the Skyline design, each in its three looks (owner, 13 Dec). Clean screens only: no sample
// people, no made-up numbers. Files: /screens/app/<file>-<light|dark|glass>.jpg (+ .webp), made from the app's own screenshot set.
export const LOOKS = [['light', 'Light'], ['dark', 'Dark'], ['glass', 'Glass']] as const;
export type LookKey = typeof LOOKS[number][0];
export const SIDES = [['all', 'Everything'], ['glow', 'Glow'], ['hush', 'Hush'], ['ads', 'Ads Manager']] as const;
export type SideKey = typeof SIDES[number][0];
export type AppShot = { file: string; side: Exclude<SideKey, 'all'>; title: string; caption: string; to: string; tag: string; icon: string };

export const APP_SHOTS: AppShot[] = [
  { file: 'make', side: 'glow', title: 'New post', caption: 'Take a photo or pick one from the gallery, add a caption and share.', to: '/features/vibe-studio', tag: 'Create', icon: 'studio' },
  { file: 'search', side: 'glow', title: 'Search', caption: 'People, posts, local groups, messages and VibeMoji in one place.', to: '/features/glow', tag: 'Find', icon: 'glow' },
  { file: 'saved', side: 'glow', title: 'Saved', caption: 'Keep posts in stacks you name yourself.', to: '/features/glow', tag: 'Stacks', icon: 'pin' },
  { file: 'earn', side: 'glow', title: 'Earn', caption: 'Every rupee and every fee shown, with Ads Manager one tap away.', to: '/creators', tag: 'Creators', icon: 'creator' },
  { file: 'notifications', side: 'glow', title: 'Notifications', caption: 'Quiet hours and filters for what reaches you.', to: '/features/wellbeing', tag: 'Quiet hours', icon: 'bell' },
  { file: 'language-region', side: 'glow', title: 'Language and region', caption: 'Made for India: your state sets regional features.', to: '/help', tag: 'India', icon: 'globe' },
  { file: 'raji', side: 'glow', title: 'RAJI', caption: 'Ask by typing or speaking. Coming step by step.', to: '/features/raji', tag: 'Assistant', icon: 'spark' },
  { file: 'raji-settings', side: 'glow', title: 'RAJI settings', caption: 'Choose what RAJI may do, and see what it remembers.', to: '/features/raji', tag: 'You decide', icon: 'shield' },
  { file: 'my-day', side: 'glow', title: 'My Day', caption: 'Walks, food, habits and reminders. Kept on your phone. Coming step by step.', to: '/features/my-day', tag: 'Everyday', icon: 'wellbeing' },
  { file: 'my-day-habits', side: 'glow', title: 'Habit check', caption: 'Five short questions and your own habits. Only you see them.', to: '/features/my-day', tag: 'Habits', icon: 'check' },
  { file: 'start-a-hush', side: 'hush', title: 'New chat', caption: 'Find a person by name or exact @ID, or start a new group.', to: '/features/hush', tag: 'Private', icon: 'hush' },
  { file: 'hush-privacy', side: 'hush', title: 'Hush privacy', caption: 'Who can message you, last seen, ghost hours and read receipts.', to: '/features/hush', tag: 'Your rules', icon: 'lock' },
  { file: 'hush-notifications', side: 'hush', title: 'Hush notifications', caption: 'Pause for 30 minutes or a day, and hide message previews.', to: '/features/hush', tag: 'Pause', icon: 'bell' },
  { file: 'ring-log', side: 'hush', title: 'Calls', caption: 'Voice and face calls, started from any one-to-one chat.', to: '/features/hush', tag: 'Calls', icon: 'phone' },
  { file: 'security', side: 'hush', title: 'Security', caption: 'Two-factor sign-in, your devices and account activity.', to: '/safety', tag: 'Safety', icon: 'shield' },
  { file: 'ads-create', side: 'ads', title: 'Create a campaign', caption: 'A sponsored post, an app install campaign or a lead form.', to: '/advertisers', tag: 'Ads Manager', icon: 'megaphone' },
  { file: 'ads-audiences', side: 'ads', title: 'Audiences', caption: 'Built only from what people chose: interests, region, language.', to: '/advertisers', tag: 'Targeting', icon: 'people' },
  { file: 'ads-policy', side: 'ads', title: 'Ad policy', caption: 'What is never allowed, and what is shown to adults only.', to: '/advertisers', tag: 'Rules', icon: 'flag' },
];
export const shotSrc = (file: string, look: LookKey) => `/screens/app/${file}-${look}.jpg`;
export const shotsFor = (side: SideKey) => (side === 'all' ? APP_SHOTS : APP_SHOTS.filter(s => s.side === side));
