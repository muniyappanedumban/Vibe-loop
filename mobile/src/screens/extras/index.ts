// Registry of add-on batches 2–9: screens are spread into the stack; entries show up in Glow Extras / Hush Extras.
import * as B2 from './B2'; import * as B3 from './B3'; import * as B4 from './B4'; import * as B5 from './B5';
import * as B6 from './B6'; import * as B7 from './B7'; import * as B8 from './B8'; import * as B9 from './B9';
import * as B10 from './B10'; import * as B11 from './B11'; import * as B12 from './B12'; import * as B13 from './B13';
import * as B14 from './B14'; import * as B15 from './B15'; import * as B16 from './B16'; import * as B17 from './B17';
import { ENTRIES, type AddonEntry } from './entries';
import { GetStarted } from '../GetStarted';
import { Consents } from '../Consents';
import { MemeMaker } from '../MemeMaker';
import { LoopBattles } from '../LoopBattles';
import { StudioHub } from '../StudioHub';
import { PosterMaker } from '../PosterMaker';
import { FestivalPlanner, OfferMaker } from '../../ads/bizTools';
import { MakerLink } from '../MakerLink';
// GetStarted (Onboarding v2, VibeReach U1) rides on this registry so it needs no App.tsx change.
export const ADDON_SCREENS: Record<string, React.ComponentType<any>> = {};
Object.assign(ADDON_SCREENS, { GetStarted, LoopBattles, MemeMaker, StudioHub, PosterMaker, FestivalPlanner, OfferMaker, MakerLink, Consents });
// The pages of batches 2-17, by name: the website fetches a batch when one of its pages is opened (scripts/babel-lazy-pages.js).
Object.assign(ADDON_SCREENS, {
  VibeMeter: B2.VibeMeter, StreakGarden: B2.StreakGarden, MicroChallenges: B2.MicroChallenges, MicroChallenge: B2.MicroChallenge, SpotlightWall: B2.SpotlightWall, HotTakeDuels: B2.HotTakeDuels, HotTakeDuel: B2.HotTakeDuel, GratitudeJar: B2.GratitudeJar,
  LocalPulse: B3.LocalPulse, SkillSwapBoard: B3.SkillSwapBoard, AskBox: B3.AskBox, MemoryLane: B3.MemoryLane, GoalLadder: B3.GoalLadder, WishShelf: B3.WishShelf,
  PhotoPrompt: B4.PhotoPrompt, MentorMatch: B4.MentorMatch, MentorNotes: B4.MentorNotes, HiddenGems: B4.HiddenGems, RecipeBox: B4.RecipeBox, RecipeDetail: B4.RecipeDetail, BookNook: B4.BookNook, MeetupBoard: B4.MeetupBoard,
  CollabCanvas: B5.CollabCanvas, OfficeHours: B5.OfficeHours, FanMissions: B5.FanMissions, MoodboardPins: B5.MoodboardPins, TimeLockPolls: B5.TimeLockPolls, ThankYouStories: B5.ThankYouStories,
  CheckInCircle: B6.CheckInCircle, PlanBoard: B6.PlanBoard, BirthdayBuddy: B6.BirthdayBuddy, RideRota: B6.RideRota, DecisionDice: B6.DecisionDice, GiftPool: B6.GiftPool,
  ChoreRotation: B7.ChoreRotation, WatchQueue: B7.WatchQueue, SecretSanta: B7.SecretSanta, LendLog: B7.LendLog, HabitBuddies: B7.HabitBuddies, TripPlanner: B7.TripPlanner,
  EmergencyCard: B8.EmergencyCard, RemindThem: B8.RemindThem, MeetingNotes: B8.MeetingNotes, MemoryJar: B8.MemoryJar, KindnessStreak: B8.KindnessStreak, QuietReply: B8.QuietReply,
  ConfessionBox: B9.ConfessionBox, TimeZoneBoard: B9.TimeZoneBoard, ReadLaterShelf: B9.ReadLaterShelf, StudySprint: B9.StudySprint, SharedBudget: B9.SharedBudget, VoteToPin: B9.VoteToPin,
  SunriseNotes: B10.SunriseNotes, RemixRelays: B10.RemixRelays, RemixRelayChain: B10.RemixRelayChain, NeighbourNod: B10.NeighbourNod, CreatorPollsBoard: B10.CreatorPollsBoard, CreatorPollsOf: B10.CreatorPollsOf, ComplimentCards: B10.ComplimentCards, ComplimentShelf: B10.ComplimentShelf, EventCountdowns: B10.EventCountdowns,
  PlaylistPins: B11.PlaylistPins, TwoTruthsGame: B11.TwoTruthsGame, TwoTruthsRound: B11.TwoTruthsRound, BucketBoard: B11.BucketBoard, BucketBoardPerson: B11.BucketBoardPerson, ThrowbackThursday: B11.ThrowbackThursday, VibeSwap: B11.VibeSwap, ShoutoutSwap: B11.ShoutoutSwap,
  FitCheck: B12.FitCheck, FitCheckPost: B12.FitCheckPost, StudyNotesExchange: B12.StudyNotesExchange, StudyNoteView: B12.StudyNoteView, PetCorner: B12.PetCorner, PetCornerPet: B12.PetCornerPet, LocalDealsBoard: B12.LocalDealsBoard, DailyDoodlePrompt: B12.DailyDoodlePrompt, CreatorMilestones: B12.CreatorMilestones, CreatorMilestone: B12.CreatorMilestone,
  CuriousCorner: B13.CuriousCorner, CuriousQuestion: B13.CuriousQuestion, WanderLists: B13.WanderLists, WanderList: B13.WanderList, WanderListEdit: B13.WanderListEdit, TongueSwap: B13.TongueSwap, LendAHand: B13.LendAHand, LendAHandNeed: B13.LendAHandNeed,
  HushNightOwl: B14.HushNightOwl, HushGroupRoles: B14.HushGroupRoles, HushShopList: B14.HushShopList, HushDeadlinePolls: B14.HushDeadlinePolls, HushVoiceNoteNotes: B14.HushVoiceNoteNotes, HushChatStreak: B14.HushChatStreak,
  ExpenseCards: B15.ExpenseCards, HouseRules: B15.HouseRules, PlaceNoteDrop: B15.PlaceNoteDrop, CountdownTogether: B15.CountdownTogether, WakeUpBuddy: B15.WakeUpBuddy, GratitudeRound: B15.GratitudeRound,
  RecipeSwap: B16.RecipeSwap, WorkoutPair: B16.WorkoutPair, PackingKits: B16.PackingKits, MoodWeather: B16.MoodWeather, NightQuestion: B16.NightQuestion, LostFoundBoard: B16.LostFoundBoard,
  SilentCheck: B17.SilentCheck, SharedNotesPad: B17.SharedNotesPad, GroupAnniversary: B17.GroupAnniversary, PollOfPlans: B17.PollOfPlans,
});
export const ADDON_ENTRIES: AddonEntry[] = [...ENTRIES];

// #137: add / change phone (own line so it doesn't collide with other registry edits)
import { AddPhone } from '../AddPhone';
Object.assign(ADDON_SCREENS, { AddPhone });
import { PhoneAccounts } from '../PhoneAccounts';
Object.assign(ADDON_SCREENS, { PhoneAccounts });

// device sign-in (Security → Sign in another device; notices route to DeviceApprovals)
import { DeviceCode, DeviceApprovals } from '../DeviceSignIn';
Object.assign(ADDON_SCREENS, { DeviceCode, DeviceApprovals });
// Business workspace invitations (the server's notice leads to OrgInvites)
import { OrgInvites } from '../OrgInvites';
Object.assign(ADDON_SCREENS, { OrgInvites });

// Stream preferences (feed/search/interests spec, app side)
import { FeedPrefs } from '../FeedPrefs';
Object.assign(ADDON_SCREENS, { FeedPrefs });
// Your algorithm: topics to see more or less of (features.myAlgorithm, OFF)
import { MyAlgorithm } from '../MyAlgorithm';
Object.assign(ADDON_SCREENS, { MyAlgorithm });
// LoopVib for Enterprise: the company page (features.enterprise, OFF)
import { CompanyPanel } from '../CompanyPanel';
Object.assign(ADDON_SCREENS, { CompanyPanel });

// Joining a Loop with its creator's one-time code
import { JoinLoop } from '../LoopInvite';
Object.assign(ADDON_SCREENS, { JoinLoop });

// Account mode (server lane #254)
import { AccountMode } from '../AccountMode';
Object.assign(ADDON_SCREENS, { AccountMode });
// Store: files you bought (#259)
import { Purchases, RefundRequests } from '../Money2';
Object.assign(ADDON_SCREENS, { Purchases, RefundRequests });
// My plan (the server's notices about a plan lead to "Subscription")
import { MyPlan } from '../MyPlan';
Object.assign(ADDON_SCREENS, { Subscription: MyPlan });
// Memberships: joined, my tiers, my members
import { Memberships } from '../Memberships';
Object.assign(ADDON_SCREENS, { Memberships });
// Tip jar, pausing tips, refund policy, gifts
import { EarnTools } from '../EarnTools';
import { CreatorBooks } from '../CreatorBooks';
import { CreatorSales, SaleSplit, SupporterInvite } from '../CreatorSales';
Object.assign(ADDON_SCREENS, { CreatorBooks, CreatorSales, SaleSplit, SupporterInvite });
Object.assign(ADDON_SCREENS, { EarnTools });
// Paid 1:1 sessions and paid partnerships (both lead from Earn; the server's notices open them too)
import { Coaching } from '../Coaching';
import { Marketplace } from '../Marketplace';
Object.assign(ADDON_SCREENS, { Coaching, Marketplace });
// Hush group info (HGV2-08)
import { GroupInfo, JoinCode } from '../../chat/screens/GroupInfo';
Object.assign(ADDON_SCREENS, { GroupInfo, JoinCode });
import { GroupThread } from '../../chat/screens/GroupThread';   // R164 threads and topics (groupThreads / groupTopics OFF)
Object.assign(ADDON_SCREENS, { GroupThread });

// Glow Live room (ENT-6)
import { LiveRoom } from '../LiveRoom';
Object.assign(ADDON_SCREENS, { LiveRoom });
// Post archive (EM-13-022)
import { PostArchive } from '../PostArchive';
Object.assign(ADDON_SCREENS, { PostArchive });
// Hush privacy checkup (EM-12-059)
import { PrivacyCheckup } from '../../chat/screens/PrivacyCheckup';
Object.assign(ADDON_SCREENS, { PrivacyCheckup });
// Jobs (EM-17-101..106) — screens for the hiring module
import { Jobs, JobDetail, MyApplications, MyMeetings } from '../Jobs';
Object.assign(ADDON_SCREENS, { Jobs, JobDetail, MyApplications, MyMeetings });
ADDON_ENTRIES.push({ route: 'Jobs', title: 'Jobs', sub: 'Find work from verified employers', icon: 'user', module: 'glow', flag: 'glow.jobs' });

// Vibe Work professional section (EM-17-098/099/100/105/107, EM-11-012/017, EM-15-004/005/017, EM-21-013)
import * as PRO from '../pro/Pro';
Object.assign(ADDON_SCREENS, { ProHome: PRO.ProHome, ProProfile: PRO.ProProfile, ProVerify: PRO.ProVerify, BusinessRegister: PRO.BusinessRegister,
  EmployerJobs: PRO.EmployerJobs, PostJob: PRO.PostJob, Applicants: PRO.Applicants, LocalJobs: PRO.LocalJobs, Companies: PRO.Companies,
  CompanyPage: PRO.CompanyPage, CompanyEnquiry: PRO.CompanyEnquiry, OrgEnquiries: PRO.OrgEnquiries, ProServices: PRO.ProServices, BookService: PRO.BookService });
// The names the server's notices use for these screens (also in notices people already have).
import { MeetingNew, MeetingView, MeetingNotice } from '../Meetings';
Object.assign(ADDON_SCREENS, { MeetingNew, MeetingView });
Object.assign(ADDON_SCREENS, { Meeting: MeetingNotice, MyMeetings: MeetingNotice, Meetings: MyMeetings, HiringApplication: MyApplications, HiringJob: PRO.Applicants, HiringNewJob: PRO.PostJob });
ADDON_ENTRIES.push({ route: 'ProHome', title: 'Vibe Work', sub: 'Professional profile, jobs, companies, meetings', icon: 'user', module: 'glow', flag: 'glow.jobs' });
// Local Business Buzz (SOC-125, API vibeloop4 routes_business_buzz.py)
import { LocalBuzz, OrgUpdates } from '../BusinessBuzz';
Object.assign(ADDON_SCREENS, { LocalBuzz, OrgUpdates });
ADDON_ENTRIES.push({ route: 'LocalBuzz', title: 'Local business', sub: 'News, offers and events from verified businesses near you', icon: 'shop', module: 'glow', flag: 'glow.businessBuzz' });
// R153 business profile (business_page.py)
import { BusinessHome, BusinessPageEdit } from '../BusinessPage';
Object.assign(ADDON_SCREENS, { BusinessHome, BusinessPageEdit });
// Gatecode QR join (HGV2-10)
import { QrJoin } from '../../chat/screens/QrJoin';
Object.assign(ADDON_SCREENS, { QrJoin });
import { SafetyNumber } from '../../chat/screens/SafetyNumber';
Object.assign(ADDON_SCREENS, { SafetyNumber });      // R162 (features.safetyNumbers, OFF)

// Take a break — temporary deactivation (EM-17-044)
import { DeactivateAccount } from '../Privacy';
Object.assign(ADDON_SCREENS, { DeactivateAccount });
// Helpdesk article (EM-08, #343)
import { HelpArticle } from '../Hub';
Object.assign(ADDON_SCREENS, { HelpArticle });
// Vibe Desk support tickets (EM-07, #337)
import { ContactSupport, SupportTicket } from '../SupportTickets';
Object.assign(ADDON_SCREENS, { ContactSupport, SupportTicket });
// Cutroom · Join clips (#49)
import { JoinClips } from '../JoinClips';
Object.assign(ADDON_SCREENS, { JoinClips });
import { StudioEditor } from '../StudioEditor';   // Creator Studio 1.0 (features.studioProjects, OFF)
import { StudioTemplates } from '../StudioTemplates';   // ready-made films (features.studioTemplates, OFF)
Object.assign(ADDON_SCREENS, { StudioEditor, StudioTemplates });
// Studio effects (server FFmpeg; Creator PRD video tools)
import { StudioFx } from '../StudioFx';
Object.assign(ADDON_SCREENS, { StudioFx });
import { StudioTools } from '../StudioTools';   // R132 screens 66-69, strict OFF
Object.assign(ADDON_SCREENS, { StudioTools });
// Brand enquiry forms (EM-13-112)
import { WorkWithMe, BrandEnquiries } from '../BrandEnquiry';
Object.assign(ADDON_SCREENS, { WorkWithMe, BrandEnquiries });
ADDON_ENTRIES.push({ route: 'BrandEnquiries', title: 'Brand enquiries', sub: '“Work with me” requests from brands', icon: 'send', module: 'glow', flag: 'glow.brandEnquiries' });
// Question + Link posts (EM-13-008 / EM-13-009)
import { AskOrShare } from '../AskOrShare';
Object.assign(ADDON_SCREENS, { AskOrShare });
ADDON_ENTRIES.push({ route: 'AskOrShare', title: 'Ask or share a link', sub: 'Question posts and link posts', icon: 'bulb', module: 'glow', flag: 'glow.askOrShare' });
// Screens nothing opened before (shown only while their own section switch is on: lib/sectionSwitches.ts)
ADDON_ENTRIES.push({ route: 'ColorDay', title: 'Color Day', sub: 'One colour a day to post in', icon: 'palette', module: 'glow' },
  { route: 'First100', title: 'First 100 Club', sub: 'Your earliest supporters', icon: 'star', module: 'glow' },
  { route: 'Fame', title: '60-Second Fame', sub: 'A new emerging creator every minute', icon: 'clock', module: 'glow' },
  { route: 'GroupInvites', title: 'Group invitations', sub: 'Groups you were invited to', icon: 'towns', module: 'hush' });
// Regional Hoods (EM-13-120)
import { RegionalHoods } from '../../chat/screens/RegionalHoods';
Object.assign(ADDON_SCREENS, { RegionalHoods });
ADDON_ENTRIES.push({ route: 'RegionalHoods', title: 'Local groups near you', sub: 'Communities in your state or district', icon: 'towns', module: 'hush', flag: 'hush.regionalHoods' });
// Hush chat backup to your own phone/drive, passphrase-locked (EM-12-060)
import { ChatBackup } from '../../chat/screens/ChatBackup';
Object.assign(ADDON_SCREENS, { ChatBackup });
import { MoveChats } from '../../chat/screens/MoveChats';
Object.assign(ADDON_SCREENS, { MoveChats });   // owner 15 Dec, features.chatMovePhone (OFF)
ADDON_ENTRIES.push({ route: 'MoveChats', title: 'Move chats to a new phone', sub: 'Locked on the way, with a code only you see', icon: 'lock', module: 'hush', flag: 'hush.chatMovePhone' });
import { FileTransfer } from '../../chat/screens/FileTransfer';
Object.assign(ADDON_SCREENS, { FileTransfer });
ADDON_ENTRIES.push({ route: 'FileTransfer', title: 'Send files', sub: 'Upload and share a link that opens for a short time', icon: 'link', module: 'hush', flag: 'hush.fileTransfers' });
ADDON_ENTRIES.push({ route: 'ChatBackup', title: 'Back up chats', sub: 'A passphrase-locked file you keep', icon: 'lock', module: 'hush', flag: 'hush.chatBackup' });
// Curated 020: app settings in a passphrase-locked file the person keeps. Opened from Control Room (features.prefsBackup, OFF)
import { SettingsBackup } from '../SettingsBackup';
Object.assign(ADDON_SCREENS, { SettingsBackup });
// 27 Dec (vibeloop4b): one page of the phone's permissions, why each is used, way to the phone's settings (features.phonePermissions, OFF)
import { PhonePermissions } from '../PhonePermissions';
Object.assign(ADDON_SCREENS, { PhonePermissions });
// Creator PRD tools without AI (vlq #225–#230)
import { CreatorTools, RemovalRequests, ResearchNotes } from '../CreatorTools';
Object.assign(ADDON_SCREENS, { CreatorTools, RemovalRequests, ResearchNotes });
import { AskRemoval, CreatorPlan, DropTools } from '../CreatorPlan';
Object.assign(ADDON_SCREENS, { AskRemoval, CreatorPlan, DropTools });
import { StudyCards } from '../StudyCards';
import { CreatorMemory } from '../CreatorMemory';
Object.assign(ADDON_SCREENS, { StudyCards, CreatorMemory });
import { CreatorLearn, CreatorPlanner, DropLabels, SeriesView } from '../CreatorLearn';
Object.assign(ADDON_SCREENS, { CreatorLearn, CreatorPlanner, DropLabels, SeriesView });
ADDON_ENTRIES.push({ route: 'CreatorTools', title: 'Creator tools', sub: 'Caption habits, best times, idea check, templates', icon: 'wand', module: 'glow', flag: 'glow.creatorTools' });
// Nearby public posts (EM-23-010 audit: the screen had no entry point). Server enforces features.places.
ADDON_ENTRIES.push({ route: 'Nearby', title: 'Nearby', sub: 'Public posts tagged around you (opt-in)', icon: 'pin', module: 'glow', flag: 'glow.places' });
// Followers / Following lists (EM-17-086/087)
import { FollowList } from '../FollowList';
Object.assign(ADDON_SCREENS, { FollowList });
// Muted, hidden, restricted & blocked in one place (EM-17-039/040)
import { MutedAndBlocked } from '../MutedAndBlocked';
Object.assign(ADDON_SCREENS, { MutedAndBlocked });
// Safe search (EM-13-098)
import { SafeSearch } from '../SafeSearch';
Object.assign(ADDON_SCREENS, { SafeSearch });
ADDON_ENTRIES.push({ route: 'SafeSearch', title: 'Safe search', sub: 'Keep sensitive content out of search', icon: 'shield', module: 'glow', flag: 'glow.safeSearch' });
// Duets (EM-13-052, API server lane the duet branch)
import { Duet, DuetSettings } from '../Duet';
Object.assign(ADDON_SCREENS, { Duet, DuetSettings });

// Recall — recently viewed (EM-14-009)
import { Recall } from '../Recall';
Object.assign(ADDON_SCREENS, { Recall });

// Collab requests (EM-13-111)
import { CollabRequests } from '../CollabRequests';
Object.assign(ADDON_SCREENS, { CollabRequests });
// Hush call links (EM-12-043, 1:1; group-call link is in Group info)
import { CallLinks, CallLinkOpen } from '../../chat/screens/CallLinks';
Object.assign(ADDON_SCREENS, { CallLinks, CallLinkOpen });
import { CallSummary } from '../../chat/screens/CallSummary';   // opened from the call history or after a call
Object.assign(ADDON_SCREENS, { CallSummary });
import { CallPlanNew } from '../../chat/CallPlanCard';   // planned calls (callSchedule, OFF)
Object.assign(ADDON_SCREENS, { CallPlanNew });
ADDON_ENTRIES.push({ route: 'CallLinks', title: 'Call links', sub: 'Let someone call you for a while', icon: 'link', module: 'hush', flag: 'hush.callLinks' });
// Social roadmap originals (vlq #248): Secret Cheer, First 100 Club, Color Day, 60-Second Fame
import { Cheers, First100, ColorDay, Fame } from '../SocOriginals';
Object.assign(ADDON_SCREENS, { Cheers, First100, ColorDay, Fame });
// Service status (EM-17-128)
import { ServiceStatus } from '../ServiceStatus';
Object.assign(ADDON_SCREENS, { ServiceStatus });

// vlq #374 Me page sections (own line)
import { MeSection, Saved } from '../MeSections';
Object.assign(ADDON_SCREENS, { MeSection, Saved });

// R44 #8 in-chat mini-games (features.chatGames, OFF)
import { GameConsole, GameGrid, GameGuess, GameMemory, GameQuiz } from '../Games';
Object.assign(ADDON_SCREENS, { GameConsole, GameGrid, GameGuess, GameMemory, GameQuiz });

// R44 #10 chatbot = existing Saathi (features.chatbot, OFF)
import { Saathi } from '../Saathi';
Object.assign(ADDON_SCREENS, { Saathi });
// RAJI (owner GO 12 Dec): chat, settings, plans (features.rji + rjiChat, OFF)
import { RjiAi, RjiSettings, RjiPlans, RjiInbox, RjiRules, RjiTasks, RjiIntegrations, RjiShield, RjiSupport, RjiStudio, RjiAds, RjiWrite } from '../RjiAi';
import { RajiDoor } from '../RjiAi';
import { DriveAlerts } from '../DriveAlerts';
import { Emergency } from '../Emergency';
import { TravelHome } from '../TravelHome';
import { PrivateLink } from '../PrivateLink';
import { DesignMaker } from '../DesignMaker';
import { StoryMaker } from '../StoryMaker';
Object.assign(ADDON_SCREENS, { RajiAsk: RajiDoor, DriveAlerts, Emergency, TravelHome, PrivateLink, DesignMaker, StoryMaker, RjiAi, RjiSettings, RjiPlans, RjiInbox, RjiRules, RjiTasks, RjiIntegrations, RjiShield, RjiSupport, RjiStudio, RjiAds, RjiWrite });
import { AffiliateLinks } from '../AffiliateLinks';
import { RjiOutreach } from '../RjiOutreach';
Object.assign(ADDON_SCREENS, { RjiOutreach })      // RAJI Outreach (features.rjiOutreach, OFF)
import { RajiCrew } from "../RajiCrew";
Object.assign(ADDON_SCREENS, { RajiCrew })      // RAJI skills, crew, LoopVib research (owner 21 Dec, all OFF)
import { RajiTalk } from '../RajiTalk';
import { RajiPaper } from '../RajiPaper';
import { PapersTable } from '../PapersTable';
import { RajiFolders } from '../RajiFolders';
import { SpecialAccounts } from '../SpecialAccounts';
Object.assign(ADDON_SCREENS, { SpecialAccounts });      // one special account for brands, creators, ambassadors and editions (features.specialAccounts, OFF)
import { RajiPictures } from '../RajiPictures';
import { BoardParts, KnownAboutMe, ReadStory, Reads } from '../Reads';
Object.assign(ADDON_SCREENS, { BoardParts, KnownAboutMe, ReadStory, Reads });      // the owner's 37 parts, 20 to 23 (all OFF)
Object.assign(ADDON_SCREENS, { RajiTalk, RajiPaper, PapersTable, RajiFolders, RajiPictures });      // talk with RAJI, like a call (features.rajiTalk, OFF)
import { RjiPanel } from '../RjiPanel';
Object.assign(ADDON_SCREENS, { RjiPanel })      // RAJI panel: activity, export, memory, history, reminders, read aloud, plan an edit (features.rji*, OFF)
import { RajiBusiness } from '../RajiBusiness';
Object.assign(ADDON_SCREENS, { RajiBusiness })      // RAJI for business 1.0: tools hub, description, reply draft, brief (features.rajiBusiness, OFF)
import { BusinessHub } from '../BusinessHub';
Object.assign(ADDON_SCREENS, { BusinessHub })      // LoopVib Business: the one way in (features.loopvibBusiness, OFF)
import { BusinessSetup } from '../BusinessSetup';
Object.assign(ADDON_SCREENS, { BusinessSetup });
import { BusinessCustomers, BusinessReviews, BusinessNumbers } from '../BusinessMore';
Object.assign(ADDON_SCREENS, { BusinessCustomers, BusinessReviews, BusinessNumbers });
import { BusinessComplain, BusinessCases } from '../BusinessCases';
Object.assign(ADDON_SCREENS, { BusinessComplain, BusinessCases });      // a complaint about a business without an order (bizCases, OFF)
import { BusinessStampCard, MyStamps } from '../BusinessStamps';
import { ShopVisit, ShopVisits, WinBack, WinBackOffers } from '../ShopVisits';
import { FamilyAlert } from '../../components/ScamShield';
import { ShopCorner } from '../ShopCorner';
Object.assign(ADDON_SCREENS, { ShopCorner });      // shop + shopCreators (OFF)
import { ShopBook, ShopBookings, ShopBookingSetup } from '../ShopBook';
import { ShopStoreBookDays, ShopStoreTables, ShopStoreWaits, ShopWait } from '../ShopTables';
Object.assign(ADDON_SCREENS, { ShopStoreTables, ShopStoreWaits, ShopStoreBookDays, ShopWait });      // tablePlan, tableWait, bookDays (OFF)
Object.assign(ADDON_SCREENS, { ShopBook, ShopBookings, ShopBookingSetup });      // shop + shopBookings (OFF); bookings already made stay reachable
import { HomeFind, HomeRequests } from '../HomeMore';
import { HomeBooking, HomeHelper, HomeServices, HomeSetup } from '../HomeServices';
Object.assign(ADDON_SCREENS, { HomeServices, HomeHelper, HomeBooking, HomeSetup, HomeFind, HomeRequests });      // shop + shopHome and one switch for each kind (OFF); visits already made stay reachable
import { ShopPrint, ShopPrints, ShopPrintPrices } from '../ShopPrint';
Object.assign(ADDON_SCREENS, { ShopPrint, ShopPrints, ShopPrintPrices });      // shop + shopPrint (OFF); open jobs stay reachable when it is switched off
Object.assign(ADDON_SCREENS, { ShopVisit, ShopVisits, WinBack, WinBackOffers, FamilyAlert });      // features.bizQrVisits, bizWinBack, familyShield (OFF)
import { BusinessMessages, BusinessWeek, MessagePlans } from '../BusinessPlans';
Object.assign(ADDON_SCREENS, { BusinessMessages, BusinessWeek, MessagePlans });      // one message for customers who agreed, a week on one page (features.bizMessagePlan, bizWeek, OFF)
Object.assign(ADDON_SCREENS, { BusinessStampCard, MyStamps });      // Stamp card (bizStampCard, OFF): the shop's card and a customer's own cards
import { BusinessPlaces, BusinessSuppliers } from '../BusinessLists';
Object.assign(ADDON_SCREENS, { BusinessPlaces, BusinessSuppliers });      // who a business buys from, and its branches and warehouses (bizSuppliers, bizPlaces, OFF)
import { RentVehicles, ShopVehicles } from '../ShopVehicles';
Object.assign(ADDON_SCREENS, { RentVehicles, ShopVehicles });      // rental shops' own vehicles (features.shopVehicles, OFF)
import { StayFind, TravelItem } from '../Stays';
import { TravelListings } from '../TravelListings';
import { TravelRequests } from '../TravelRequests';
Object.assign(ADDON_SCREENS, { StayFind, TravelItem, TravelListings, TravelRequests });      // stays, tours, parking and requests (module 41: travelListings, travelRequests, rentalRecord, OFF)
import { RjiSites } from '../RjiSites';
Object.assign(ADDON_SCREENS, { RjiSites })      // RAJI website helper (OFF)
import { AdsPlan } from '../AdsPlan';
Object.assign(ADDON_SCREENS, { AdsPlan })      // Ads Manager by plan (OFF)
import { adsScreens as adsSame } from '../../ads/adsScreens';
Object.assign(ADDON_SCREENS, { AdsSame: adsSame.AdsSame })      // Ads Manager pages the website had alone (adsSamePages, OFF)
import { RjiPhone, RjiVision, RjiTeam, RjiLearn, RjiTools } from '../RjiMore';
Object.assign(ADDON_SCREENS, { RjiPhone, RjiVision, RjiTeam, RjiLearn, RjiTools })      // RAJI phone actions, vision tools, team seats, learning (each OFF)
Object.assign(ADDON_SCREENS, { AffiliateLinks })      // L1495 (features.creatorAffiliate, OFF)

// R44 #3 screenshot protection settings (server 753ab2f5; native blocking waits for the owner's expo-screen-capture OK)
import { ScreenProtection } from '../ScreenProtection';
Object.assign(ADDON_SCREENS, { ScreenProtection });

// R44 #2 public group chats (features.publicGroups, OFF)
import { PublicGroups } from '../../chat/screens/PublicGroups';
Object.assign(ADDON_SCREENS, { PublicGroups });

// R44 #8 games across phones in a chat (features.chatGames, OFF)
import { ChatGamesList, ChatGameRoom } from '../../chat/screens/ChatGames';
Object.assign(ADDON_SCREENS, { ChatGamesList, ChatGameRoom });

// R51 Games section (features.chatGames + game_<id>, OFF)
import { GamesHub } from '../GamesHub';
Object.assign(ADDON_SCREENS, { GamesHub });
import { GameHistory } from '../GameHistory';   // R78, OFF
Object.assign(ADDON_SCREENS, { GameHistory });

// R51 batch 1 games (each OFF unless game_<id>)
import { GameDots, GameSnakes, GameReaction, GameColours, GameMaze } from '../Games5';
Object.assign(ADDON_SCREENS, { GameDots, GameSnakes, GameReaction, GameColours, GameMaze });

// R51 batch 2 games
import { GamePallanguzhi, GameThisOrThat, GameEmoji, GameRiddles, GameDuel } from '../Games5b';
Object.assign(ADDON_SCREENS, { GamePallanguzhi, GameThisOrThat, GameEmoji, GameRiddles, GameDuel });

// R51 batch 3 games
import { GameGilli, GameLattu, GamePlane, GameFiveStones, GameNondi, GameKancha, GameCarromTarget, GamePocketCarrom, GameBoat, GameAshta, GameChowka, GameKabaddi, GameKhoKho, GameLagori, GameAntakshari, GameDraw, GameWordChain } from '../Games5c';
Object.assign(ADDON_SCREENS, { GameGilli, GameLattu, GamePlane, GameFiveStones, GameNondi, GameKancha, GameCarromTarget, GamePocketCarrom, GameBoat, GameAshta, GameChowka, GameKabaddi, GameKhoKho, GameLagori, GameAntakshari, GameDraw, GameWordChain });

// R49 timeline (features.videoTimeline, OFF)
import { VideoTimeline } from '../VideoTimeline';
Object.assign(ADDON_SCREENS, { VideoTimeline });

// R62 Creator Growth (sections OFF per mode)
import { CreatorGrowth, GuideList, ReachWindows, AudienceGrowth } from '../CreatorGrowth';
Object.assign(ADDON_SCREENS, { CreatorGrowth, GuideList, ReachWindows, AudienceGrowth });
// R77 new games (first playables; each OFF behind chatGames AND game_<id>)
import { GameLudo } from '../games16/Ludo';
import { GameCarrom } from '../games16/Carrom';
import { GameChess } from '../games16/Chess';
import { GameGilliDanda } from '../games16/GilliDanda';
import { GameCricket } from '../games16/Cricket';
import { GameFootball } from '../games16/Football';
import { GameFootballMatch } from '../games16/FootballMatch';
import { GameAkhada, GameRail, GameRoad } from '../games16/Arcade';
import { GameBadminton } from '../games16/Badminton';
import { GameVolleyball } from '../games16/Volleyball';
Object.assign(ADDON_SCREENS, { GameLudo, GameCarrom, GameChess, GameGilliDanda, GameCricket, GameFootball, GameFootballMatch, GameRoad, GameRail, GameAkhada, GameBadminton, GameVolleyball });
// R67: the person's own receipts (/me/invoices)
import { MyReceipts, Transactions, MyReceipt } from '../MyReceipts';
Object.assign(ADDON_SCREENS, { MyReceipts, MyReceipt, Transactions });
import { MyTrust, MyTrustAsk, MyTrustDoc } from '../MyTrust';   // R123, strict OFF
Object.assign(ADDON_SCREENS, { MyTrust, MyTrustAsk, MyTrustDoc });
import { DualCamera } from '../DualCamera';   // M15, strict OFF
Object.assign(ADDON_SCREENS, { DualCamera });
import { MyPlans } from '../MyPlans';   // notes & plans, strict OFF
Object.assign(ADDON_SCREENS, { MyPlans });
import { HeldComments } from '../HeldComments';   // comments to review, strict OFF
Object.assign(ADDON_SCREENS, { HeldComments });
import { HushOldChat, HushOldImport } from '../../chat/screens/OldChats';   // Old chat import: strict OFF
Object.assign(ADDON_SCREENS, { HushOldChat, HushOldImport });
import { DuoFeed, LockPost } from '../SocialMore';   // videos for two, posts behind a code: strict OFF
Object.assign(ADDON_SCREENS, { DuoFeed, LockPost });
import { MyAccess, Wallet } from '../MyAccess';   // R136 app half, strict OFF
Object.assign(ADDON_SCREENS, { MyAccess, Wallet });
import { EmergencyInfo } from '../EmergencyInfo';   // R138, strict OFF
Object.assign(ADDON_SCREENS, { EmergencyInfo });
import { FindByNumber } from '../FindByNumber';   // O3, strict OFF
Object.assign(ADDON_SCREENS, { FindByNumber });
import { Compare, CompareProduct } from '../Compare';   // R143, strict OFF
Object.assign(ADDON_SCREENS, { Compare, CompareProduct });
import { Assessments } from '../Assessments';   // R78, strict OFF
Object.assign(ADDON_SCREENS, { Assessments });
// CAT10K M086 wellbeing extras: focus streak, weekly balance, mindful pause (R114 port)
import { Balance } from '../Balance';
Object.assign(ADDON_SCREENS, { Balance });
ADDON_ENTRIES.push({ route: 'Balance', title: 'Balance', sub: 'Focus streak, weekly balance, mindful pause', icon: 'spark', module: 'glow' });
import { Competitions, CompetitionView, GamePassport } from '../Competitions';   // R78, strict OFF
import { GamePrizes, Internships } from '../Winners';
Object.assign(ADDON_SCREENS, { Competitions, CompetitionView, GamePassport, GamePrizes, Internships });
import { ChangePassword } from '../ChangePassword';
Object.assign(ADDON_SCREENS, { ChangePassword });
import { Passkeys } from '../Passkeys';
Object.assign(ADDON_SCREENS, { Passkeys });
import { AppPin } from '../AppPin';
Object.assign(ADDON_SCREENS, { AppPin });
import { LOCAL_ROUTE } from '../../lib/gameRoutes';
// Festivals of the states: the coming days, cards, words and one's own choice (festivalLooks, OFF)
import { FestivalDays } from '../FestivalDays';
Object.assign(ADDON_SCREENS, { FestivalDays });
import { withMyGame } from '../../components/MyGameGate';   // R135 §2: last, so every game registered above is covered
for (const r of new Set(Object.values(LOCAL_ROUTE))) if ((ADDON_SCREENS as any)[r]) (ADDON_SCREENS as any)[r] = withMyGame(r, LOCAL_ROUTE, (ADDON_SCREENS as any)[r]);

// Audit B/59 Glow finds: questions, trails, premieres and short lists that end (all switches OFF)
import { Asks } from '../Asks';
import { Trails, TrailView, TrailNew } from '../Trails';
import { Premieres, PremiereView } from '../Premieres';
import { TimeBox, DiscoveryReset, LoopPulse, DailyDigest } from '../GlowDiscovery';
Object.assign(ADDON_SCREENS, { Asks, Trails, TrailView, TrailNew, Premieres, PremiereView, TimeBox, DiscoveryReset, LoopPulse, DailyDigest });
// Brand Drops (SOC-122, API vibeloop3 task/brand-drops)
import { BrandPage } from '../BrandDrops';
Object.assign(ADDON_SCREENS, { BrandPage });
// Safety centre hub (CAT10K M043.A10, with recovery guide A07 and tips A06)
import { SafetyCentre } from '../SafetyCentre';
Object.assign(ADDON_SCREENS, { SafetyCentre });
// Quick tour (CAT10K M054.A02)
import { FeatureTour } from '../FeatureTour';
Object.assign(ADDON_SCREENS, { FeatureTour });
// How long we keep things (CAT10K M044.A08)
import { RetentionView } from '../RetentionView';
Object.assign(ADDON_SCREENS, { RetentionView });
// R155 shared sessions (SkillSwap first; OFF)
import { LoopSessions, LoopSession } from '../LoopSessions';
Object.assign(ADDON_SCREENS, { LoopSessions, LoopSession });
import { LoopPosts, LoopPost } from '../LoopPosts';
Object.assign(ADDON_SCREENS, { LoopPosts, LoopPost });
import { ChatTasks, ChatApprovals } from '../LoopChat';
Object.assign(ADDON_SCREENS, { ChatTasks, ChatApprovals });
import { QueueLines, QueueLine, SafeCircle } from '../LoopLive';
Object.assign(ADDON_SCREENS, { QueueLines, QueueLine, SafeCircle });

// Loop extras (ONE LIST 841-844, features.loopExtras OFF)
import { LoopTools } from '../LoopTools';
import { OpenLoops } from '../OpenLoops';
Object.assign(ADDON_SCREENS, { LoopTools, OpenLoops });
import { HoodEvents } from '../../chat/screens/HoodEvents';   // a Hood's events and rules (audit A HD2/HD4/HD5), strict OFF
Object.assign(ADDON_SCREENS, { HoodEvents });
import { BizChatTools, BizBroadcasts, BizShop } from '../../chat/screens/BizChatTools';
Object.assign(ADDON_SCREENS, { BizChatTools, BizBroadcasts, BizShop });
import { BizCatalogue, BizOrders, BizBook } from '../../chat/screens/BizShopKeep';
import { OrderProof } from '../../chat/screens/OrderProof';
Object.assign(ADDON_SCREENS, { BizCatalogue, BizOrders, BizBook, OrderProof });
import { BizContentPlan } from '../BizContentPlan';
Object.assign(ADDON_SCREENS, { BizContentPlan });   // the 12-week content plan (contentPlan OFF)   // LoopVib Business steps 2 and 3: bizCatalog / bizBooking, OFF
import { OneTapShop } from '../OneTapAsk';
Object.assign(ADDON_SCREENS, { OneTapShop });   // One Tap requests, the business's side (oneTap + one of its kinds, OFF)
import { BizInbox, BizInboxChat } from '../../chat/screens/BizInbox';
import { HushBusiness } from '../../chat/screens/HushBusiness';
Object.assign(ADDON_SCREENS, { BizInbox, BizInboxChat, HushBusiness });   // features.bizInbox / hushBusiness, OFF

import { SearchAll } from '../SearchAll';   // R165 one search over every category (unifiedSearch OFF)
Object.assign(ADDON_SCREENS, { SearchAll });
import { VibeMarket } from '../VibeMarket';
Object.assign(ADDON_SCREENS, { VibeMarket });

// Glow gaps batch 1 (tab vibeloop7; glow_lists.py): Festival Flow, Foodie Streets, Most saved/discussed, look search. Each OFF (sectionSwitches DEFAULT_OFF)
import { FestivalFlow, FoodieStreets, MostLists, LookSearch, DesiVibes } from '../GlowLists';
Object.assign(ADDON_SCREENS, { FestivalFlow, FoodieStreets, MostLists, LookSearch, DesiVibes });
ADDON_ENTRIES.push({ route: 'DesiVibes', title: 'Desi Vibes', sub: 'Posts by state and language', icon: 'globe', module: 'glow' });
ADDON_ENTRIES.push({ route: 'FestivalFlow', title: 'Festival Flow', sub: 'Festival posts in the state you pick', icon: 'gift', module: 'glow' },
  { route: 'FoodieStreets', title: 'Foodie Streets', sub: 'Food posts of the state you pick', icon: 'flame', module: 'glow' },
  { route: 'MostLists', title: 'Most saved and discussed', sub: 'This week, counted in people', icon: 'star', module: 'glow' },
  { route: 'LookSearch', title: 'Search by emoji', sub: 'Posts that use an emoji', icon: 'palette', module: 'glow' });
// Kitchen hygiene checks (owner 21 Dec; shop_hygiene.py, shopHygiene OFF): opened from the store's notice
import { ShopHygiene } from '../ShopHygiene';
Object.assign(ADDON_SCREENS, { ShopHygiene });
// NP 36 Creator Map + NP 46 State League (next phase, vibeloop7; glow_lists.py), OFF
import { StateLeague, CreatorMap } from '../GlowLists';
Object.assign(ADDON_SCREENS, { StateLeague, CreatorMap });
ADDON_ENTRIES.push({ route: 'StateLeague', title: 'State League', sub: "This week's creators by state", icon: 'star', module: 'glow' },
  { route: 'CreatorMap', title: 'Creator Map', sub: 'Creators in each state', icon: 'globe', module: 'glow' });
// Glow gaps batch 2 (tab vibeloop7; glow_profile.py): Profile Preview + Preview Grid, Thought Chain, profile layout and hidden numbers (all OFF)
import { ProfilePreview, ThoughtChain, ProfileOptions } from '../GlowProfile';
Object.assign(ADDON_SCREENS, { ProfilePreview, ThoughtChain, ProfileOptions });
ADDON_ENTRIES.push({ route: 'ProfilePreview', title: 'Preview my profile', sub: 'As others see it, and your grid with scheduled posts', icon: 'eye', module: 'glow' },
  { route: 'ProfileOptions', title: 'Profile look and numbers', sub: 'Layout and which numbers others see', icon: 'palette', module: 'glow' });
// Glow gaps batch 3 (tab vibeloop7; glow_creator.py): media kit, per-Loop rules, contact notes, spoken-word search (all OFF)
import { MediaKit, LoopRules, ContactNote, SpokenSearch } from '../GlowCreator';
Object.assign(ADDON_SCREENS, { MediaKit, LoopRules, ContactNote, SpokenSearch });
ADDON_ENTRIES.push({ route: 'SpecialAccounts', title: 'Special accounts', sub: 'For brands, creators and ambassadors', icon: 'star', module: 'glow' });
ADDON_ENTRIES.push({ route: 'MediaKit', title: 'Media kit', sub: 'Your own numbers to share with brands', icon: 'chart', module: 'glow' },
  { route: 'SpokenSearch', title: 'Search what was said', sub: 'Words spoken in videos', icon: 'mic', module: 'glow' });
// RAJI platform rows M5, M10, M14 (creator_deals.py, creator_peers.py, creator_team.py), all OFF
import { RateCard, BrandDeals, SimilarCreators, AgencyDesk } from '../BrandDeals';
Object.assign(ADDON_SCREENS, { RateCard, BrandDeals, SimilarCreators, AgencyDesk });
ADDON_ENTRIES.push({ route: 'RateCard', title: 'Rate card', sub: 'Your prices for brands', icon: 'wallet', module: 'glow' }, { route: 'BrandDeals', title: 'Quotations', sub: 'Offers to brands, in plain words', icon: 'send', module: 'glow' },
  { route: 'SimilarCreators', title: 'Creators like you', sub: 'Your numbers next to a group', icon: 'chart', module: 'glow' }, { route: 'AgencyDesk', title: 'Creators I look after', sub: 'For agencies', icon: 'users', module: 'glow' });
import { GlowBusiness } from '../GlowBusiness';
Object.assign(ADDON_SCREENS, { GlowBusiness });
import { BusinessTeam } from '../BusinessTeam';
Object.assign(ADDON_SCREENS, { BusinessTeam });
import { TopicPage } from '../TopicPage';      // R187: a hashtag's page (topicPages, OFF)
Object.assign(ADDON_SCREENS, { TopicPage });
import { RjiCreate } from '../RjiCreate';
Object.assign(ADDON_SCREENS, { RjiCreate })      // RAJI Create (rjiSocial / rjiVideo / rjiEditor, OFF)
import { VibeSphere, VibeCircle, VibeBridge } from '../VibeHubs';      // R167-02/05/19 (OFF)
Object.assign(ADDON_SCREENS, { VibeSphere, VibeCircle, VibeBridge });
import { ProfileTools } from '../ProfileTools';      // simple mode: Profile > Tools
Object.assign(ADDON_SCREENS, { ProfileTools });
import { SoundSettings } from '../SoundSettings';      // clear sound and picture (clearSound, OFF)
Object.assign(ADDON_SCREENS, { SoundSettings });
import { MyButtons } from '../MyButtons';      // hide my own buttons (myButtons, OFF)
Object.assign(ADDON_SCREENS, { MyButtons });
import { PhoneVideos, PlayerSettings } from '../PlayerSettings';      // the media player everywhere (playerEverywhere, OFF)
Object.assign(ADDON_SCREENS, { PhoneVideos, PlayerSettings });
import { MyDayHabits, MyDayVibe, MyDayReminders } from '../MyDayCare';      // My Day (myDay + one switch per part, OFF); rows are on the My Day page
import { MyDayFood, MyDayPlanner } from '../MyDayFood';
Object.assign(ADDON_SCREENS, { MyDayHabits, MyDayVibe, MyDayReminders, MyDayFood, MyDayPlanner });
import { MyDayBrief, MyDayEnergy, MyDayFriend, MyDayHead, MyDayJars, MyDayRoutines, MyDayTimer } from '../MyDayMore';      // the newer parts (16 Dec), one switch each, OFF
Object.assign(ADDON_SCREENS, { MyDayBrief, MyDayEnergy, MyDayFriend, MyDayHead, MyDayJars, MyDayRoutines, MyDayTimer });
import { MyDay, MyDayActivity } from '../MyDay';      // the page itself, and day/week/month
import { MyDayMove, MyDayActivities, MyDayWorkouts, MyDayYoga } from '../MyDayMove';
import { MyDaySleep, MyDayCalendar, MyDayQuick } from '../MyDayRest';
Object.assign(ADDON_SCREENS, { MyDaySleep, MyDayCalendar, MyDayQuick });
Object.assign(ADDON_SCREENS, { MyDay, MyDayActivity, MyDayMove, MyDayActivities, MyDayWorkouts, MyDayYoga });
import { MyDayRecipes } from '../MyDayRecipes';      // My Day recipes (myDayRecipes, OFF): only recipes a named person has checked
Object.assign(ADDON_SCREENS, { MyDayRecipes });
import { MyDayRaji } from '../MyDayRaji';      // My Day: RAJI plans the day (myDayRaji + rji, OFF); plan and chat stay on the phone
Object.assign(ADDON_SCREENS, { MyDayRaji });
import { TripCost } from '../TripCost';      // trip cost by vehicle (travelCost, OFF)
Object.assign(ADDON_SCREENS, { TripCost });
import { TripTickets } from '../TripTickets';      // My tickets + refunds (travelTickets, OFF)
Object.assign(ADDON_SCREENS, { TripTickets });
import { WaysToGo } from '../WaysToGo';      // ways to go between two places, no key (travelGo, OFF)
Object.assign(ADDON_SCREENS, { WaysToGo });
import { LocalGuide } from '../LocalGuide';      // local guide by state and district (travelLocal, OFF)
Object.assign(ADDON_SCREENS, { LocalGuide });
import { PhotoMaker } from '../PhotoMaker';      // photo looks made on the phone (photoMaker, OFF)
Object.assign(ADDON_SCREENS, { PhotoMaker });
import { MyStyle } from '../MyStyle';      // dress colours, a week's plan and hair ideas from one's own photo (myStyle, OFF)
Object.assign(ADDON_SCREENS, { MyStyle });
import { PetCare } from '../PetCare';      // Pets: feelings, health signs, food (petMood, petHealth, petFood; OFF)
Object.assign(ADDON_SCREENS, { PetCare });
import { PetPlan } from '../PetPlan';      // Pets, part 2: care list, weight, help now (petRoutine, petWeight, petHelp; OFF)
Object.assign(ADDON_SCREENS, { PetPlan });
import { BizApiPeople } from '../../chat/screens/BizApiPeople';
Object.assign(ADDON_SCREENS, { BizApiPeople });      // Business API: businesses that can message me (bizApiPeople, OFF)
import { PartyJoin } from '../PartyJoin';      // Party: join by code, invites, who can invite me (party_plus.py, OFF)
Object.assign(ADDON_SCREENS, { PartyJoin });
import { OldMoods } from '../../chat/screens/OldMoods';      // my own ended Moods, for me only (moodArchive, OFF)
Object.assign(ADDON_SCREENS, { OldMoods });
import { WhatOthersSee, WhoFindsMe } from '../ProfileParts';      // what others see of me, who can find me (profile_parts.py, OFF)
import { HushPerson } from '../../chat/screens/HushPerson';
Object.assign(ADDON_SCREENS, { WhatOthersSee, WhoFindsMe, HushPerson });
import { AdPictures } from '../AdPictures';      // ad pictures and short ad videos (ad_pictures.py; adPictures and adPictureVideo, OFF)
Object.assign(ADDON_SCREENS, { AdPictures });
import { DeletedPosts, LinkGone, LinksOpened, NewParts, PostAlerts, WhatsNew } from '../MoreParts';      // who I hear about, recently deleted, the new features page (more_glow.py, OFF)
import { AllFiles } from '../../chat/MoreChat';      // files from all my chats (more_chat.py, OFF)
Object.assign(ADDON_SCREENS, { DeletedPosts, LinksOpened, NewParts, PostAlerts, AllFiles, WhatsNew, LinkGone });   // WhatsNew: UX lane 1 (whatsNew, OFF)
import { PhotoLight, SwipeSplit } from '../PhotoWork';      // photo light and slides, worked out on the phone (photoLight, swipeSplit, OFF)
Object.assign(ADDON_SCREENS, { PhotoLight, SwipeSplit });
// The shop: the store's own side, the store as people see it, and the one help page (features.shop and its parts, OFF)
import { ShopStoreOpen, ShopStores } from '../../shop/StoreOpen';
import { ShopStoreHome, ShopStoreOrder, ShopStoreOrders } from '../../shop/StoreHome';
import { ShopStoreAdd, ShopStoreProduct, ShopStoreProducts } from '../../shop/StoreProducts';
import { ShopStoreKitchen, ShopStoreLogo, ShopStorePeople, ShopStoreSettings, ShopStoreStock } from '../../shop/StoreMore';
import { ShopStoreDays, ShopStorePickups } from '../../shop/StoreDays';      // special days, orders to collect (shopDays, shopPickupPlan, OFF)
Object.assign(ADDON_SCREENS, { ShopStoreDays, ShopStorePickups });
import { ShopStorePantry } from '../../shop/StorePantry';      // ingredients of a store (shopPantry, OFF)
Object.assign(ADDON_SCREENS, { ShopStorePantry });
import { ShopTrial } from '../../shop/StoreTrial';      // test stores (storeTrial, OFF)
Object.assign(ADDON_SCREENS, { ShopTrial });
import { ShopStoreMoney, ShopStoreOffers } from '../../shop/StoreMoney';
import { ShopStorePage } from '../../shop/StorePage';
import { ShopHelp } from '../../shop/Help';
import { ShopStorePapers } from '../../shop/StorePapers';
import { CommentLinks, WordMessages } from '../CommentLinks';      // word_link.py, OFF
Object.assign(ADDON_SCREENS, { CommentLinks, WordMessages });
import { PostChoices } from '../../components/PostPaths';      // loop_paths.py, OFF
Object.assign(ADDON_SCREENS, { PostChoices });
import { ShopFlash } from '../../engines/Room';      // a store's flash sale and its waiting room (shop_flash.py, fair_queue.py, OFF)
Object.assign(ADDON_SCREENS, { ShopFlash });
import { ShopBids, ShopBidSetup } from '../../shop/LiveBids';      // live bids (shop_bids.py, OFF)
Object.assign(ADDON_SCREENS, { ShopBids, ShopBidSetup });
import { ShopPlans } from '../../shop/StorePlans';
import { ShopStorePrices } from '../../shop/StorePrices';
import { ShopStoreGrow, ShopStoreOneList } from '../../shop/StoreOwn';
import { LunchWeek } from '../LunchWeek';      // own_raji.py, OFF
Object.assign(ADDON_SCREENS, { LunchWeek, ShopStorePrices, ShopStoreGrow, ShopStoreOneList });
import { ShopStoreAlerts } from '../../shop/StoreAlerts';
Object.assign(ADDON_SCREENS, { ShopPlans, ShopStoreAlerts });
Object.assign(ADDON_SCREENS, { ShopStores, ShopStoreOpen, ShopStoreHome, ShopStoreOrders, ShopStoreOrder, ShopStoreProducts, ShopStoreProduct, ShopStoreAdd, ShopStoreStock, ShopStorePeople, ShopStoreSettings, ShopStoreKitchen, ShopStoreLogo, ShopStoreMoney, ShopStoreOffers, ShopStorePage, ShopStorePapers, ShopHelp });
// The shop, the buyer's side (features.shop, OFF): finding, one product, buying, my orders, and what a person wants to see
import { ShopHome, ShopKinds, ShopSearch, ShopNear } from '../shop/Find';
import { ShopCook } from '../shop/Cook';      // what will you cook, for how many (shopCookFor, OFF)
Object.assign(ADDON_SCREENS, { ShopCook });
import { ShopProduct, ShopReviews, ShopCompare } from '../shop/Product';
import { ShopCart, ShopCheckout } from '../shop/Buy';
import { ShopGifts } from '../shop/Gifts';
import { ShopRatings } from '../../shop/StoreRatings';      // stars for a store, a visit, a delivery (storeReviews, OFF)
Object.assign(ADDON_SCREENS, { ShopGifts, ShopRatings });
import { ShopOrders, ShopOrder, ShopProblem, ShopBill } from '../shop/Orders';
import { ShopMine, ShopWishes, ShopOffers, ShopPoints, ShopRepeats, ShopSettings } from '../shop/Mine';
import { ShopBrandList, ShopBrand, ShopBrandChoice } from '../shop/Brands';
import { OwnApp } from '../OwnApp';
import { MyBookings } from '../MyBookings';      // everything a person booked (myBookings OFF)
import { OwnFamily, OwnLost, OwnNotes, OwnTogether } from '../OwnPeople';
import { LiftChoice, LiftFind, LiftGo, LiftMine, LiftOrder, LiftTip } from '../Lift';      // going with people on the way (lift OFF)
import { LiftJob, LiftTrips, LiftVehicles, LiftWork } from '../LiftDrive';      // the driver's side of lifts (lift_drive.py, OFF)
Object.assign(ADDON_SCREENS, { LiftJob, LiftTrips, LiftVehicles, LiftWork, LiftGo, LiftFind, LiftOrder, LiftMine, LiftChoice, LiftTip, OwnApp, MyBookings, OwnFamily, OwnLost, OwnNotes, OwnTogether, ShopBrandList, ShopBrand, ShopBrandChoice, ShopHome, ShopKinds, ShopSearch, ShopNear, ShopProduct, ShopReviews, ShopCompare, ShopCart, ShopCheckout, ShopOrders, ShopOrder, ShopProblem, ShopBill, ShopMine, ShopWishes, ShopOffers, ShopPoints, ShopRepeats, ShopSettings });
import { HelpNow } from '../HelpNow';      // help in danger (help_now.py, OFF)
import { DriverCard, DriverDay, DriverJob, DriverJoin, DriverSafety, DriverWork } from '../../shop/DriverScreens';      // delivery people of the shop (shop_drivers.py, OFF)
Object.assign(ADDON_SCREENS, { LiftGo, LiftFind, LiftOrder, LiftMine, LiftChoice, LiftTip, OwnApp, MyBookings, OwnFamily, OwnLost, OwnNotes, OwnTogether, ShopBrandList, ShopBrand, ShopBrandChoice, ShopHome, ShopKinds, ShopSearch, ShopNear, ShopProduct, ShopReviews, ShopCompare, ShopCart, ShopCheckout, ShopOrders, ShopOrder, ShopProblem, ShopBill, ShopMine, ShopWishes, ShopOffers, ShopPoints, ShopRepeats, ShopSettings });
import { BillSend, Transaction } from '../Transactions';
import { MyBills } from '../MyBills';      // features.ownBills, OFF
import { FamilyPeople } from '../FamilyPeople';      // features.familyPeople, OFF
Object.assign(ADDON_SCREENS, { FamilyPeople });
import { MyMoney, MoneyBook, MoneySetup, MoneyPeople } from '../MoneyBook';      // features.moneyBook, moneyTogether, OFF
import { MoneyBills, MoneyBill, MoneyBillEdit, MoneyBillLook } from '../MoneyBills';
import { MyWallet } from '../MyWallet';      // vl5 next phase money tools, every part its own switch (OFF)      // features.bizBills, OFF
Object.assign(ADDON_SCREENS, { MyWallet, OwnApp, MyBills, Transaction, BillSend, MyMoney, MoneyBook, MoneySetup, MoneyPeople, MoneyBills, MoneyBill, MoneyBillEdit, MoneyBillLook, ShopBrandList, ShopBrand, ShopBrandChoice, ShopHome, ShopKinds, ShopSearch, ShopNear, ShopProduct, ShopReviews, ShopCompare, ShopCart, ShopCheckout, ShopOrders, ShopOrder, ShopProblem, ShopBill, ShopMine, ShopWishes, ShopOffers, ShopPoints, ShopRepeats, ShopSettings });
import { ShopDriverMoney } from '../../shop/DriverMoney';
import { DriverStars } from '../../shop/DriverStars';      // what people say about the driver (driver_stars.py, OFF)
import { ShopSend, ShopSendSetup } from '../../shop/ShopSend';      // by courier or post (shop_send.py, OFF)
import { ShopParcel, ShopParcelNew, ShopParcels } from '../../shop/ShopParcels';      // parcels (shop_parcels.py, OFF)
import { ShopTrack } from '../../shop/ShopTrack';
import { DriverTown } from '../../shop/DriverTown';      // my town and fares (driverTown, OFF)
Object.assign(ADDON_SCREENS, { DriverCard, DriverStars, DriverTown, DriverDay, HelpNow, DriverJob, DriverJoin, DriverSafety, DriverWork, ShopDriverMoney, ShopParcel, ShopParcelNew, ShopParcels, ShopSend, ShopSendSetup, ShopTrack });
import { ShopCase, ShopCases } from '../shop/Cases';      // a warning, money off or a stop in the shop, and "my side" (shop_cases.py); open also while the shop is off
Object.assign(ADDON_SCREENS, { ShopCase, ShopCases });
import { ShopAgreement, ShopAgreements } from '../shop/Agreements';      // agreements with stores, delivery people and partners (shop_agreements.py); reading and answering stay open while shopAgreements is off
Object.assign(ADDON_SCREENS, { ShopAgreement, ShopAgreements });
import { EventPlan } from '../../own/EventPlan';
import { ShopGuides } from '../../shop/ShopGuides';
import { ShopStoreManyPictures } from '../../shop/StoreManyPictures';
Object.assign(ADDON_SCREENS, { EventPlan });      // a chat plan's food, rides and shares (ownApps + ownEventPlan, OFF)
Object.assign(ADDON_SCREENS, { ShopGuides, ShopStoreManyPictures });      // the drawn guides of the shop (shop + shopGuides, OFF)
// The shop: products of other pages, the brand check, a store's banners and what I want to see of banners (shopLinks, shopFeatured, OFF)
import { ShopBrands, ShopStoreLinks } from '../../shop/StoreLinks';
import { ShopBannerChoice, ShopMyBanners } from '../../shop/StoreBanners';
Object.assign(ADDON_SCREENS, { ShopStoreLinks, ShopBrands, ShopMyBanners, ShopBannerChoice });
// Lift: send a parcel (lift + liftParcels, OFF)
import { LiftParcel } from '../../lift/LiftParcel';
Object.assign(ADDON_SCREENS, { LiftParcel });
// All kinds of business in one list (businessList, OFF)
import { AllBusiness } from '../AllBusiness';
Object.assign(ADDON_SCREENS, { AllBusiness });
// People of a chat, a call or a class draw together (sharedBoard, OFF)
import { SharedBoard } from '../../chat/Board';
Object.assign(ADDON_SCREENS, { SharedBoard });
// LoopVib Passport: profile, store, rides and parcels (loopPassport, OFF)
import { LoopPassport } from '../LoopPassport';
Object.assign(ADDON_SCREENS, { LoopPassport });
// My work (employees, OFF; stays open to read and take back) and colleges (campusBuzz + institutions, OFF)
import { MyWork } from '../MyWork';
import { Institution, Institutions } from '../Institutions';
Object.assign(ADDON_SCREENS, { MyWork, Institutions, Institution });
// Creator levels, milestones and seasons (creatorLevels, creatorMilestones, creatorSeasons, OFF)
import { CreatorRewards } from '../CreatorRewards';
Object.assign(ADDON_SCREENS, { CreatorRewards });
ADDON_ENTRIES.push({ route: 'CreatorRewards', title: 'Creator rewards', sub: 'Levels, milestones and seasons', icon: 'star', module: 'glow' });
import { RajiLife } from '../RajiLife';
Object.assign(ADDON_SCREENS, { RajiLife });
import { MyDayBudget, MyDayCommute, MyDayGratitude, MyDayStudy, MyDayTimes, MyDayWeekend } from '../MyDayExtra';      // My Day ideas (21 Dec), one switch each, OFF
Object.assign(ADDON_SCREENS, { MyDayBudget, MyDayCommute, MyDayGratitude, MyDayStudy, MyDayTimes, MyDayWeekend });
import { CateringBook, CateringBooking, CateringCompare, CateringDesk, CateringFind, CateringHome, CateringProvider, CateringSetup } from '../../catering';      // Food, Catering & Events (28 Dec), OFF behind `catering`
Object.assign(ADDON_SCREENS, { CateringHome, CateringFind, CateringProvider, CateringBook, CateringBooking, CateringCompare, CateringSetup, CateringDesk });
