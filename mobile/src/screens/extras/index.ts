// Registry of add-on batches 2–9: screens are spread into the stack; entries show up in Glow Extras / Hush Extras.
import * as B2 from './B2'; import * as B3 from './B3'; import * as B4 from './B4'; import * as B5 from './B5';
import * as B6 from './B6'; import * as B7 from './B7'; import * as B8 from './B8'; import * as B9 from './B9';
import * as B10 from './B10'; import * as B11 from './B11'; import * as B12 from './B12'; import * as B13 from './B13';
import * as B14 from './B14'; import * as B15 from './B15'; import * as B16 from './B16'; import * as B17 from './B17';
import type { AddonEntry } from './B2';
const ALL = [B2, B3, B4, B5, B6, B7, B8, B9, B10, B11, B12, B13, B14, B15, B16, B17];
import { GetStarted } from '../GetStarted';
import { Consents } from '../Consents';
import { MemeMaker } from '../MemeMaker';
import { StudioHub } from '../StudioHub';
import { PosterMaker } from '../PosterMaker';
// GetStarted (Onboarding v2, VibeReach U1) rides on this registry so it needs no App.tsx change.
export const ADDON_SCREENS = Object.assign({}, ...ALL.map(b => b.SCREENS), { GetStarted, MemeMaker, StudioHub, PosterMaker, Consents });
export const ADDON_ENTRIES: AddonEntry[] = ALL.flatMap(b => b.ENTRIES);

// #137: add / change phone (own line so it doesn't collide with other registry edits)
import { AddPhone } from '../AddPhone';
Object.assign(ADDON_SCREENS, { AddPhone });

// device sign-in (Security → Sign in another device; notices route to DeviceApprovals)
import { DeviceCode, DeviceApprovals } from '../DeviceSignIn';
Object.assign(ADDON_SCREENS, { DeviceCode, DeviceApprovals });

// Stream preferences (feed/search/interests spec, app side)
import { FeedPrefs } from '../FeedPrefs';
Object.assign(ADDON_SCREENS, { FeedPrefs });

// Store: files you bought (#259)
import { Purchases } from '../Money2';
Object.assign(ADDON_SCREENS, { Purchases });
// Hush group info (HGV2-08)
import { GroupInfo } from '../../chat/screens/GroupInfo';
Object.assign(ADDON_SCREENS, { GroupInfo });

// Gatecode QR join (HGV2-10)
import { QrJoin } from '../../chat/screens/QrJoin';
Object.assign(ADDON_SCREENS, { QrJoin });

// CAT10K M099 creator safety (vibeloop4)
import { CreatorSafety } from '../CreatorSafety';
Object.assign(ADDON_SCREENS, { CreatorSafety });
ADDON_ENTRIES.push({ route: 'CreatorSafety', title: 'Creator safety', sub: 'Mentions, slow mode, word filter, safety digest', icon: 'user', module: 'glow' } as any);
import { Diagnostics } from '../Diagnostics';
Object.assign(ADDON_SCREENS, { Diagnostics });
ADDON_ENTRIES.push({ route: 'Diagnostics', title: 'Recovery & diagnostics', sub: 'Crash reports, last sync, troubleshooting', icon: 'user', module: 'glow' } as any);
import { HoodDiscover } from '../../chat/screens/HoodDiscover';
Object.assign(ADDON_SCREENS, { HoodDiscover });
ADDON_ENTRIES.push({ route: 'HoodDiscover', title: 'Find Hoods', sub: 'Communities by topic and language, saved Hoods', icon: 'user', module: 'hush' } as any);
import { MediaPrefs } from '../MediaPrefs';
Object.assign(ADDON_SCREENS, { MediaPrefs });
ADDON_ENTRIES.push({ route: 'MediaPrefs', title: 'Media & preferences', sub: 'Autoplay, export preferences, reset notifications', icon: 'user', module: 'glow' } as any);
import { IdeaBoard } from '../IdeaBoard';
Object.assign(ADDON_SCREENS, { IdeaBoard });
ADDON_ENTRIES.push({ route: 'IdeaBoard', title: 'Ideas', sub: 'Suggest features and vote', icon: 'spark', module: 'glow' } as any);
import { Balance } from '../Balance';
Object.assign(ADDON_SCREENS, { Balance });
ADDON_ENTRIES.push({ route: 'Balance', title: 'Balance', sub: 'Focus streak, weekly balance, mindful pause', icon: 'spark', module: 'glow' } as any);
import { Flashcards } from '../Flashcards';
Object.assign(ADDON_SCREENS, { Flashcards });
ADDON_ENTRIES.push({ route: 'Flashcards', title: 'Flashcards', sub: 'Spaced revision with a daily reminder', icon: 'spark', module: 'glow' } as any);
import { QuickNotes } from '../QuickNotes';
Object.assign(ADDON_SCREENS, { QuickNotes });
ADDON_ENTRIES.push({ route: 'QuickNotes', title: 'Quick notes', sub: 'Private notes with reminders', icon: 'spark', module: 'glow' } as any);
