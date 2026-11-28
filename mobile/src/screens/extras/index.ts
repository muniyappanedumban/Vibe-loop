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

// Jobs (EM-17-101..106) — screens for the hiring module
import { Jobs, JobDetail, MyApplications, MyMeetings } from '../Jobs';
Object.assign(ADDON_SCREENS, { Jobs, JobDetail, MyApplications, MyMeetings });
ADDON_ENTRIES.push({ route: 'Jobs', title: 'Jobs', sub: 'Find work from verified employers', icon: 'user', module: 'glow', flag: 'glow.jobs' });

// Vibe Work professional section (dendo-01; EM-17-098/099/100/105/107, EM-11-012/017, EM-15-004/005/017, EM-21-013)
import * as PRO from '../pro/Pro';
Object.assign(ADDON_SCREENS, { ProHome: PRO.ProHome, ProProfile: PRO.ProProfile, ProVerify: PRO.ProVerify, BusinessRegister: PRO.BusinessRegister,
  EmployerJobs: PRO.EmployerJobs, PostJob: PRO.PostJob, Applicants: PRO.Applicants, LocalJobs: PRO.LocalJobs, Companies: PRO.Companies,
  CompanyPage: PRO.CompanyPage, CompanyEnquiry: PRO.CompanyEnquiry, OrgEnquiries: PRO.OrgEnquiries, ProServices: PRO.ProServices, BookService: PRO.BookService });
ADDON_ENTRIES.push({ route: 'ProHome', title: 'Vibe Work', sub: 'Professional profile, jobs, companies, meetings', icon: 'user', module: 'glow', flag: 'glow.jobs' });
// Local Business Buzz (SOC-125, API vibeloop4 routes_business_buzz.py)
import { LocalBuzz, OrgUpdates } from '../BusinessBuzz';
Object.assign(ADDON_SCREENS, { LocalBuzz, OrgUpdates });
ADDON_ENTRIES.push({ route: 'LocalBuzz', title: 'Local business', sub: 'News, offers and events from verified businesses near you', icon: 'shop', module: 'glow', flag: 'glow.businessBuzz' });
// Gatecode QR join (HGV2-10)
import { QrJoin } from '../../chat/screens/QrJoin';
Object.assign(ADDON_SCREENS, { QrJoin });
