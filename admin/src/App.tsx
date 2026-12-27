import { Many, Pick as PickRow, PickAll } from './pages/BulkBar';
import { PersonBox } from './pages/PersonBox';
import { noted } from './noted';
import { FestivalToday, useFestOff, type Today } from './pages/FestivalToday';
import { dress, festStyle } from './festivalDress';
import CountedViewsCard from './pages/CountedViewsCard';
import { EmojiKeyboardAdmin } from './pages/EmojiKeyboardAdmin';      // the emoji keyboard's switch and packs, shown on the VibeMoji page (it had no place before)
import SameVideosCard from './pages/SameVideosCard';
import { Changes, ReviewSave } from './pages/ReviewSave';
import { ReportFiles } from './pages/ReportFiles';      // vl5: the open page's reports as CSV, Excel or PDF, OFF
import { riskyChanges } from './settingsDiff';
import { PEOPLE_FILTERS, PEOPLE_FIRST, PEOPLE_PAGE, peopleQuery } from './peopleList';
import { type Choice } from './savedFilters';
import { PermCtx, type MyPerms } from './permCtx';
import { AskWindow, ask, sure, tell } from './Ask';
import { WhyDoor } from './WhyDoor';
import { FormChanges } from './FormChanges';
import { APP_SCREENS, ESSENTIAL_SCREENS } from './appScreens';
import { Areas } from './pages/Areas';
import { type ComponentType, Fragment, Suspense, lazy, createContext, useCallback, useContext, useEffect, useMemo, useState, useRef } from 'react';
import { actionWords, codeWord, detailWords } from './plainWords';
import { MADE_BY } from './madeBy';
import { featureOn, registryDefaults, type RegRow } from './switchState';
import { PendingPlans } from './pages/PriceParts';
import { Blueprint } from './pages/Blueprint';
import { ParentSwitch } from './pages/ParentSwitch';
import { Approvals } from './pages/Approvals';
import { ContentApprovals } from './pages/ContentApprovals';
import { Retention } from './pages/Retention';
import { LOOKS, lookOf, readLook, saveLook, applyLook } from './adminLook';
import { HelperSkillsSeen, LiftQueuePlaces, TravelPhrases, TripFactsTables } from './pages/MoreParts';
import { deskHref, exactHref, type ExactItem } from './exact';
import { EmergencyLocationStop } from './pages/EmergencyStopCard';
import { Competitions } from './pages/Competitions';
import { Internships } from './pages/Internships';
import { AcademyLessons } from './pages/AcademyLessons';
import { ProfessionPrices } from './pages/ProfessionPrices';
import { EarnSwitches } from './pages/EarnSwitches';
import { Moods } from './pages/Moods';
import { Breaches } from './pages/Breaches';
import { Commission } from './pages/Commission';
import { FamilyRules, MemberFamily } from './pages/FamilyParts';
import { MemberSafety } from './pages/MemberSafety';
import { Zones } from './pages/Zones';
import { Bills, PersonBilling } from './pages/PersonBilling';
import { ModuleStats } from './pages/ModuleStats';
import { BrandFigures } from './pages/BrandFigures';
import { StepUpSheet } from './StepUp';
import { Dialog } from './Dialog';
import { AckPeople, type AckCounts } from './pages/AckPeople';
import { PAGE_ACTIONS_ID, PageActions } from './PageHead';
import { BulkPanel } from './pages/BulkPanel';
import { ExportTray, exportLater } from './pages/ExportTray';
import { envLine } from './envBanner';
import { Fresh, PageFresh } from './Fresh';
import { PageReads, ReadsCtx } from './pageReads';
import { criticalLines, queueRows } from './dashQueues';
import { numberHelp, pageOf } from './numberHelp';
import { loadCols, saveCols, shownCols, type Cols } from './tableColumns';
import { ColumnPicker } from './pages/ColumnPicker';
import { Columns, tablesWithColumns } from './pages/AnyTable';
import { roleChangeLines, type CanDo } from './staffScope';
import { Campaigns } from './pages/Campaigns';
import { PushReport } from './pages/PushReport';
import { PayoutRail, PayoutSend } from './pages/PayoutSend';
import { ButtonSwitches } from './pages/ButtonSwitches';
import { ReconDaily } from './pages/ReconDaily';
import { RefundsPage } from './pages/Refunds';
import { SavedFilterBar } from './pages/SavedFilterBar';
import { PlaceLanguages } from './pages/PlaceRules';
import { Translations } from './pages/Translations';
import { IncomeDesk } from './pages/IncomeDesk';
import { FinanceLedger } from './pages/FinanceLedger';
import { FinanceRepeating, FinanceStatements, MoneyPages } from './pages/FinanceHome';
import { BankCheck, CompareState, ExpectedPayouts, MoneyFiles, PayEvents } from './pages/PayEvents';
import type { ReactNode } from 'react';
import { settlementRows } from './bankRows';
import { dayOf } from './workMeta';
import { ROLES, DEFAULT_FLAGS, defaultSettings } from './store';
import { STAFF_ROLES } from './store';
import type { Settings, SettingsSection, Staff } from './store';
import { Icon, Logo } from './icons';
import { VibeMojiPicture } from './pages/VibeMojiPicture';
import { VIBEMOJI, VIBEMOJI_CATEGORIES, REACTIONS, vibemojiSvg } from './vibemoji';
import { SECTIONS, ALL_FEATURES } from './features';
import { PRD, PRD_GROUPS } from './prd';
import { NAV_GROUPS, HELP, HIDDEN_PAGES, TAB_OF, groupOf, loadFavs, saveFavs } from './nav';
import { matches, searches, noteSearch, saveSearch, clearSearches } from './adminFind';
import { STARTER, countOpen, keyWords, mostUsed, switchWords, switchFind, type About } from './easyAdmin';
import { V2_GROUPS, v2GroupOf } from './layoutV2Groups';
import { applyAdminMotion, wireClickMoments } from './motion';
import { wireTableCards } from './tableCards';
import { wirePressFeedback } from './pressFeedback';
import { closedNote } from './closedNote';
import { byTreeOrder, sectionOf } from './adminSections'; import { MENU14, MENU20, hasFolders } from './adminMenu14'; import { BrandDesk } from './pages/BrandDesk'; import { Tours } from './pages/Tours'; import { AccountLife } from './pages/AccountLife'; import { Governance } from './pages/Governance'; import { OpsDesk } from './pages/OpsDesk'; import { Taglines } from './pages/Taglines';   // owner decision 34: numbered sidebar (adminNav20, ON by default since 12 Dec)   // Admin Manager V2 (adminLayoutV2, OFF by default)
import { NEXT, NO_WHY, REPORT_NOTE, REPORT_PAGES } from './pageIntro';
import { keyInWords, nameSwitches, switchName } from './plainWords';
import { istToMs, msToIst } from './schedules';
import { stopNote, waitingStops } from './stopNote';
import { SignInProblems } from './pages/SignInProblems';
import { ApprovalPending, STAFF, api, useApi, useMore, login, loginMfa, ApiError, getToken, getUser, setSession, API_URL, uploadFile, requestCode, loginWithCode, SWITCHED_OFF, tryAllAgain, useLost } from './api';
import { forgetLost } from './lostReads';
import { PageGuard } from './PageGuard';
import { tagLike, was } from './settingsTag';
import { StaffGoogleButton } from './pages/StaffGoogle';
import { limitRows } from './limitRows';
import { MainSwitches } from './pages/MainSwitches';
import { HiddenParts, SwitchHere, TurnOn } from './TurnOn';
import { Enterprise } from './pages/Enterprise';
import { AdminPages, useHiddenPages } from './pages/AdminPages';
import { SHOW_IN_MENU } from './wayfinder'; import { FindHelper } from './pages/FindHelper';
import { AdminTour, startTour } from './pages/AdminTour';
import { PayoutAmount } from './pages/PayoutTax';
import type { ApiUser, Overview, MoneyNow, Report, ApiPayout, AuditMoreT, AuditRow, PrivacyReq, ApiAnnouncement, SearchResult, KV } from './api';
import { WorkLine, useUrgentFirst } from './pages/WorkMeta';
import { HeldVideo, heldFilter, useCalm } from './calmView';   // L1530 calm viewing for staff
// Admin speed (vl9, 21 Dec): pages used only by the page switch load when opened, not with the panel.
const ConnectionsDesk = lazy(() => import('./pages/ConnectionsDesk').then(m => ({ default: m.ConnectionsDesk })));
const KycDesk = lazy(() => import('./pages/KycDesk').then(m => ({ default: m.KycDesk })));
const AppFamily = lazy(() => import('./pages/AppFamily').then(m => ({ default: m.AppFamily })));
const WorkDesk = lazy(() => import('./pages/WorkDesk').then(m => ({ default: m.WorkDesk })));
const SettingsApprovals = lazy(() => import('./pages/SettingsApprovals').then(m => ({ default: m.SettingsApprovals })));
const TxMonitor = lazy(() => import('./pages/TxMonitor').then(m => ({ default: m.TxMonitor })));
const WorkPricing = lazy(() => import('./pages/WorkPricing').then(m => ({ default: m.WorkPricing })));
const AdsPricing = lazy(() => import('./pages/AdsPricing').then(m => ({ default: m.AdsPricing })));
const GamesDesk = lazy(() => import('./pages/GamesDesk').then(m => ({ default: m.GamesDesk })));
const Wayfinder = lazy(() => import('./pages/Wayfinder').then(m => ({ default: m.Wayfinder })));
const LearnRouteDesk = lazy(() => import('./pages/LearnRouteDesk').then(m => ({ default: m.LearnRouteDesk })));
const ExperimentLog = lazy(() => import('./pages/ExperimentLog').then(m => ({ default: m.ExperimentLog })));
const ShopDelivery = lazy(() => import('./pages/ShopDelivery').then(m => ({ default: m.ShopDelivery })));
const BookingsAll = lazy(() => import('./pages/BookingsAll').then(m => ({ default: m.BookingsAll })));
const ShopDispatch = lazy(() => import('./pages/ShopDispatch').then(m => ({ default: m.ShopDispatch })));
const EarlyAccess = lazy(() => import('./pages/EarlyAccess').then(m => ({ default: m.EarlyAccess })));
const SmartFilters = lazy(() => import('./pages/SmartFilters').then(m => ({ default: m.SmartFilters })));
const FilterManager = lazy(() => import('./pages/FilterManager').then(m => ({ default: m.FilterManager })));
const SwitchDesk = lazy(() => import('./pages/SwitchDesk').then(m => ({ default: m.SwitchDesk })));
const A11yDesk = lazy(() => import('./pages/A11yDesk').then(m => ({ default: m.A11yDesk })));
const PlaceLaunch = lazy(() => import('./pages/PlaceLaunch').then(m => ({ default: m.PlaceLaunch })));
const CommsCalendar = lazy(() => import('./pages/CommsCalendar').then(m => ({ default: m.CommsCalendar })));
const LaunchControl = lazy(() => import('./pages/LaunchControl').then(m => ({ default: m.LaunchControl })));
const MyDayPage = lazy(() => import('./pages/MyDay').then(m => ({ default: m.MyDayPage })));
const PeopleDesk = lazy(() => import('./pages/PeopleDesk').then(m => ({ default: m.PeopleDesk })));
const ShopDesk = lazy(() => import('./pages/ShopDesk').then(m => ({ default: m.ShopDesk })));
const ShopStarter = lazy(() => import('./pages/ShopStarter').then(m => ({ default: m.ShopStarter })));
const DailyChecksPage = lazy(() => import('./pages/DailyChecks').then(m => ({ default: m.DailyChecksPage })));
const GameRewards = lazy(() => import('./pages/GameRewards').then(m => ({ default: m.GameRewards })));
const FeatureSchedules = lazy(() => import('./pages/FeatureSchedules').then(m => ({ default: m.FeatureSchedules })));
const GlowDiscovery = lazy(() => import('./pages/GlowDiscovery').then(m => ({ default: m.GlowDiscovery })));
const StaffAccess = lazy(() => import('./pages/StaffAccess').then(m => ({ default: m.StaffAccess })));
const OwnRoles = lazy(() => import('./pages/OwnRoles').then(m => ({ default: m.OwnRoles })));
const LeadsDesk = lazy(() => import('./pages/LeadsDesk').then(m => ({ default: m.LeadsDesk })));
const TrustDesk = lazy(() => import('./pages/TrustDesk').then(m => ({ default: m.TrustDesk })));
const EmergencyDesk = lazy(() => import('./pages/EmergencyDesk').then(m => ({ default: m.EmergencyDesk })));
const LawfulRequests = lazy(() => import('./pages/LawfulRequests').then(m => ({ default: m.LawfulRequests })));
const SafetyDesk = lazy(() => import('./pages/SafetyDesk').then(m => ({ default: m.SafetyDesk })));
const ChildSafety = lazy(() => import('./pages/ChildSafety').then(m => ({ default: m.ChildSafety })));
const SafetyTools = lazy(() => import('./pages/SafetyTools').then(m => ({ default: m.SafetyTools })));
const WordRules = lazy(() => import('./pages/WordRules').then(m => ({ default: m.WordRules })));
const OpenWork = lazy(() => import('./pages/OpenWork').then(m => ({ default: m.OpenWork })));
const AccountTools = lazy(() => import('./pages/AccountTools').then(m => ({ default: m.AccountTools })));
const SystemCheck = lazy(() => import('./pages/SystemCheck').then(m => ({ default: m.SystemCheck })));
const FestivalThemes = lazy(() => import('./pages/FestivalThemes').then(m => ({ default: m.FestivalThemes })));
const NoticeWords = lazy(() => import('./pages/NoticeWords').then(m => ({ default: m.NoticeWords })));
const Coupons = lazy(() => import('./pages/Coupons').then(m => ({ default: m.Coupons })));
const Costs = lazy(() => import('./pages/Costs').then(m => ({ default: m.Costs })));
const AiModels = lazy(() => import('./pages/AiModels').then(m => ({ default: m.AiModels })));
const ModelsEngines = lazy(() => import('./pages/ModelsEngines').then(m => ({ default: m.ModelsEngines })));
const SettingsHealth = lazy(() => import('./pages/SettingsHealth').then(m => ({ default: m.SettingsHealth })));
const CallsDesk = lazy(() => import('./pages/CallsDesk').then(m => ({ default: m.CallsDesk })));
const SafetyRules = lazy(() => import('./pages/SafetyRules').then(m => ({ default: m.SafetyRules })));
const SubscriptionsDesk = lazy(() => import('./pages/SubscriptionsDesk').then(m => ({ default: m.SubscriptionsDesk })));
const TaxDesk = lazy(() => import('./pages/TaxDesk').then(m => ({ default: m.TaxDesk })));
const AccessDesk = lazy(() => import('./pages/AccessDesk').then(m => ({ default: m.AccessDesk })));
const SpecialDesk = lazy(() => import('./pages/SpecialDesk').then(m => ({ default: m.SpecialDesk })));
const TeamDesk = lazy(() => import('./pages/TeamDesk').then(m => ({ default: m.TeamDesk })));
const RjiAi = lazy(() => import('./pages/RjiAi').then(m => ({ default: m.RjiAi })));
const BurnRate = lazy(() => import('./pages/BurnRate').then(m => ({ default: m.BurnRate })));
const Payments = lazy(() => import('./pages/Payments').then(m => ({ default: m.Payments })));
const JoiningFees = lazy(() => import('./pages/JoiningFees').then(m => ({ default: m.JoiningFees })));
const PublicWebsite = lazy(() => import('./pages/PublicWebsite').then(m => ({ default: m.PublicWebsite })));
const ProfessionCertificates = lazy(() => import('./pages/ProfessionCertificates').then(m => ({ default: m.ProfessionCertificates })));
const StudioAdmin = lazy(() => import('./pages/StudioAdmin').then(m => ({ default: m.StudioAdmin })));
const ControlTower = lazy(() => import('./pages/ControlTower').then(m => ({ default: m.ControlTower })));
const PostDesk = lazy(() => import('./pages/PostDesk').then(m => ({ default: m.PostDesk })));
const SettingsRegistry = lazy(() => import('./pages/SettingsRegistry').then(m => ({ default: m.SettingsRegistry })));
const OneTapDesk = lazy(() => import('./pages/OneTapDesk').then(m => ({ default: m.OneTapDesk })));
const ThemeModeration = lazy(() => import('./pages/ThemeModeration').then(m => ({ default: m.ThemeModeration })));
const PrivacyControls = lazy(() => import('./pages/PrivacyControls').then(m => ({ default: m.PrivacyControls })));
const PromotionCentre = lazy(() => import('./pages/PromotionCentre').then(m => ({ default: m.PromotionCentre })));
const HelpCentre = lazy(() => import('./pages/HelpCentre').then(m => ({ default: m.HelpCentre })));
const SupportDesk = lazy(() => import('./pages/SupportDesk').then(m => ({ default: m.SupportDesk })));
const CompliancePage = lazy(() => import('./pages/OpsCentre').then(m => ({ default: m.CompliancePage })));
const PulsePage = lazy(() => import('./pages/OpsCentre').then(m => ({ default: m.PulsePage })));
const CreatorDeskPage = lazy(() => import('./pages/OpsCentre').then(m => ({ default: m.CreatorDeskPage })));
const CampaignDeskPage = lazy(() => import('./pages/OpsCentre').then(m => ({ default: m.CampaignDeskPage })));
const HoodDeskPage = lazy(() => import('./pages/OpsCentre').then(m => ({ default: m.HoodDeskPage })));
const MediaPresets = lazy(() => import('./pages/MediaPresets').then(m => ({ default: m.MediaPresets })));
const Catalog10k = lazy(() => import('./pages/Catalog10k').then(m => ({ default: m.Catalog10k })));
const GrievanceDesk = lazy(() => import('./pages/GrievanceDesk').then(m => ({ default: m.GrievanceDesk })));
const FreeAds = lazy(() => import('./pages/FreeAds').then(m => ({ default: m.FreeAds })));
const MoreControls = lazy(() => import('./pages/MoreControls').then(m => ({ default: m.MoreControls })));
const HandyDesk = lazy(() => import('./pages/HandyDesk').then(m => ({ default: m.HandyDesk })));
const OtherApps = lazy(() => import('./pages/OtherApps').then(m => ({ default: m.OtherApps })));
const MadeByPeople = lazy(() => import('./pages/MadeByPeople').then(m => ({ default: m.MadeByPeople })));
const SmartRules = lazy(() => import('./pages/SmartRules').then(m => ({ default: m.SmartRules })));
const SkyDesk = lazy(() => import('./pages/SkyDesk').then(m => ({ default: m.SkyDesk })));
const IdeaBoard = lazy(() => import('./pages/IdeaBoard').then(m => ({ default: m.IdeaBoard })));
const LegalDesk = lazy(() => import('./pages/LegalDesk').then(m => ({ default: m.LegalDesk })));
const CompanyLegal = lazy(() => import('./pages/CompanyLegal').then(m => ({ default: m.CompanyLegal })));
const AddonDesk = lazy(() => import('./pages/AddonDesk').then(m => ({ default: m.AddonDesk })));
const ChatMoodDesk = lazy(() => import('./pages/ChatMoodDesk').then(m => ({ default: m.ChatMoodDesk })));      // owner 26 Dec: Chat moods and effects, #/chatmoods (chatMoodSet / chatSendFx / chatRoomMood)
const DisputesPage = lazy(() => import('./pages/Disputes').then(m => ({ default: m.DisputesPage })));
const GeoIndia = lazy(() => import('./pages/GeoIndia').then(m => ({ default: m.GeoIndia })));
const BadgeDesk = lazy(() => import('./pages/BadgeDesk').then(m => ({ default: m.BadgeDesk })));
const GlowTools = lazy(() => import('./pages/GlowTools').then(m => ({ default: m.GlowTools })));
const MotionGraphics = lazy(() => import('./pages/MotionGraphics').then(m => ({ default: m.MotionGraphics })));
const EffectsDesk = lazy(() => import('./pages/EffectsDesk').then(m => ({ default: m.EffectsDesk })));   // effects engine (owner yes 26 Dec)
const EnginesDesk = lazy(() => import('./pages/EnginesDesk').then(m => ({ default: m.EnginesDesk })));   // the 36 social engines (owner, 26 Dec)
const VibeMarks = lazy(() => import('./pages/VibeMarks').then(m => ({ default: m.VibeMarks })));
const StickerPacks = lazy(() => import('./pages/StickerPacks').then(m => ({ default: m.StickerPacks })));
const HookTemplatesPage = lazy(() => import('./pages/HookTemplates').then(m => ({ default: m.HookTemplatesPage })));
const AppearancePage = lazy(() => import('./pages/Appearance').then(m => ({ default: m.AppearancePage })));
const RegionalTrends = lazy(() => import('./pages/RegionalTrends').then(m => ({ default: m.RegionalTrends })));
const FeedSearch = lazy(() => import('./pages/FeedSearch').then(m => ({ default: m.FeedSearch })));
const RightsRegistry = lazy(() => import('./pages/RightsRegistry').then(m => ({ default: m.RightsRegistry })));
const UploadRights = lazy(() => import('./pages/UploadRights').then(m => ({ default: m.UploadRights })));
const AdsDesk = lazy(() => import('./pages/AdsDesk').then(m => ({ default: m.AdsDesk })));
const BizApiDesk = lazy(() => import('./pages/BizApiDesk').then(m => ({ default: m.BizApiDesk })));
const SitesDesk = lazy(() => import('./pages/SitesDesk').then(m => ({ default: m.SitesDesk })));
const PromoLinks = lazy(() => import('./pages/PromoLinks').then(m => ({ default: m.PromoLinks })));
const AssessmentItems = lazy(() => import('./pages/AssessmentItems').then(m => ({ default: m.AssessmentItems })));
const ReachOverview = lazy(() => import('./pages/ReachOverview').then(m => ({ default: m.ReachOverview })));
const CreatorRewardsCard = lazy(() => import('./pages/CreatorRewardsCard').then(m => ({ default: m.CreatorRewardsCard })));
const MonetizationEligibility = lazy(() => import('./pages/MonetizationEligibility').then(m => ({ default: m.MonetizationEligibility })));
const BrandBooks = lazy(() => import('./pages/BrandBooks').then(m => ({ default: m.BrandBooks })));
const BoostsDesk = lazy(() => import('./pages/BoostsDesk').then(m => ({ default: m.BoostsDesk })));
const AllKeys = lazy(() => import('./pages/AllKeys').then(m => ({ default: m.AllKeys })));
const MediaCdn = lazy(() => import('./pages/MediaCdn').then(m => ({ default: m.MediaCdn })));
const UserAppSettingsPage = lazy(() => import('./pages/UserAppSettings').then(m => ({ default: m.UserAppSettingsPage })));
const AllSwitchesPage = lazy(() => import('./pages/UserAppSettings').then(m => ({ default: m.AllSwitchesPage })));
const SectionsPage = lazy(() => import('./pages/Sections').then(m => ({ default: m.SectionsPage })));
const BiPage = lazy(() => import('./pages/BiPage').then(m => ({ default: m.BiPage })));
const SoundsPage = lazy(() => import('./pages/Sounds').then(m => ({ default: m.SoundsPage })));
const PinningPage = lazy(() => import('./pages/Pinning').then(m => ({ default: m.PinningPage })));
const PhonesTriedPage = lazy(() => import('./pages/PhonesTried').then(m => ({ default: m.PhonesTriedPage })));
const WordCardsPage = lazy(() => import('./pages/WordCards').then(m => ({ default: m.WordCardsPage })));
const CampusCollegesPage = lazy(() => import('./pages/CampusColleges').then(m => ({ default: m.CampusCollegesPage })));
const MatchVibesPage = lazy(() => import('./pages/MatchVibes').then(m => ({ default: m.MatchVibesPage })));
const ReportShots = lazy(() => import('./pages/CheckCards').then(m => ({ default: m.ReportShots })));
const MomentsSettingsPage = lazy(() => import('./pages/MomentsSettings').then(m => ({ default: m.MomentsSettingsPage })));
const OnboardingArtPage = lazy(() => import('./pages/OnboardingArt').then(m => ({ default: m.OnboardingArtPage })));
const GifReviewPage = lazy(() => import('./pages/GifReview').then(m => ({ default: m.GifReviewPage })));
const ConnectPage = lazy(() => import('./pages/ConnectPage').then(m => ({ default: m.ConnectPage })));
const StatusNoticesPage = lazy(() => import('./pages/StatusNotices').then(m => ({ default: m.StatusNoticesPage })));
const AppFeedbackPage = lazy(() => import('./pages/AppFeedback').then(m => ({ default: m.AppFeedbackPage })));
const EarnBooksPage = lazy(() => import('./pages/EarnBooks').then(m => ({ default: m.EarnBooksPage })));
const ChannelsPage = lazy(() => import('./pages/Channels').then(m => ({ default: m.ChannelsPage })));
const LocationPage = lazy(() => import('./pages/Location').then(m => ({ default: m.LocationPage })));
const VibeMapPage = lazy(() => import('./pages/VibeMap').then(m => ({ default: m.VibeMapPage })));
const TravelPage = lazy(() => import('./pages/Travel').then(m => ({ default: m.TravelPage })));
const MakerPage = lazy(() => import('./pages/Maker').then(m => ({ default: m.MakerPage })));
const VitalsPage = lazy(() => import('./pages/Vitals').then(m => ({ default: m.VitalsPage })));
const WebPropertiesPage = lazy(() => import('./pages/WebProperties').then(m => ({ default: m.WebPropertiesPage })));
const PriceComparePage = lazy(() => import('./pages/PriceCompare').then(m => ({ default: m.PriceComparePage })));
const MarketingPlansPage = lazy(() => import('./pages/MarketingPlans').then(m => ({ default: m.MarketingPlansPage })));
const SettingsTools = lazy(() => import('./pages/SettingsTools').then(m => ({ default: m.SettingsTools })));
const SimplePlaces = lazy(() => import('./pages/SimplePlaces').then(m => ({ default: m.SimplePlaces })));
const ModuleRules = lazy(() => import('./pages/ModuleRules').then(m => ({ default: m.ModuleRules })));


export const PAGES = [  // one page per line: new pages are new lines, so parallel PRs merge cleanly
  ['dashboard', 'Main dashboard'],
  ['wayfinder', 'Learn Route'],      // how to get to any page of this panel (owner 23 Dec); the courses page is learnroute
  ['users', 'People'],
  ['moderation', 'Reports to review'],
  ['connections', 'Friends & Connections'],
  ['payouts', 'Payouts'],
  ['health', 'System health'],
  ['costs', 'What LoopVib costs'],
  ['flags', 'Emergency stops'],
  ['pinning', 'Certificate pinning'],
  ['phonestried', 'Phones we tried'],
  ['audit', 'Change history'],
  ['privacy', 'Privacy Desk'],
  ['retention', 'Retention'],
  ['abuse', 'Spam control'],
  ['appeals', 'Appeals'],
  ['scan', 'Safety scan queue'],
  ['incidents', 'Incidents'],
  ['extras', 'Extras'],
  ['addondesk', 'Add-ons desk'],
  ['ideas', 'Ideas'],
  ['handydesk', 'Handy answers'],
  ['otherapps', 'Other apps and town help'],
  ['morecontrols', 'More controls'],
  ['madebypeople', 'What people make'],
  ['smartrules', 'What if, if-then, busy times'],
  ['skydesk', 'Weather and warnings'],
  ['legaldesk', 'Business name & documents'],
  ['companylegal', 'Company & legal details'],
  ['revenue', 'Revenue'],
  ['analytics', 'Analytics'],
  ['peopledesk', 'People and money'],
  ['branddesk', 'Brands'],
  ['tours', 'Tours'],
  ['accountlife', 'Account states'],
  ['governance', 'Admin overview'],
  ['opsdesk', 'Ops desk'],
  ['taglines', 'Taglines'],
  ['mediacdn', 'Media CDN'],
  ['bi', 'Business reports'],
  ['trends', 'Trends by region'],
  ['feedsearch', 'Feed & Search'],
  ['sounds', 'Sound Library'],
  ['wordcards', 'Word cards'],
  ['campus', 'Campus colleges'],
  ['matchvibes', 'Match Vibes'],
  ['moments', 'Zaps / Sparks'],
  ['obart', 'Onboarding Art'],
  ['gifs', 'GIF Review'],
  ['connect', 'Vibe Connect'],
  ['statusnotices', 'Status page'],
  ['appfeedback', 'App Feedback'],
  ['location', 'Map and location'],
  ['travel', 'Places and travel'],
  ['vibemap', 'VibeMap control centre'],
  ['maker', 'Design and Story maker'],
  ['announcements', 'Announcements'],
  ['campaigns', 'Campaigns'],
  ['roles', 'Roles and permissions'],
  ['staffaccess', 'Staff Access Limits'],
  ['navigation', 'App navigation'],
  ['blueprint', 'Blueprint'],
  ['appearance', 'Appearance'],
  ['presets', 'Filter Presets'],
  ['catalog10k', 'Feature catalogue'],
  ['userapp', 'App settings for people'],
  ['switches', 'All switches'],
  ['schedules', 'Scheduled switches'],
  ['discovery', 'Glow Discovery Limits'],
  ['moods', 'Moods'],
  ['workdesk', 'Work Desk'],
  ['leads', 'Leads'],
  ['trustdesk', 'Trust & Seals'],
  ['emergency', 'Emergency Info Access'],
  ['lawful', 'Lawful Requests'],
  ['safetydesk', 'Safety Alerts & Rules'],
  ['childsafety', 'Child Safety'],
  ['safetytools', 'Livelane, Sign-ups & Labels'],
  ['wordrules', 'Word Lists & Limits'],
  ['openwork', 'Open Work'],
  ['accounttools', 'Account Tools'],
  ['commission', 'Creator Shares'],
  ['systemcheck', 'App quality check'],
  ['breaches', 'Personal-Data Breaches'],
  ['professioncerts', 'Certificates by profession'],
  ['publicwebsite', 'Public website'],
  ['accessdesk', 'Access & Credits'],
  ['special', 'Special Accounts'],
  ['team', 'Our team'],
  ['joinfees', 'Joining and fees'],
  ['rjiai', 'RAJI'],
  ['subsdesk', 'Subscriptions'],
  ['safetyrules', 'Blocked content'],
  ['callsdesk', 'Call switches'],
  ['festivals', 'Festival themes'],
  ['noticewords', 'Notice wording'],
  ['aimodels', 'AI models'],
  ['modelsengines', 'Models and engines'],
  ['coupons', 'Coupon codes'],
  ['personbilling', 'One person’s billing'],
  ['settingshealth', 'Settings health'],
  ['studioadmin', 'Studio Tools'],
  ['controltower', 'Reach control'],
  ['postdesk', 'Post desk'],
  ['settingsregistry', 'All user settings'],
  ['onetap', 'OneTap Orders'],
  ['themesmod', 'Shared Themes'],
  ['gamesdesk', 'Games'],
  ['smartfilters', 'Smart Filters'],
  ['filtermanager', 'Filter Manager'],
  ['launch', 'Launch control'],
  ['switchdesk', 'Switch desk'],
  ['a11y', 'Accessibility'],
  ['sitesdesk', 'LoopVib Sites'],
  ['placelaunch', 'City and state launch'],
  ['commscal', 'Messages calendar'],
  ['settingstools', 'Settings tools'],
  ['enterprise', 'Enterprise'],
  ['simpleplaces', 'Simple app: Home and Tools'],
  ['myday', 'My Day'],
  ['dailychecks', 'Daily checks'],
  ['gamerewards', 'Game Rewards'],
  ['competitions', 'Competitions'],
  ['internships', 'Internships'],
  ['privacyctl', 'Privacy Controls'],
  ['sections', 'Screen sections'],
  ['screens', 'Screen switches'],
  ['limits', 'Limits and groups'],
  ['zones', 'Zones'],
  ['websites', 'Websites'],
  ['compare', 'Price Comparison'],
  ['mktplans', 'Marketing Plans'],
  ['geo', 'India locations'],
  ['slabs', 'Creator tiers'],
  ['languages', 'Languages'],
  ['i18n', 'Translations'],
  ['preview', 'Preview as a person'],
  ['otp', 'Sign-in problems and codes'],
  ['identity', 'Identity checks'],
  ['chat', 'Hush & Hoods'],
  ['channels', 'Channels'],
  ['realtime', 'Live connections'],
  ['render', 'Video processing queue'],
  ['calls', 'Call log'],
  ['push', 'Push notifications'],
  ['e2ee', 'Chat encryption'],
  ['finance', 'Finance Centre'],
  ['workpricing', 'All prices (price book)'],
  ['adspricing', 'Ad prices and rates'],
  ['freeads', 'Free ads and ad rules'],
  ['sparkboost', 'Spark Boost'],
  ['adsdesk', 'Ads Desk'],
  ['bizapi', 'Business API'],
  ['promolinks', 'Short links'],
  ['assessq', 'Assessment Questions'],
  ['learnroute', 'Learn Route listings'],
  ['explog', 'Experiment Log'],
  ['shopdelivery', 'Shop Delivery'],
  ['shopdispatch', 'Dispatch Desk'],
  ['bookall', 'Bookings, food and rides'],
  ['shop', 'Shop'],
  ['earlyaccess', 'Early Access'],
  ['reach', 'Vibe Reach'],
  ['monetization', 'Earning eligibility'],
  ['creatorincome', 'Creators’ income'],
  ['brandbooks', 'Books of our brands'],
  ['promocentre', 'Promotion Centre'],
  ['approvals', 'Approvals'],
  ['settingsapprovals', 'Settings Approvals'],
  ['txmon', 'Payment monitor'],
  ['taxdesk', 'GST & invoices'],
  ['kyc', 'Payout identity checks (KYC)'],
  ['cashflow', 'Cashflow'],
  ['refunds', 'Refunds'],
  ['disputes', 'Disputes'],
  ['recon', 'Match payments'],
  ['earn', 'Earn & Books'],
  ['money', 'Money switches'],
  ['myupi', 'Payments'],
  ['burnrate', 'Burn Rate'],
  ['paymethods', 'Ways to pay'],
  ['badges', 'Badge Desk'],
  ['glowtools', 'Glow staff tools'],
  ['motion', 'Motion & Graphics'],
  ['effects', 'Effects'],
  ['socialengines', 'Social engines'],
  ['vibemarks', 'Vibe Marks'],
  ['stickerpacks', 'Sticker packs'],
  ['hooks', 'Hook Templates'],
  ['plans', 'Plans and prices'],
  ['countries', 'Country pricing'],
  ['boosts', 'Boosts'],
  ['stash', 'Stash'],
  ['plugs', 'Plugs'],
  ['allkeys', 'All Keys'],
  ['promos', 'Promos'],
  ['appfamily', 'Our Apps'],
  ['uploads', 'Uploads'],
  ['pages', 'Page Studio'],
  ['blog', 'The Loopdown / Fresh Wire'],
  ['reviews', 'Reviews Desk'],
  ['speakup', 'Speak Up Desk'],
  ['grievance', 'Grievance Desk'],
  ['helpcentre', 'Help Centre'],
  ['supportdesk', 'Support desk'],
  ['compliance', 'Compliance'],
  ['pulse', 'Vibe Pulse'],
  ['creators', 'Creator Desk'],
  ['creatordeals', 'Creator campaigns'],
  ['hooddesk', 'Hood Desk'],
  ['copyright', 'Copyright Desk'],
  ['rights', 'Rights Registry'],
  ['uploadrights', 'Upload Rights'],
  ['stickers', 'Sticker Watch'],
  ['settings', 'General settings'],
  ['emoji', 'VibeMoji Vault'],
  ['chatmoods', 'Chat moods and effects'],
  ['features', 'Trendcheck'],
  ['search', 'Search'],
  ['learn', 'Admin help'],
] as const;
/** Permission each admin page needs (read). Pages not listed are open to every staff role. Mirrors the server's perm() checks. */
const PAGE_PERM: Partial<Record<string, string>> = {  // one entry per line
  appfamily: 'marketing.read',
  shopdispatch: 'shop_drivers.read',
  effects: 'config.read',
  users: 'users.read',
  catalog10k: 'config.read',
  websites: 'config.read',
  workdesk: 'moderation.read',
  moderation: 'moderation.read',
  connections: 'moderation.read',
  payouts: 'payouts.read',
  kyc: 'finance.read',
  workpricing: 'finance.read',
  adspricing: 'finance.read',
  freeads: 'adreview.read',
  approvals: 'finance.read|income_rules.write|income_rates.write|income_adjust.write|income_approve.write',
  txmon: 'finance.read',
  taxdesk: 'finance.read',
  adsdesk: 'finance.read|adreview.read',      // either one
  promolinks: 'marketing.read',
  bizapi: 'config.read',
  assessq: 'content.read',
  learnroute: 'content.read',
  explog: 'config.read',
  shopdelivery: 'config.read',
  bookall: 'shop_stores.read|shop_help.read|shop_drivers.read|config.read|support.read',
  shop: 'config.read|shop_stores.read|shop_drivers.read|shop_money.read|shop_help.read',
  earlyaccess: 'config.read',
  reach: 'marketing.read',
  monetization: 'finance.read',
  brandbooks: 'finance.read',
  creatorincome: 'income_rules.read|income_rates.read|income_review.read|income_approve.read|income_fraud.read|income_reports.read',
  sparkboost: 'marketing.read',
  flags: 'config.read',
  pinning: 'security.read',
  phonestried: 'security.read',
  gamesdesk: 'config.read',
  smartfilters: 'config.read',
  filtermanager: 'config.read',
  launch: 'config.read',
  switchdesk: 'config.read',
  a11y: 'config.read',
  sitesdesk: 'moderation.read',
  placelaunch: 'config.read',
  commscal: 'content.read',
  settingstools: 'config.read',
  enterprise: 'marketing.read',
  simpleplaces: 'config.read',
  myday: 'config.read',
  peopledesk: 'analytics.read',
  branddesk: 'marketing.read',
  tours: 'config.read',
  accountlife: 'users.read',
  governance: 'roles.read',
  opsdesk: 'users.read',
  taglines: 'config.read',
  mediacdn: 'config.read',
  dailychecks: 'audit.read',
  settingsapprovals: 'config.read',
  gamerewards: 'finance.read',
  competitions: 'config.read',
  internships: 'users.read',
  privacyctl: 'config.read',
  audit: 'audit.read',
  privacy: 'privacy.read',
  retention: 'privacy.read',
  abuse: 'moderation.read',
  appeals: 'moderation.read',
  scan: 'moderation.read',
  incidents: 'moderation.read',
  extras: 'moderation.read',
  addondesk: 'moderation.read',
  ideas: 'support.read',
  handydesk: 'config.read',
  otherapps: 'config.read',
  morecontrols: 'config.read',
  madebypeople: 'moderation.read',
  smartrules: 'config.read',
  skydesk: 'config.read',
  legaldesk: 'privacy.read',
  companylegal: 'config.read',
  revenue: 'finance.read',
  announcements: 'content.read',
  promocentre: 'marketing.read',
  campaigns: 'marketing.read',
  roles: 'roles.read',
  staffaccess: 'security.read',
  blueprint: 'config.read',
  navigation: 'config.read',
  appearance: 'config.read',
  presets: 'config.read',
  userapp: 'config.read',
  sections: 'config.read',
  switches: 'config.read',
  schedules: 'config.read',
  discovery: 'config.read',
  moods: 'config.read|moderation.read',
  compare: 'marketing.read',
  mktplans: 'marketing.read',
  leads: 'finance.read',
  trustdesk: 'trust_docs.read',
  safetydesk: 'moderation.read',
  lawful: 'security.read',      // as the server (lawful_requests.py SEC = perm("security")); approving and releasing need a second security admin + step-up there
  childsafety: 'moderation.read',
  breaches: 'privacy.read',
  commission: 'finance.read',
  professioncerts: 'trust_docs.read',
  publicwebsite: 'config.read',
  accessdesk: 'config.read',
  special: 'users.read',
  team: 'staff_people.read|finance.write',
  joinfees: 'joining.read',
  rjiai: 'config.read',
  subsdesk: 'finance.read',
  safetyrules: 'moderation.read',
  callsdesk: 'config.read',
  festivals: 'config.read',
  noticewords: 'config.read',
  aimodels: 'config.read',
  modelsengines: 'config.read',
  coupons: 'finance.read',
  personbilling: 'finance.read',
  settingshealth: 'config.read',
  studioadmin: 'config.read',
  settingsregistry: 'config.read',      // R168: saving asks config.write on the server; counts ask analytics.read
  postdesk: 'moderation.read',      // R94 AD3: browsing; taking down asks moderation on the server
  controltower: 'adreview.read',      // the server asks perm("adreview"): read on GET
  emergency: 'users.read',   // as the server (emergency.py STAFF = perm("users")); approving needs a Super admin who isn't the asker
  onetap: 'support.read',
  themesmod: 'moderation.read',
  screens: 'config.read',
  limits: 'config.read',
  zones: 'config.read',
  geo: 'config.read',
  slabs: 'config.read',
  languages: 'config.read',
  i18n: 'languages.read',
  preview: 'config.read',
  otp: 'security.read',
  identity: 'security.read',
  chat: 'security.read',
  realtime: 'ops.read',
  render: 'ops.read',
  calls: 'ops.read',
  push: 'ops.read',
  e2ee: 'security.read',
  finance: 'finance.read',
  cashflow: 'finance.read',
  refunds: 'refunds.read',
  disputes: 'finance.read',
  recon: 'finance.read',
  earn: 'finance.read',
  channels: 'moderation.read',
  analytics: 'analytics.read',
  bi: 'analytics.read',
  trends: 'analytics.read',
  feedsearch: 'config.read',
  sounds: 'content.read',
  wordcards: 'content.read',
  campus: 'content.read',
  matchvibes: 'content.read',
  moments: 'config.read',
  obart: 'content.read',
  gifs: 'content.read',
  connect: 'config.read',
  statusnotices: 'ops.read',
  appfeedback: 'analytics.read',
  location: 'privacy.read',
  travel: 'config.read',
  vibemap: 'config.read',
  maker: 'config.read',
  copyright: 'moderation.read',
  rights: 'rights.read',
  uploadrights: 'rights.read',
  stickers: 'moderation.read',
  money: 'finance.read',
  myupi: 'finance.read',
  burnrate: 'finance.read',
  paymethods: 'finance.read',
  badges: 'users.read',
  glowtools: 'config.read',
  motion: 'config.read',
  socialengines: 'config.read',
  vibemarks: 'config.read',
  stickerpacks: 'config.read',
  hooks: 'config.read',
  plans: 'finance.read',
  countries: 'finance.read',
  boosts: 'marketing.read',
  stash: 'finance.read',
  plugs: 'config.read',
  allkeys: 'config.read',
  promos: 'marketing.read',
  uploads: 'ops.read',
  pages: 'content.read',
  blog: 'content.read',
  reviews: 'moderation.read',
  speakup: 'support.read',
  grievance: 'support.read',
  helpcentre: 'content.read',
  supportdesk: 'support.read',
  compliance: 'privacy.read',
  pulse: 'analytics.read',
  creators: 'users.read',
  creatordeals: 'campaigns.read',      // the Brand Manager's own desk: creator campaigns and agency links
  hooddesk: 'moderation.read',
  settings: 'config.read',
  emoji: 'config.read',
  chatmoods: 'config.read',
  search: 'users.read',
  health: 'ops.read',
  costs: 'finance.read',
};
/** Does this staff member's role include a permission? A page asks only for what the role may read, so the rest of it still works. */
export const useMay = () => { const p = useContext(PermCtx)?.perms; return (k: string) => !!p?.includes(k); };
function CreatorIncome() { return <IncomeDesk may={useMay()} />; }
type Slug = typeof PAGES[number][0];

const inr = (n: number) => '₹' + n.toLocaleString('en-IN', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
const when = (t: string | number) => new Date(t).toLocaleString('en-IN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' }) + ' IST';
const cap = (r: string) => r.charAt(0).toUpperCase() + r.slice(1);

type Route = { slug: Slug; sub: string; q: string };
function parseHash(): Route {
  const raw = location.hash.replace(/^#\/?/, '');
  const [path, qs = ''] = raw.split('?');
  const [h0, sub = ''] = path.split('/'); const h = h0 === 'themes' ? 'appearance' : h0;   // Skyline ON (owner 12 Dec): Theme Studio is gone; an old link opens Appearance
  const slug = (PAGES.some(p => p[0] === h) && !HIDDEN_PAGES.includes(h) ? h : 'dashboard') as Slug;
  return { slug, sub, q: new URLSearchParams(qs).get('q') ?? '' };
}
function useHash(): Route {
  const [r, setR] = useState(parseHash);
  useEffect(() => { const f = () => setR(parseHash()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  return r;
}
const RouteCtx = createContext<Route>({ slug: 'dashboard', sub: '', q: '' });
const ToastCtx = createContext<(m: string) => void>(() => {});

/** Run a mutation, toast the result (or the server's error), then refetch. */
/** The look of the panel for this staff member: light, dark or glass (looks.css). */
function LookPicker() {
  const id = getUser()?.id; const [look, setLook] = useState(() => readLook(id));
  useEffect(() => { applyLook(readLook(id)); setLook(readLook(id)); }, [id]);
  return <select className="lookpick" aria-label="Look of the admin panel" title="Look" value={look} onChange={e => { const l = lookOf(e.target.value); saveLook(id, l); setLook(l); }}>{LOOKS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>;
}

function useAct() {
  const toast = useContext(ToastCtx);
  const [busy, setBusy] = useState(false);
  const run = async <T,>(fn: () => Promise<T>, ok?: string, after?: (r: T) => void) => {
    setBusy(true);
    try { const r = await fn(); if (ok) toast(ok); after?.(r); return r; }
    catch (e) { toast(e instanceof ApprovalPending ? (e as Error).message : 'Error: ' + (e as Error).message); return undefined; }   // waiting for a second person is not a fault
    finally { setBusy(false); }
  };
  return { run, busy };
}

/* ---------- primitives ---------- */
const Demo = () => <span className="demo">Demo data</span>;
const LivePill = () => <Pill tone="violet">Live data</Pill>;
function Card({ title, extra, children, className = '' }: { title?: string; extra?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={'card ' + className}>{title && <header className="card-h"><h3>{title}</h3>{extra}</header>}{tablesWithColumns(children)}</section>;
}
/** UX 57: every number says what it counts: help= in place, else this page's line in numberHelp.ts. */
function Kpi({ label, value, sub, tone, help }: { label: string; value: string; sub?: string; tone?: string; help?: string }) {
  const what = help ?? numberHelp(pageOf(location.hash), label);
  return <div className={'kpi ' + (tone ?? '')}><span className="kpi-l">{label}{what ? <details className="kpihelp"><summary aria-label={`What “${label}” means`}>?</summary><small>{what}</small></details> : null}</span><strong>{value}</strong>{sub && <span className="kpi-s">{sub}</span>}</div>;
}
const Pill = ({ tone, children }: { tone: string; children: ReactNode }) => <span className={'pill ' + tone}>{typeof children === 'string' ? codeWord(children) : children}</span>;   // a code from the server is shown as a word
const Toggle = ({ on, onClick, danger, label, disabled }: { on: boolean; onClick: () => void; danger?: boolean; label: string; disabled?: boolean }) =>
  <span className="tgw"><em aria-hidden="true">{on ? 'ON' : 'OFF'}</em><button role="switch" aria-checked={on} aria-label={label} disabled={disabled} className={'tg' + (on ? ' on' : '') + (danger ? ' danger' : '')} onClick={onClick}><i /></button></span>;
const statusTone: Record<string, string> = { pending: 'amber', pending_review: 'amber', open: 'amber', review: 'amber', approved: 'mint', completed: 'mint', fulfilled: 'mint', paid: 'mint', cleared: 'mint', removed: 'red', rejected: 'red', suspended: 'red', escalated: 'violet' };
const St = ({ v }: { v: string }) => <Pill tone={statusTone[v] ?? 'gray'}>{v}</Pill>;
const NotReady = ({ children }: { children: ReactNode }) => <div className="notready"><Icon name="key" size={16} /><span>{children}</span></div>;
function ApiErr({ msg, retry, off }: { msg: string; retry?: () => void; off?: string | null }) {
  if (off) return <Card><TurnOn k={off} then={retry} /></Card>;      // a part that is off: its switch, in this place
  if (msg === SWITCHED_OFF) return <Card><b>Switched off</b><p className="muted">{msg}</p><a className="btn sm ghost" href="#/switchdesk">Open Switch desk</a></Card>;      // a part that is off is not a fault: no red box, no Retry
  return <Card className="apierr"><b>This could not be loaded</b><div className="errbox">{msg}</div>
    {retry && <button className="btn sm ghost" onClick={() => { retry(); tryAllAgain(); }}>Try again</button>}</Card>;
}
/** The page could not read everything: one line at the top with one "Try again" for all of it. Hidden where a card of the page has that button itself (.lostline in index.css). */
function LostLine({ held, openAgain }: { held: boolean; openAgain: () => void }) {
  if (!useLost()) return null;
  return <div className="notready lostline" role="alert"><span className="grow">{held ? 'Some parts are still missing. What you typed is still here; opening the page again clears it.' : 'Some parts of this page could not be loaded.'}</span>
    <button className="btn sm ghost" onClick={held ? openAgain : tryAllAgain}>{held ? 'Open the page again' : 'Try again'}</button></div>;
}
type Res<T> = { data: T | null; error: string | null; off?: string | null; loading: boolean; reload: () => void };
/** Render children only when every resource loaded; otherwise an error or loading state. */
function Gate({ rs, children }: { rs: Res<unknown>[]; children: () => ReactNode }) {
  const err = rs.find(r => r.error);
  if (err) return <ApiErr msg={err.error!} off={err.off} retry={() => rs.forEach(r => r.reload())} />;
  if (rs.some(r => r.data === null)) return <p className="loading">Loading…</p>;
  return <>{tablesWithColumns(children())}</>;
}
const kvPut = (ns: string, key: string, value: unknown) => api(`/admin/kv/${ns}/${encodeURIComponent(key)}`, { method: 'PUT', body: value });
const useKv = <T,>(ns: string) => useApi<KV<T>>(`/admin/kv/${ns}`);
const useSettings = () => {
  const r = useKv<unknown>('settings');
  const merged = r.data ? Object.fromEntries((Object.keys(defaultSettings) as SettingsSection[]).map(k => [k, { ...defaultSettings[k], ...((r.data![k] as object) ?? {}) }])) as unknown as Settings : null;
  return { ...r, settings: merged };
};

function LineChart({ data, labels }: { data: number[]; labels: string[] }) {
  const W = 640, H = 200, pad = 28, max = Math.max(1, ...data) * 1.15;
  const pts = data.map((v, i) => [pad + (i * (W - pad * 2)) / (data.length - 1), H - pad - (v / max) * (H - pad * 2)]);
  const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Active accounts per day">
      <defs>
        <linearGradient id="cg" x1="0" x2="1"><stop offset="0" stopColor="#5B4CF5" /><stop offset=".6" stopColor="#5B4CF5" /><stop offset="1" stopColor="#5B4CF5" /></linearGradient>
        <linearGradient id="cf" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#5B4CF5" stopOpacity=".18" /><stop offset="1" stopColor="#5B4CF5" stopOpacity="0" /></linearGradient>
      </defs>
      {[0, 1, 2, 3].map(i => <line key={i} x1={pad} x2={W - pad} y1={pad + i * (H - pad * 2) / 3} y2={pad + i * (H - pad * 2) / 3} stroke="#E7E3F3" />)}
      <path d={`${line} L${pts.at(-1)![0]} ${H - pad} L${pad} ${H - pad}Z`} fill="url(#cf)" />
      <path d={line} fill="none" stroke="url(#cg)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      {pts.map((p, i) => <g key={i}><circle cx={p[0]} cy={p[1]} r="3.5" fill="#fff" stroke="#5B4CF5" strokeWidth="2" /><text x={p[0]} y={H - 8} textAnchor="middle" className="ax">{labels[i]}</text></g>)}
    </svg>
  );
}
function Bar({ v, max, tone = 'prism' }: { v: number; max: number; tone?: string }) {
  return <div className="bar"><i className={tone} style={{ width: Math.min(100, (v / max) * 100) + '%' }} /></div>;
}

/* ---------- login ---------- */
function Login() {
  const [email, setEmail] = useState(''); const [pw, setPw] = useState('');
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [ticket, setTicket] = useState(''); const [code, setCode] = useState('');
  // #352: password sign-in paused for this account/network → offer an emailed code (never retry automatically)
  const [paused, setPaused] = useState<number | null>(null); const [viaCode, setViaCode] = useState(false); const [otp, setOtp] = useState('');
  const mins = paused ? Math.ceil(paused / 60) : 0;
  return <div className="login">
    <div className="login-art"><div className="brand"><Logo /><div><b>LOOPVIB</b><small>Admin · {MADE_BY.maker}</small></div></div>
      <div><span className="eyebrow">Admin Panel</span><h2>Manage LoopVib in one place.</h2><p>People, safety, payments and settings. Every change is written to Change history.</p></div><span /></div>
    <div className="login-form"><form onSubmit={async e => {
      e.preventDefault(); setBusy(true); setErr(null);
      try {
        if (ticket) await loginMfa(ticket, code);
        else { const r = viaCode ? await loginWithCode(email.trim(), otp) : await login(email.trim(), pw); if (r.mfaTicket) { setTicket(r.mfaTicket); setCode(''); } }
      }
      catch (x) {
        const e2 = x as ApiError; setErr(e2.message);
        if (e2.status === 429 && !viaCode && !ticket) setPaused(e2.retryAfter ?? 900);
        if (e2.status === 401 && ticket) setTicket('');
      } finally { setBusy(false); }
    }}>
      <h1>Sign in</h1><p className="muted">For staff accounts only.</p>
      <label className="lbl" htmlFor="em">Email</label><input id="em" type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@vibeloop.app" />
      <label className="lbl" htmlFor="pw">Password</label><input id="pw" type="password" autoComplete="current-password" value={pw} onChange={e => setPw(e.target.value)} placeholder="••••••••" />
      {ticket && <><label className="lbl" htmlFor="mfa">Two-factor code</label><input id="mfa" autoFocus autoComplete="one-time-code" value={code} onChange={e => setCode(e.target.value)} placeholder="123456 or recovery code" /></>}
      {err && <div className="errbox" role="alert">{err}</div>}
      {paused && !viaCode && !ticket && <div className="note" role="status">Password sign-in is paused for about {mins} minute{mins === 1 ? '' : 's'} to protect this account.
        <button type="button" className="btn sm ghost" disabled={busy || !email.trim()} onClick={async () => {
          setBusy(true); setErr(null);
          try { await requestCode(email.trim()); setViaCode(true); setOtp(''); } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
        }}>Email me a sign-in code</button></div>}
      {viaCode && !ticket && <><label className="lbl" htmlFor="otp">Code from your email</label><input id="otp" autoFocus inputMode="numeric" autoComplete="one-time-code" value={otp} onChange={e => setOtp(e.target.value)} placeholder="123456" /></>}
      <button className="btn prism" disabled={busy || (ticket ? code.trim().length < 6 : !email || (viaCode ? otp.trim().length < 6 : !pw))}>{busy ? 'Signing in…' : ticket || viaCode ? 'Verify' : 'Sign in'}</button>
    </form>{!ticket ? <StaffGoogleButton onTicket={t => { setErr(null); setTicket(t); setCode(''); }} onError={setErr} /> : null}<p className="madeby">{MADE_BY.crafted}</p></div>
  </div>;
}

/* ---------- pages ---------- */
/** Easy admin: the pages this person opens most, on top of the first page. Counted on this browser; a starter list until then. */
function MostUsed() {
  const mine = useContext(PermCtx); const hid = useHiddenPages(); const ok = PAGES.filter(([k]) => !HIDDEN_PAGES.includes(k) && !hid.includes(k) && k !== 'dashboard' && (!PAGE_PERM[k] || PAGE_PERM[k]!.split('|').some(x => !!mine?.perms.includes(x))));
  const top = mostUsed(ok.map(p => p[0]), STARTER, localStorage); if (!top.length) return null;
  return <section className="easytop" aria-label="Pages you use most"><h3>Pages you use most</h3>
    <div className="easytop__grid">{top.map(k => <a key={k} href={'#/' + k} className="easytop__card"><Icon name={k} /><span><b>{ok.find(p => p[0] === k)![1]}</b><small>{HELP[k] ?? ''}</small></span></a>)}</div></section>;
}

/** The same figures for today, 7 days and 30 days. India days, today counted; test payments are left out by the server. */
function DashPeriods({ by, fresh }: { by: NonNullable<Overview['periods']>; fresh?: ReactNode }) {
  const [k, setK] = useState<'day' | 'week' | 'month'>('day'); const p = by[k], b = p.before; const n = (x: number) => x.toLocaleString('en-IN'), rs = (x: number) => `₹${(x / 100).toLocaleString('en-IN')}`;
  const was = (x: number | null | undefined, show = n) => x === null || x === undefined ? undefined : `${{ day: 'Yesterday by now', week: 'The 7 days before', month: 'The 30 days before' }[k]}: ${show(x)}`;      // the same length of time just before
  return <Card title="New in this time" extra={<div className="row">{fresh}<Tabs v={k} set={setK} opts={[['day', 'Today'], ['week', '7 days'], ['month', '30 days']]} /></div>}>
    <div className="kpis"><Kpi label="New accounts" value={n(p.accounts)} sub={was(b?.accounts)} help="Accounts made in this time. India days; today counts from midnight IST." /><Kpi label="People who used the app" value={n(p.active)} sub={b && k === 'day' ? `Yesterday, whole day: ${n(b.active)}` : was(b?.active)} help="Different accounts that opened Glow or Hush at least once in this time. One person counts once." /><Kpi label="New posts" value={n(p.posts)} sub={was(b?.posts)} help="Posts published in this time, all kinds." /><Kpi label="New reactions" value={n(p.reactions)} sub={was(b?.reactions)} help="Reactions given on posts in this time." />
      <Kpi label="New reports" value={n(p.reports)} sub={was(b?.reports)} help="Reports people sent about posts, messages or accounts in this time." />{p.payments === null || p.paidPaise === null ? null : <><Kpi label="Payments" value={n(p.payments)} sub={was(b?.payments)} help="Paid orders in this time, refunded ones counted, test payments left out." /><Kpi label="Money paid" value={rs(p.paidPaise)} sub={was(b?.paidPaise, rs)} help="Money from those paid orders, in rupees (₹)." /></>}
      {p.failed === undefined ? null : <Kpi label="Failed payments" value={n(p.failed)} sub={was(b?.failed)} help="Payments that were started and did not go through in this time." />}{p.adsPaise === undefined ? null : <Kpi label="Money from ads" value={rs(p.adsPaise)} sub={was(b?.adsPaise, rs)} />}{p.oursPaise === undefined ? null : <Kpi label="What LoopVib earned" value={rs(p.oursPaise)} sub={was(b?.oursPaise, rs)} />}</div></Card>;
}
/** Under a long list: the next part of it (useMore). Nothing when all of it is there. */
function MoreRows({ r }: { r: { full: boolean; busy: boolean; fault: string; more: () => Promise<void> } }) {
  return r.full || r.fault ? <div className="row mt"><button className="btn sm ghost" disabled={r.busy} onClick={() => void r.more()}>{r.busy ? 'Loading…' : 'Show more'}</button>{r.fault ? <small role="alert">{r.fault}</small> : null}</div> : null;
}
/** Owner, 26 Dec: plans, payments and refunds on the first page. Each line opens the page where it is worked on. */
const MONEY_NOW: [keyof MoneyNow, string, string, string][] = [['paymentsToCheck', 'Payments to check', 'recon', 'myupi'], ['paymentsWaiting', 'Payments not finished today', 'txmon', 'txmon'], ['refundsAsked', 'Refunds asked for', 'refunds', 'refunds'], ['refundsWaiting', 'Refunds approved, not paid back yet', 'refunds', 'refunds'],
  ['plansRunning', 'Plans running', 'plans', 'subsdesk'], ['plansLate', 'Plans waiting for a renewal payment', 'plans', 'subsdesk'], ['plansEnded', 'Plans ended', 'plans', 'subsdesk']];
function MoneyNowCard({ m, fresh }: { m: MoneyNow; fresh?: ReactNode }) {
  return <Card title="Money and plans now" extra={<div className="row">{fresh}<a className="link" href="#/myupi">Open Payments →</a></div>}><ul className="queues">{MONEY_NOW.map(([k, name, icon, to]) => <li key={k}><a href={`#/${to}`}><Icon name={icon} /><span>{name}</span><b>{(m[k] ?? 0).toLocaleString('en-IN')}</b></a></li>)}</ul></Card>;
}
function Dashboard() {
  const ov = useApi<Overview>('/admin/overview');
  const health = useApi<{ ok: boolean; version: string }>('/health');
  const may = useMay(); const kill = useApi<KV<{ on: boolean }>>(may('config.read') ? '/admin/kv/kill' : null); const everything = useApi<{ emergencyOff: boolean }>(may('config.read') ? '/admin/features/where-emergency' : null);
  const audit = useApi<AuditRow[]>(may('audit.read') ? '/admin/audit?limit=5' : null);
  const act = useApi<{ series: { day: string; dau: number }[] }>(may('analytics.read') ? '/admin/analytics/active?days=7' : null);
  return <Gate rs={[ov, ...(may('config.read') ? [kill] : []), ...(may('audit.read') ? [audit] : [])]}>{() => {
    const o = ov.data!; const kills = Object.values(kill.data ?? {}).filter(v => v?.on).length + (everything.data?.emergencyOff ? 1 : 0);
    const fresh = <Fresh r={ov} />; const crit = criticalLines(o, kills, health.data ? true : health.error ? false : null), work = queueRows(o);      // UX 55, 58
    return <>
      {crit.length ? <div className="critbox" role="alert"><b>Needs someone now</b><ul>{crit.map(l => <li key={l.text}>{l.to ? <a className="link" href={`#/${l.to}`}>{l.text}</a> : l.text}</li>)}</ul></div> : null}
      <FestivalToday />
      <div className="hero">
        <div><h2>Today on LoopVib</h2><p>Every number below is real and comes from the server. {health.data ? 'The server is working.' : health.error ? 'The server did not answer the health check.' : 'Checking the server…'}</p></div>
        <div className="hero-ring"><svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="50" stroke="#EFEFF2" strokeWidth="12" fill="none" /><circle cx="60" cy="60" r="50" stroke="url(#lg2)" strokeWidth="12" fill="none" strokeDasharray="314" strokeDashoffset={314 * (1 - Math.min(1, o.creators / Math.max(1, o.users)))} strokeLinecap="round" transform="rotate(-90 60 60)" /><defs><linearGradient id="lg2"><stop offset="0" stopColor="#5B4CF5" /><stop offset=".6" stopColor="#5B4CF5" /><stop offset="1" stopColor="#5B4CF5" /></linearGradient></defs></svg><div><strong>{o.creators}</strong><span>Creators of {o.users}</span></div></div>
      </div>
      {o.periods ? <DashPeriods by={o.periods} fresh={fresh} /> : null}
      {o.money ? <MoneyNowCard m={o.money} fresh={fresh} /> : null}
      <div className="frow"><div className="grow"><b>New to this panel?</b><small>A short tour opens the main pages one by one and says what each is for. It changes nothing.</small></div><button className="btn sm" onClick={startTour}>Take the tour</button></div>
      <MostUsed />
      {may('config.read') ? <MainSwitches /> : null}
      <div className="kpis">
        <Kpi label="Accounts" value={o.users.toLocaleString('en-IN')} sub={`${o.creators} creators`} help="Every account ever made, staff included, closed ones until they are erased." />
        <Kpi label="Posts" value={o.posts.toLocaleString('en-IN')} sub={`${o.loops} loops`} help="Every post that is stored now." />
        <Kpi label="Reactions" value={o.reactions.toLocaleString('en-IN')} sub={o.gross === null || o.fees === null ? undefined : `Gross ${inr(o.gross)} · fees ${inr(o.fees)}`} />
        {o.offered?.products === undefined ? null : <Kpi label="Products in the Shop" value={o.offered.products.toLocaleString('en-IN')} sub={`${(o.offered.stores ?? 0).toLocaleString('en-IN')} open stores`} />}
        {o.offered?.campaigns === undefined ? null : <Kpi label="Ad campaigns running" value={o.offered.campaigns.toLocaleString('en-IN')} />}
        {kill.data ? <Kpi label="Emergency stops on" value={String(kills)} sub={kills ? 'Open Emergency stops' : 'All clear'} tone={kills ? 'bad' : 'good'} /> : null}
      </div>
      {may('config.read') ? <DashConfig /> : null}
      <div className="grid g2-1">
        {act.data && act.data.series.length > 1 ? <Card title="Active accounts per day" extra={<div className="row"><Fresh r={act} /><a className="link" href="#/analytics">More →</a></div>}><LineChart data={act.data.series.map(x => x.dau)} labels={act.data.series.map(x => x.day.slice(8))} /></Card> : null}
        {o.offered?.kinds?.length ? <Card title="Products by kind" extra={<a className="link" href="#/shop">Open the Shop →</a>}>{o.offered.kinds.map(k => <div key={k.name} className="frow"><span className="grow">{k.name}</span><div style={{ width: 150 }}><Bar v={k.n} max={o.offered!.kinds![0].n} /></div><b>{k.n.toLocaleString('en-IN')}</b></div>)}</Card> : null}
        <Card title={work.total ? `Work that waits: ${work.total.toLocaleString('en-IN')}` : 'Work queues'} extra={fresh}>
          {work.waiting.length ? <ul className="queues">{work.waiting.map(q => <li key={q.key} className={q.bad ? 'bad' : ''}><a href={`#/${q.page}`}><Icon name={q.page} /><span>{q.name}</span><b>{q.n.toLocaleString('en-IN')}</b></a></li>)}</ul> : <p className="muted">Nothing waits for you.</p>}
          {work.empty.length ? <details className="mt"><summary className="small">{work.empty.length} empty</summary><p className="small">{work.empty.map((q, i) => <span key={q.key}>{i ? ' · ' : ''}<a className="link" href={`#/${q.page}`}>{q.name}</a></span>)}</p></details> : null}
        </Card>
      </div>
      {audit.data ? <Card title="Recent admin activity" extra={<div className="row"><Fresh r={audit} /><a className="link" href="#/audit">Open the history →</a></div>}><AuditTable rows={audit.data} /></Card> : null}
    </>;
  }}</Gate>;
}

/** UX 54: the People list's columns. Each staff member shows, hides and orders them; the first four are the list as it is, the rest start hidden. */
const USER_COLS: Record<string, string> = { user: 'Person', status: 'Status', place: 'Place', seen: 'Last seen', twofa: 'Two-step sign-in', kind: 'Kind', phone: 'Phone', signin: 'Last sign-in', joined: 'Joined' };
const USER_COLS_HIDDEN = ['twofa', 'kind', 'phone', 'signin', 'joined'];
function Users() {
  const [q, setQ] = useState('');
  const [f, setF] = useState<Record<string, string>>({}); const [from, setFrom] = useState(0); const geo = useApi<{ code: string; name: string }[]>('/geo/states');
  const r = useApi<ApiUser[]>(peopleQuery(q, f, from)); const filter = (k: string, v: string) => { setF(o => ({ ...o, [k]: v })); setFrom(0); };
  const me = getUser();
  const [sel, setSel] = useState<string[]>([]); const [why, setWhy] = useState('');
  const can = (u: ApiUser) => u.id !== me?.id && ['creator', 'editor', 'viewer', 'fan'].includes(u.role);
  const picked = (r.data ?? []).filter(u => sel.includes(u.id) && can(u));      // only what is on the screen
  const [bulkOn, setBulkOn] = useState<boolean | null>(null);      // UX 50: the list first, then what failed, Retry failed only
  const bulk = (suspended: boolean) => setBulkOn(suspended);
  const bulkSend = (suspended: boolean) => (ids: string[]) => api<{ done: string[]; failed: Record<string, string> }>('/admin/users/suspend', { method: 'POST', body: { ids, suspended, reason: why.trim() } });
  const may = useMay(); const openId = hp('open'); const [all, setAll] = useState(false);
  const hidden = all ? [] : PEOPLE_FILTERS.filter(([k]) => !PEOPLE_FIRST.includes(k) && !f[k]), shown = PEOPLE_FILTERS.filter(x => !hidden.includes(x));
  const normalCols = { order: Object.keys(USER_COLS), hidden: USER_COLS_HIDDEN };
  const [cols, setColsState] = useState(() => loadCols(localStorage, 'accounts', me?.id, normalCols));      // UX 54: each staff member's own columns
  const setCols = (c: Cols) => setColsState(saveCols(localStorage, 'accounts', me?.id, c));
  const cell: Record<string, (u: ApiUser) => ReactNode> = {
    user: u => <td><button className="who linkrow" data-member={u.id} onClick={() => setHp('open', u.id)}><MemberAvatar src={u.avatar ?? null} name={u.name} size={32} /><div><b>{u.name}</b><small>{u.handle} · {u.email}</small></div></button></td>,
    status: u => <td>{u.suspended ? <Pill tone="red">suspended</Pill> : <Pill tone="mint">active</Pill>}{u.verified ? <> <Pill tone="violet">verified</Pill></> : null}{u.role === 'fan' ? null : <> <Pill tone="gray">{cap(u.role.replace('_', ' '))}</Pill></>}{u.plan ? <> <Pill tone="gray">{u.plan}</Pill></> : null}{u.failed30 ? <><br /><small role="note"><b>{u.failed30} failed</b> sign-ins in 30 days</small></> : null}</td>,
    place: u => <td className="small">{u.state ? `${u.district ? `${u.district}, ` : ''}${u.state}` : <span className="muted">not given</span>}</td>,
    seen: u => <td className="muted small">{ago(u.lastSeenAt ?? null)}</td>,
    twofa: u => <td>{u.twoFactor ? <Pill tone="mint">on</Pill> : <Pill tone="gray">off</Pill>}</td>,
    kind: u => <td className="small">{cap(u.kind ?? 'personal')}</td>,
    phone: u => <td className="small">{u.phones?.length ? u.phones.map(x => x === 'ios' ? 'iPhone' : x === 'android' ? 'Android' : x).join(', ') : <span className="muted">not known</span>}{u.phoneChecked ? <><br /><small className="muted">number checked</small></> : null}</td>,
    signin: u => <td className="muted small">{u.lastSignInAt ? ago(u.lastSignInAt) : 'not known'}</td>,
    joined: u => <td className="muted" style={{ whiteSpace: 'nowrap' }}>{dayOf(u.createdAt)}</td>,
  };
  return <>{openId && <MemberDrawer id={openId} row={r.data?.find(x => x.id === openId)} changed={r.reload} close={() => setHp('open', null)} />}
    {bulkOn !== null ? <BulkPanel verb={bulkOn ? 'Suspend' : 'Restore'} rows={picked.map(u => ({ id: u.id, label: `${u.name} (${u.handle})` }))} send={bulkSend(bulkOn)}
      onClose={changed => { setBulkOn(null); if (changed) { setSel([]); setWhy(''); r.reload(); } }} /> : null}<Card title={r.data ? `Accounts ${r.data.length ? `${from + 1} to ${from + r.data.length}` : ''}` : 'Accounts'} extra={<div className="row"><Fresh r={r} /><Search v={q} set={v => { setQ(v); setFrom(0); }} ph="Search name, handle, email" /></div>}>
    <div className="row mb" style={{ flexWrap: 'wrap' }}>{shown.map(([k, name, opts]) => <label key={k} className="small">{name} <select value={f[k] ?? ''} onChange={e => filter(k, e.target.value)}><option value="">Any</option>{opts.filter(([v]) => v !== 'reported' || may('moderation.read')).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>)}
      <label className="small">State <select value={f.state ?? ''} onChange={e => filter('state', e.target.value)}><option value="">All of India</option>{(geo.data ?? []).map(x => <option key={x.code} value={x.code}>{x.name}</option>)}</select></label>
      {hidden.length ? <button className="linkbtn" onClick={() => setAll(true)}>More filters</button> : null}
      {Object.values(f).some(Boolean) ? <button className="linkbtn" onClick={() => { setF({}); setFrom(0); }}>Clear filters</button> : null}
      <ColumnPicker cols={cols} names={USER_COLS} normal={normalCols} set={setCols} /></div>
    <SavedFilterBar table="users" f={Object.fromEntries([...PEOPLE_FILTERS.map(x => x[0]), 'state'].map(k => [k, [f[k] ?? '', (v: string) => filter(k, v)] as Choice]))} />
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> :
    <>{picked.length ? <div className="row mb" style={{ flexWrap: 'wrap' }}><b>{picked.length} selected</b>
      <input aria-label="Reason" placeholder="Reason (kept in the audit log)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
      <button className="btn sm danger" disabled={why.trim().length < 5 || picked.length > 50} onClick={() => bulk(true)}>Suspend</button>
      <button className="btn sm ghost" disabled={why.trim().length < 5 || picked.length > 50} onClick={() => bulk(false)}>Restore</button>
      <button className="linkbtn" onClick={() => setSel([])}>Clear</button>{picked.length > 50 ? <small>At most 50 at once</small> : null}</div> : null}
    <div style={{ overflowX: 'auto' }}><table data-columns="own"><thead><tr><th />{shownCols(cols).map(k => <th key={k}>{USER_COLS[k]}</th>)}<th /></tr></thead><tbody>
      {r.data.map(u => <tr key={u.id} className={u.suspended ? 'dim' : ''}>
        <td>{can(u) ? <input type="checkbox" aria-label={`Select ${u.handle}`} checked={sel.includes(u.id)} onChange={e => setSel(s => e.target.checked ? [...s, u.id] : s.filter(x => x !== u.id))} /> : null}</td>
        {shownCols(cols).map(k => <Fragment key={k}>{cell[k](u)}</Fragment>)}
        <td className="r"><button className="btn sm ghost" aria-label={`Open ${u.handle}`} onClick={() => setHp('open', u.id)}>Open</button></td>
      </tr>)}
      {!r.data.length && <tr><td colSpan={shownCols(cols).length + 2} className="empty">No accounts match.</td></tr>}
    </tbody></table></div><div className="row mt"><button className="btn sm ghost" disabled={!from} onClick={() => setFrom(Math.max(0, from - PEOPLE_PAGE))}>Back</button><button className="btn sm ghost" disabled={r.data.length < PEOPLE_PAGE} onClick={() => setFrom(from + PEOPLE_PAGE)}>Next {PEOPLE_PAGE}</button></div></>}
  </Card><FamilyRules /></>;
}

type Reported = { kind: string | null; state: string; text: string; media: string[]; by: { id: string; handle: string; name: string } | null; removed: boolean };
/** What a report is about: staff decide on the words and the files, not on an id. */
function ReportedContent({ id }: { id: string }) {
  const [open, setOpen] = useState(false); const r = useApi<Reported>(open ? `/admin/reports/${id}` : null); const d = r.data;
  if (!open) return <button className="btn sm ghost" onClick={() => setOpen(true)}>Show what was reported</button>;
  if (r.error) return <ApiErr msg={r.error} retry={r.reload} />;
  if (!d) return <small className="muted">Loading…</small>;
  return <div>{d.by && <small>By <b>{d.by.name}</b> <span className="mono">{d.by.handle}</span></small>}{d.removed && <Pill tone="gray">not visible now</Pill>}
    {d.text ? <blockquote className="sudetails">{d.text}</blockquote> : !d.media.length && <small className="muted">{d.state === 'gone' ? 'It isn’t there any more.' : 'No words or files to show.'}</small>}
    {d.media.map((m, i) => <CaseFile key={m} url={`/admin/case-files/report/${id}/${m.replace(/^\/media\//, '')}`} label={`file ${i + 1}`} />)}<Suspense fallback={null}><ReportShots id={id} /></Suspense></div>;
}
function Moderation() {
  const first = useUrgentFirst('reports');
  const r = useMore<Report>('/admin/reports'); const count = useApi<{ open: number; escalated: number; decided: number }>('/admin/reports-count');
  const st = useSettings();
  const { run, busy } = useAct();
  const [tab, setTab] = useState<'pending' | 'all'>('pending');
  const [codes, setCodes] = useState<Record<string, string>>({});
  return <Gate rs={[r, st, count]}>{() => {
    const all = r.data!, n = count.data!; const reasons = st.settings!.moderation.reasons;
    const open = (x: Report) => x.status === 'open' || x.status === 'escalated';
    const list = all.filter(m => tab === 'all' || open(m));
    const act = (m: Report, status: 'approved' | 'removed' | 'escalated') =>
      run(() => api<{ note?: string }>(`/admin/reports/${m.id}`, { method: 'PATCH', body: { status, reasonCode: codes[m.id] } }), `Report ${m.id} ${status} · ${codes[m.id]}`, x => { if (x?.note) tell(x.note); r.reload(); count.reload(); });
    return <>
      <div className="kpis k3">
        <Kpi label="Open" value={n0(n.open)} />
        <Kpi label="Escalated to T&S lead" value={n0(n.escalated)} />
        <Kpi label="Resolved" value={n0(n.decided)} />
      </div>
      <Card title="Review queue" extra={<div className="row"><Fresh r={r} /><Tabs v={tab} set={setTab} opts={[['pending', 'Open'], ['all', 'All']]} /></div>}>
        <p className="note">Choose a reason code before approving, removing or escalating. The server refuses a decision without one. Removing takes the content down and tells both people. Your decision counts for every open report about the same thing.</p>
        <div className="mlist">{first(list, m => open(m) && m.id).map(m => <div key={m.id} className="mitem">
          <div className="thumb" />
          <div className="grow"><b>{m.reason}</b><small>target {String(m.target).startsWith('town:') ? <><b>Hood</b> <code>{String(m.target).slice(5)}</code> <a href="#chat">Hush &amp; Hoods</a></> : <code>{m.target}</code>} {m.reporter ? ` · reported by ${m.reporter}` : ''} · {when(m.at)}</small><code>{m.id}{m.reasonCode ? ' · ' + m.reasonCode : ''}</code>{open(m) ? <WorkLine q="reports" id={m.id} at={m.at} label={`the report ${m.id}`} /> : null}<ReportedContent id={m.id} /></div>
          <St v={m.status} />
          {open(m) && <div className="row">
            <select aria-label="Reason code" value={codes[m.id] ?? ''} onChange={e => setCodes(c => ({ ...c, [m.id]: e.target.value }))}>
              <option value="">Reason code…</option>{reasons.map(x => <option key={x.code} value={x.code}>{x.code} · {x.label}</option>)}</select>
            <button className="btn sm ghost" disabled={busy || !codes[m.id]} onClick={() => act(m, 'approved')}><Icon name="check" size={14} />Approve</button>
            <button className="btn sm danger" disabled={busy || !codes[m.id]} onClick={() => act(m, 'removed')}><Icon name="x" size={14} />Remove</button>
            {m.status === 'open' && <button className="btn sm" disabled={busy || !codes[m.id]} onClick={() => act(m, 'escalated')}><Icon name="up" size={14} />Escalate</button>}
          </div>}
        </div>)}{!list.length && <p className="empty">Queue is clear.</p>}</div>
        {tab === 'all' || all.length && open(all[all.length - 1]) ? <MoreRows r={r} /> : null}
      </Card>
    </>;
  }}</Gate>;
}

function Payouts() {
  const first = useUrgentFirst('payouts');
  const [sending, setSending] = useState<string | null>(null);
  const r = useMore<ApiPayout>('/admin/payouts');      // what waits comes first, then the newest
  const kill = useKv<{ on: boolean }>('kill');
  const { run, busy } = useAct();
  const [pending, setPending] = useState<{ id: string; decision: 'approved' | 'rejected'; token: string; tokenId: string; expiresAt: number } | null>(null);
  const request = (id: string, decision: 'approved' | 'rejected') =>
    run(() => api<{ token: string; id: string; expiresAt: number }>('/admin/approvals', { method: 'POST', body: { action: 'payout', payload: `decide:${id}:${decision}` } }), undefined,
      t => setPending({ id, decision, token: t.token, tokenId: t.id, expiresAt: t.expiresAt }));
  const confirm = () => pending && run(() => api(`/admin/payouts/${pending.id}/decide`, { method: 'POST', body: { decision: pending.decision, approvalToken: pending.token } }),
    `Payout ${pending.id} ${pending.decision}`, () => { setPending(null); r.reload(); });
  return <Gate rs={[r, kill]}>{() => {
    const killed = !!kill.data!.payouts?.on;
    const pend = r.data!.filter(p => p.status === 'pending_review');
    return <>
      {killed && <div className="banner bad">Payouts are stopped in Emergency stops: nobody can ask for one, and none can be approved or sent. You can still refuse one, or note by hand that it was paid or failed. Money already on its way is not stopped.</div>}
      <p className="note">Each decision needs a one-time approval code, for this payout and this decision only. The creator is told.</p>
      <PayoutRail />
      {sending ? <PayoutSend key={sending} id={sending} close={() => setSending(null)} changed={r.reload} /> : null}
      <Card title="Pending approvals" extra={<Fresh r={r} />}>
        <table><thead><tr><th>ID</th><th>Creator</th><th>Amount</th><th>Requested</th><th /></tr></thead><tbody>
          {first(pend, p => p.id).map(p => <tr key={p.id}><td className="mono">{p.id}</td><td><b><Who id={p.creatorId}>{p.creator}</Who></b>{p.hold ? <><br /><small role="note"><b>Payouts on hold</b>: {p.hold.reason}, since {when(p.hold.at)} ({p.hold.by})</small></> : null}<WorkLine q="payouts" id={p.id} at={p.at} label={`the payout ${p.id}`} /></td><td className="num"><PayoutAmount p={p} /></td><td className="muted">{when(p.at)}</td>
            <td className="r">{pending?.id === p.id ? <div className="confirm"><span>Approval token <code>{pending.tokenId}</code> · expires {when(pending.expiresAt)}</span>
              <button disabled={busy} className={'btn sm ' + (pending.decision === 'approved' ? 'prism' : 'danger')} onClick={confirm}>Confirm {pending.decision === 'approved' ? 'approve' : 'reject'}</button>
              <button className="btn sm ghost" onClick={() => setPending(null)}>Cancel</button></div>
              : <div className="row end"><button disabled={killed || busy} className="btn sm prism" onClick={() => request(p.id, 'approved')}>Approve</button><button disabled={busy} className="btn sm ghost" onClick={() => request(p.id, 'rejected')}>Reject</button></div>}</td></tr>)}
          {!pend.length && <tr><td colSpan={5} className="empty">Nothing awaiting approval.</td></tr>}
        </tbody></table>
      </Card>
      <Card title="History"><table><thead><tr><th>ID</th><th>Creator</th><th>Amount</th><th>Requested</th><th>Reviewed by</th><th>Status</th></tr></thead><tbody>
        {r.data!.filter(p => p.status !== 'pending_review').map(p => <tr key={p.id}><td className="mono">{p.id}</td><td><Who id={p.creatorId}>{p.creator}</Who>{p.hold && p.status === 'approved' ? <><br /><small role="note"><b>Payouts on hold</b>: {p.hold.reason}, since {when(p.hold.at)} ({p.hold.by})</small></> : null}</td><td className="num"><PayoutAmount p={p} /></td><td className="muted">{when(p.at)}</td><td>{p.reviewedBy ?? '—'}</td><td><St v={p.status} /> <button className="btn sm ghost" aria-label={`Details of payout ${p.id}`} onClick={() => setSending(p.id)}>{p.status === 'approved' ? 'Send…' : 'Details'}</button></td></tr>)}
        {!r.data!.some(p => p.status !== 'pending_review') && <tr><td colSpan={6} className="empty">No decided payouts yet.</td></tr>}
      </tbody></table><MoreRows r={r} /></Card>
    </>;
  }}</Gate>;
}

/* Maintenance and read-only mode: the real switches (access.maintenance / access.readOnly in the base layer, enforced by the server's
   access gate: non-staff calls get 503 and the app shows the message). Saved like every base-layer change: audited, with the stale check. */
function MaintenanceCard() {
  const lr = useApi<LayersRes>('/admin/config/layers'); const { run, busy } = useAct();
  const [arm, setArm] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  return <Card title="Maintenance mode" className="ink"><Gate rs={[lr]}>{() => {
    const base = (lr.data!.layers.base ?? {}) as J; const acc = (base.access ?? {}) as { maintenance?: boolean; readOnly?: boolean; maintenanceMessage?: string };
    const text = msg ?? acc.maintenanceMessage ?? '';
    const save = (patch: object, done: string) => run(() => api(`/admin/config/base`, { method: 'PUT', body: tagLike({ ...base, access: { ...acc, ...patch } }, base) }), done, () => { setArm(null); setMsg(null); lr.reload(); });
    const row = (k: 'maintenance' | 'readOnly', label: string, hint: string) => { const on = acc[k] === true; return <div className="frow"><div className="grow"><b>{label}</b><small>{hint}</small>
      {arm === k && <div className="row mt"><button className="btn sm danger" disabled={busy} onClick={() => save({ [k]: true }, `${label} ON`)}>Confirm: turn on</button><button className="btn sm ghostd" onClick={() => setArm(null)}>Cancel</button></div>}</div>
      <Toggle danger disabled={busy} label={label} on={on} onClick={() => on ? save({ [k]: false }, `${label} off`) : setArm(k)} /></div>; };
    return <>
      {row('maintenance', 'Maintenance mode', 'People see the message below and cannot use the app. Staff can still sign in.')}
      {row('readOnly', 'Read-only mode', 'People can browse and sign in. Posting, messaging and payments wait.')}
      <label className="lbl">Message people see during maintenance</label>
      <div className="row"><input aria-label="We're tuning things up. Back soon." className="wide" maxLength={200} value={text} placeholder="We're tuning things up. Back soon." onChange={e => setMsg(e.target.value)} />
        <button className="btn sm" disabled={busy || msg === null || msg.trim() === (acc.maintenanceMessage ?? '')} onClick={() => save({ maintenanceMessage: text.trim() }, 'Saved successfully.')}>Save message</button></div>
      <p className="note">Turning either on asks you to confirm. Every change is written to Change history.</p>
    </>; }}</Gate></Card>;
}

function Flags() {
  const may = useMay();
  const kill = useKv<{ on: boolean }>('kill');
  const { run, busy } = useAct();
  const [arm, setArm] = useState<string | null>(null);
  const rules = useApi<{ enabled?: boolean; feeSwitches?: boolean }>(may('finance.read') ? '/admin/approvals/settings' : null);   // not in the Gate: staff without finance.read still see the stops
  const asked = useApi<{ target?: string; payload?: unknown }[]>(may('finance.read') ? '/admin/approvals/requests?status=pending' : null);
  const [sent, setSent] = useState<string[]>([]);
  return <Gate rs={[kill]}>{() => {
    const waits = [...waitingStops(asked.data), ...sent];
    const isOn = (k: string) => kill.data![k]?.on ?? false;
    const set = async (k: string, on: boolean) => { const r = await run(() => kvPut('kill', k, { on }), `Emergency stop ${k} ${on ? 'ON' : 'off'}`, () => { setArm(null); kill.reload(); });
      if (r === undefined && !on) { asked.reload(); const now = await api<{ target?: string; payload?: unknown }[]>('/admin/approvals/requests?status=pending').catch(() => null); if (now ? waitingStops(now).includes(k) : true) setSent(s => s.includes(k) ? s : [...s, k]); } };
    return <div className="grid g2">
      <MaintenanceCard />
      <Card title="Emergency stops" className="ink">{DEFAULT_FLAGS.map(f => { const on = isOn(f.key); return <div key={f.key} className="frow"><div className="grow"><b>{f.label}</b><small>{f.desc}</small>
        {on && waits.includes(f.key) ? <small role="status" className="waitline">Taking it off is waiting for a second person. <a className="link" href="#/approvals">Open Approvals</a></small> : null}
        {arm === f.key && <div className="row mt"><button className="btn sm danger" disabled={busy} onClick={() => set(f.key, true)}>Yes, stop it now</button><button className="btn sm ghostd" onClick={() => setArm(null)}>Cancel</button></div>}</div>
        <Toggle danger disabled={busy} label={f.label} on={on} onClick={() => on ? set(f.key, false) : setArm(f.key)} /></div>; })}
        {Object.entries(kill.data!).filter(([k, v]) => v?.on && !DEFAULT_FLAGS.some(f => f.key === k)).map(([k]) => { const [name, page] = k === 'rji' ? ['RAJI', 'rjiai'] : [KILLS.find(x => x[0] === k)?.[1] ?? keyWords(k), 'otp'];      // stopped on another page: it must not stay unseen here
          return <div key={k} className="frow"><div className="grow"><b>{name}</b><small>Stopped now. It is started again on its own page.</small></div><a className="btn sm" href={`#/${page}`}>Open the page</a></div>; })}
        <p className="note">{stopNote(rules.error ? null : rules.data)} Every change is kept in the history.</p></Card>
      {may('config.read') ? <div id="location-stop"><EmergencyLocationStop /></div> : null}
    </div>;
  }}</Gate>;
}

/** auditFields: who by role, which record, what it was and became, the second person's request, the request it came from. */
function AuditMore({ m }: { m: AuditMoreT }) {
  const s = (v: unknown) => v === null || v === undefined ? 'nothing' : typeof v === 'object' ? JSON.stringify(v) : String(v); const keys = Object.keys({ ...m.before, ...m.after });
  return <details className="small muted"><summary>{[m.role, m.ref].filter(Boolean).join(', ') || 'More'}{keys.length ? `, ${keys.length} changed` : ''}</summary>
    {keys.map(k => <div key={k}><span className="mono">{k}</span>: {s(m.before?.[k])} → <b>{s(m.after?.[k])}</b></div>)}
    {m.approval ? <div>Second person’s request <span className="mono">{m.approval}</span></div> : null}{m.request ? <div className="mono">{m.request}</div> : null}</details>;
}
function AuditTable({ rows, exact }: { rows: AuditRow[]; exact?: boolean }) {      // exact: the code of the action under its words, for whoever searches the history
  return <Columns><table><thead><tr><th>#</th><th>Time</th><th>Actor</th><th>Action</th><th>Detail</th></tr></thead><tbody>
    {rows.map(a => <tr key={a.id}><td className="mono muted">{a.id}</td><td className="muted">{when(a.at)}</td><td>{a.actor}</td><td><span title={a.action} className={a.action.startsWith('kill') ? 'redc' : ''}>{actionWords(a.action)}</span>{exact ? <div className="small muted mono">{a.action}</div> : null}</td><td className="small" title={a.detail}>{detailWords(a.detail)}{a.more ? <AuditMore m={a.more} /> : null}</td></tr>)}
    {!rows.length && <tr><td colSpan={5} className="empty">No entries.</td></tr>}
  </tbody></table></Columns>;
}
function Audit() {
  const [q, setQ] = useState(''); const [role, setRole] = useState(''); const ask = new URLSearchParams({ ...(q.trim() ? { q: q.trim() } : {}), ...(role ? { role } : {}) }).toString();
  const r = useApi<AuditRow[]>('/admin/audit' + (ask ? '?' + ask : ''));
  return <Card title={r.data ? `${r.data.length} entries · append-only` : 'Audit log'} extra={<div className="row"><Fresh r={r} /><Search v={q} set={setQ} ph="Search action, detail, actor" />{role || r.data?.some(x => x.more) ? <input aria-label="Role" placeholder="Role, like finance" maxLength={40} value={role} onChange={e => setRole(e.target.value.trim().toLowerCase())} /> : null}<PageActions><button className="btn sm ghost" onClick={() => exportLater('/admin/audit.csv' + (ask ? '?' + ask : ''), 'loopvib-audit.csv').catch(e => tell(e.message))}>Export CSV</button></PageActions></div>}>
    <p className="note">Search of the saved history of admin actions (latest 200). Entries cannot be edited or deleted from this console.</p>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <AuditTable rows={r.data} exact />}</Card>;
}

function Privacy() {
  const first = useUrgentFirst('privacy');
  const r = useMore<PrivacyReq>('/admin/privacy');      // what waits comes first, then the newest
  const { run, busy } = useAct();
  return <Gate rs={[r]}>{() => {
    return <div className="grid g2-1">
      <Card title="Data subject requests" extra={<Fresh r={r} />}><table><thead><tr><th>ID</th><th>User</th><th>Type</th><th>Received</th><th>Status</th><th /></tr></thead><tbody>
        {first(r.data!, x => x.status === 'pending' && x.id).map(x => <tr key={x.id}><td className="mono">{x.id}</td><td>{x.user}{x.status === 'pending' ? <WorkLine q="privacy" id={x.id} at={x.at} label={`the request ${x.id}`} /> : null}</td><td><Pill tone={x.kind.includes('delet') ? 'red' : 'violet'}>{x.kind}</Pill></td><td className="muted">{when(x.at)}</td><td><St v={x.status} />{x.overdue ? <Pill tone="red">overdue</Pill> : null}{x.undated ? <Pill tone="gold">no waiting time</Pill> : null}{x.moneySince ? <Pill tone="gold">{`waits for money since ${when(x.moneySince)}`}</Pill> : null}{x.held ? <Pill tone="red">{`held since ${when(x.heldSince!)}: suspended`}</Pill> : null}{x.first ? <Pill tone="violet">{`1 of 2: ${x.first.action} by ${x.first.by}, until ${when(x.first.until)}${x.first.reason ? `: ${x.first.reason}` : ''}`}</Pill> : null}</td>
          <td className="r">{['pending', 'scheduled'].includes(x.status) && <div className="row end">{x.undated && <button disabled={busy} className="btn sm" onClick={async () => await sure(`Start the waiting time of this request (${x.kind})? The person is told.`) && run(() => api<{ secondPerson?: boolean; message?: string }>(`/admin/privacy/${x.id}/start`, { method: 'POST' }).then(y => { if (y.secondPerson) throw new Error(y.message); return y; }), `${x.id}: the waiting time runs, the person was told`, r.reload)}>Start waiting time</button>}<button disabled={busy} className="btn sm prism" onClick={() => run(() => api<{ secondPerson?: boolean; message?: string }>(`/admin/privacy/${x.id}/fulfil`, { method: 'POST' }).then(y => { if (y.secondPerson) throw new Error(y.message); return y; }), `${x.id} fulfilled`, r.reload)}>Fulfil</button><button disabled={busy} className="btn sm ghost" onClick={() => run(async () => { const reason = await ask('Why? The person reads this sentence.') || ''; const y = await api<{ secondPerson?: boolean; message?: string }>(`/admin/privacy/${x.id}/reject`, { method: 'POST', body: { reason } }); if (y.secondPerson) throw new Error(y.message); return y; }, `${x.id} rejected`, r.reload)}>Reject</button></div>}</td></tr>)}
        {!r.data!.length && <tr><td colSpan={6} className="empty">No privacy requests. Users file them from the mobile app’s privacy settings.</td></tr>}
      </tbody></table><MoreRows r={r} /></Card>
      <Card title="Retention policy"><p className="small">How long each kind of data is kept, and the dry run, are on <a className="link" href="#/retention">Retention</a>.</p></Card>
      <ParentSwitch /><GuardianConsentCard />
    </div>;
  }}</Gate>;
}

type GuardianRow = { id: string; handle: string; name: string; status: 'none' | 'requested' | 'granted' | 'revoked'; required: boolean; guardianName: string | null; guardianEmail: string | null; relationship: string | null; requestedAt: number | null; grantedAt: number | null; method: string | null };
/** DPDP Act s9: under-18 accounts and their parent/guardian consent. The switch lives in User App Settings (safety.parentalConsent). */
function GuardianConsentCard() {
  const [f, setF] = useState('');
  const r = useApi<{ items: GuardianRow[]; counts: Record<string, number> }>(`/admin/guardian-consent${f ? '?status=' + f : ''}`);
  const { run, busy } = useAct();
  const act = async (x: GuardianRow, action: 'grant' | 'revoke') => {
    const note = await ask(action === 'grant' ? 'How was the guardian verified? (kept in the audit log)' : 'Why is consent withdrawn?');
    if (note && note.trim().length >= 3) run(() => api(`/admin/users/${x.id}/guardian-consent`, { method: 'POST', body: { action, note } }), `${x.handle}: consent ${action === 'grant' ? 'recorded' : 'withdrawn'}`, r.reload);
  };
  return <Card title="Guardian consent · under-18 accounts" extra={<Fresh r={r} />}>
    <p className="note">With <b>Under-18s need parent/guardian consent</b> switched on (the card before this one), teens can read but cannot post, message or upload until a guardian confirms the emailed code, or you record offline verification here. Reporting harm is never blocked.</p>
    <div className="row"><select aria-label="consent status filter" value={f} onChange={e => setF(e.target.value)}><option value="">All</option>{['none', 'requested', 'granted', 'revoked'].map(x => <option key={x} value={x}>{cap(x)}{r.data ? ` (${r.data.counts[x] ?? 0})` : ''}</option>)}</select></div>
    <Gate rs={[r]}>{() => <table><thead><tr><th>User</th><th>Status</th><th>Guardian</th><th>Since</th><th /></tr></thead><tbody>
      {r.data!.items.map(x => <tr key={x.id}><td><Who id={x.id}>{x.handle}</Who> <small className="muted">{x.name}</small></td>
        <td><Pill tone={x.status === 'granted' ? 'mint' : x.status === 'requested' ? 'amber' : x.status === 'revoked' ? 'red' : 'gray'}>{x.status}</Pill>{x.required && x.status !== 'granted' && <small className="muted"> writes paused</small>}</td>
        <td>{x.guardianName ? <>{x.guardianName} <small className="muted">{x.relationship} · {x.guardianEmail}</small></> : <span className="muted">—</span>}</td>
        <td className="muted">{x.grantedAt ? when(x.grantedAt) : x.requestedAt ? when(x.requestedAt) : '—'}{x.method && <small> · {x.method === 'staff' ? 'staff' : 'email code'}</small>}</td>
        <td className="r"><div className="row end">{x.status !== 'granted' && <button className="btn sm prism" disabled={busy} onClick={() => act(x, 'grant')}>Record consent</button>}
          {x.status === 'granted' && <button className="btn sm ghost" disabled={busy} onClick={() => act(x, 'revoke')}>Withdraw</button>}</div></td></tr>)}
      {!r.data!.items.length && <tr><td colSpan={5} className="empty">No under-18 accounts{f ? ' with this status' : ''}.</td></tr>}
    </tbody></table>}</Gate>
  </Card>;
}

/* ===================== Trust & safety (live API) ===================== */
type SpamFlagRow = { id: number; kind: string; detail: string; status: string; at: number; user: { id: string; handle: string; name: string; suspended: boolean; restrictedUntil: number | null; score: number; why: string[] } };
type Watch = { id: string; handle: string; name: string; score: number; why: string[] };
function Abuse() {
  const first = useUrgentFirst('spam');
  const [status, setStatus] = useState('open');
  const r = useApi<{ flags: SpamFlagRow[]; watchlist: Watch[] }>('/admin/spam?status=' + status); const { run, busy } = useAct();
  const act = (f: SpamFlagRow, action: string) => run(() => api(`/admin/spam/${f.id}`, { method: 'POST', body: { action } }), `${f.user.handle}: ${action}`, r.reload);
  const Score = ({ v }: { v: number }) => <div className="score" style={{ ['--p' as string]: v }}><span>{v}</span></div>;
  return <>
    <p className="note">Rules and limits live in <a className="link" href="#/userapp">User App Settings → Global → spam.*</a>: new-account chat limit, bulk same-text detection, auto-restrict.</p>
    <div className="grid g2">
      <Card title="Spam flags" extra={<div className="row"><Fresh r={r} /><select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['open', 'actioned', 'cleared', 'all'].map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select></div>}>
        {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <div className="mlist">
          {first(r.data.flags, f => f.status === 'open' && String(f.id)).map(f => <div key={f.id} className="mitem"><Score v={f.user.score} />
            <div className="grow"><b><Who id={f.user.id}>{f.user.handle}</Who></b> <small className="muted">{f.kind.replace(/_/g, ' ')} · {ago(f.at)}</small><small>{f.detail}</small><small className="muted">{f.user.why.join(' · ')}</small>{f.status === 'open' ? <WorkLine q="spam" id={String(f.id)} at={f.at} label={`the flag of ${f.user.handle}`} /> : null}
              <div className="row mt">{f.user.suspended ? <Pill tone="red">suspended</Pill> : f.user.restrictedUntil ? <Pill tone="amber">restricted</Pill> : null}<St v={f.status} /></div></div>
            {f.status === 'open' && <div className="row"><button className="btn sm ghost" disabled={busy} onClick={() => act(f, 'clear')}>Clear</button><button className="btn sm ghost" disabled={busy} onClick={() => act(f, 'restrict')}>Restrict 7d</button><button className="btn sm danger" disabled={busy} onClick={() => act(f, 'suspend')}>Suspend</button></div>}
          </div>)}
          {!r.data.flags.length && <p className="empty">No {status} flags.</p>}
        </div>}
      </Card>
      <Card title="Watchlist · new accounts (7 days) scoring ≥ 40">
        {r.error ? <p className="muted">Not loaded. Use Try again beside it.</p> : !r.data ? <p className="loading">Loading…</p> : <div className="mlist">{r.data.watchlist.map(w => <div key={w.id} className="mitem"><Score v={w.score} /><div className="grow"><b>{w.handle}</b><small>{w.why.join(' · ')}</small></div><a className="btn sm ghost" href={`#/users?open=${w.id}`}>Open</a></div>)}
          {!r.data.watchlist.length && <p className="empty">Nobody suspicious right now.</p>}</div>}
      </Card>
    </div>
  </>;
}

type AppealRow = { dueAt?: number; overdue?: boolean; id: string; kind: string; target: string; reason: string; status: string; note: string; at: number; decidedAt: number | null; user: { id: string; handle: string; name: string; suspended: boolean }; content?: { text?: string; media?: string | null; mediaId?: string; kind?: string; status?: string; note?: string } };
function Appeals() {
  const first = useUrgentFirst('appeals');
  const [status, setStatus] = useState('open'); const r = useApi<AppealRow[]>('/admin/appeals?status=' + status); const { run, busy } = useAct();
  const [notes, setNotes] = useState<Record<string, string>>({});
  const decide = (a: AppealRow, decision: 'uphold' | 'reverse') => run(() => api(`/admin/appeals/${a.id}/decide`, { method: 'POST', body: { decision, note: notes[a.id] ?? '' } }), `Appeal ${decision === 'reverse' ? 'reversed' : 'upheld'}`, r.reload);
  const what: Record<string, string> = { ban: 'Account suspension', post: 'Removed post', media: 'Blocked file', restrict: 'Spam restriction', item: 'Removed content' };
  return <Card title={r.data ? `${r.data.length} ${status} appeals` : 'Appeals'} extra={<div className="row"><Fresh r={r} /><select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['open', 'upheld', 'reversed', 'all'].map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select></div>}>
    <p className="note">Members appeal from the app (Account standing). Reversing lifts the suspension or restriction, restores the post, or clears the file. The member is notified either way.</p>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <div className="mlist">
      {first(r.data, a => a.status === 'open' && a.id).map(a => <div key={a.id} className="mitem" style={{ alignItems: 'flex-start' }}>
        <div className="grow"><b>{what[a.kind] ?? a.kind}</b> <small className="muted">· <Who id={a.user.id}>{a.user.handle}</Who> · {ago(a.at)}{a.status === 'open' && a.dueAt ? ` · answer by ${when(a.dueAt)}` : ''}</small> {a.overdue ? <Pill tone="red">{a.status === 'open' ? 'overdue' : 'answered late'}</Pill> : null}
          {a.status === 'open' ? <WorkLine q="appeals" id={a.id} at={a.at} label={`the appeal of ${a.user.handle}`} /> : null}<p style={{ margin: '6px 0' }}>“{a.reason}”</p>
          {a.content?.text ? <small className="muted">{a.kind === 'post' ? 'Post: ' : ''}{a.content.text.slice(0, 200) || '(no text)'}</small> : null}
          {a.content?.mediaId ? <small className="muted">File {a.content.mediaId} · {codeWord(a.content.kind)} · {a.content.note}</small> : null}
          {a.status === 'open' ? <input aria-label="Note to the member (optional)" style={{ marginTop: 8, width: '100%' }} placeholder="Note to the member (optional)" value={notes[a.id] ?? ''} onChange={e => setNotes({ ...notes, [a.id]: e.target.value })} /> : <small>Decision: <St v={a.status} /> {a.note}</small>}
        </div>
        {a.status === 'open' && <div className="row"><button className="btn sm ghost" disabled={busy} onClick={() => decide(a, 'uphold')}>Keep decision</button><button className="btn sm prism" disabled={busy} onClick={() => decide(a, 'reverse')}>Reverse</button></div>}
      </div>)}
      {!r.data.length && <p className="empty">No {status} appeals.</p>}
    </div>}
  </Card>;
}

/** Image/video preview for held media — fetched with the staff token (held files aren't public). */
function HeldMedia({ url, kind }: { url: string; kind: string }) {
  const [src, setSrc] = useState<string | null>(null); const [show, setShow] = useState(false); const [gone, setGone] = useState(false); const [calm] = useCalm();
  useEffect(() => { if (!show) return; let u = ''; fetch(API_URL + url, { headers: { Authorization: 'Bearer ' + getToken() } }).then(r => r.ok ? r.blob() : null).then(b => { if (b) { u = URL.createObjectURL(b); setSrc(u); } else setGone(true); }).catch(() => setGone(true)); return () => { if (u) URL.revokeObjectURL(u); }; }, [show, url]);
  if (!show) return <button className="btn sm ghost" onClick={() => setShow(true)}>Show (blurred)</button>;
  if (gone) return <small className="muted" role="status">This file could not be opened. <button className="btn sm ghost" onClick={() => { setGone(false); setShow(false); }}>Back</button></small>;
  if (!src) return <small className="muted">Loading…</small>;
  return kind === 'video' ? <HeldVideo src={src} label="held video" />
    : <img src={src} alt="held upload" style={{ maxWidth: 220, filter: heldFilter(calm), cursor: 'pointer' }} onClick={e => ((e.target as HTMLElement).style.filter = 'none')} />;
}
/** A file of a case (evidence, proof): fetched with the staff token through the case, never by a plain link (it would open for whoever finds it). Shown blurred first. */
function CaseFile({ url, label }: { url: string; label: string }) {
  const [calm] = useCalm(); const [src, setSrc] = useState<{ u: string; kind: string } | null>(null); const [state, setState] = useState<'idle' | 'loading' | 'gone'>('idle');
  useEffect(() => () => { if (src) URL.revokeObjectURL(src.u); }, [src]);
  const open = () => { setState('loading'); fetch(API_URL + url, { headers: { Authorization: 'Bearer ' + getToken() } }).then(r => r.ok ? r.blob() : null)
    .then(b => { if (!b) return setState('gone'); setSrc({ u: URL.createObjectURL(b), kind: b.type }); setState('idle'); }).catch(() => setState('gone')); };
  if (src) return src.kind.startsWith('image/') ? <img src={src.u} alt={label} style={{ maxWidth: 220, filter: heldFilter(calm), cursor: 'pointer' }} onClick={e => ((e.target as HTMLElement).style.filter = 'none')} />
    : src.kind.startsWith('video/') ? <HeldVideo src={src.u} label={label} /> : <a className="tag" href={src.u} download={label}>Download {label}</a>;
  return <button className="btn sm ghost" disabled={state === 'loading'} onClick={open}>{state === 'loading' ? 'Loading…' : state === 'gone' ? 'Not available' : `Show ${label} (blurred)`}</button>;
}
type ScanRow = { looksLike?: string | null; id: string; owner: string; kind: string; mime: string; size: number; status: string; note: string | null; sha256: string | null; at: number; url: string };
function ScanQueue() {
  const first = useUrgentFirst('scan');
  const [status, setStatus] = useState('pending'); const r = useApi<ScanRow[]>('/admin/scan-queue?status=' + status);
  const hl = useApi<{ sha256: string; label: string; addedBy: string; at: number }[]>('/admin/hash-blocklist'); const { run, busy } = useAct();
  const canRemove = !!useContext(PermCtx)?.perms.includes('security.write');
  const [hash, setHash] = useState(''); const [label, setLabel] = useState('');
  const verdict = (m: ScanRow, v: 'clean' | 'blocked', list = false) => run(() => api(`/admin/media/${m.id}/scan`, { method: 'POST', body: { verdict: v, addToBlocklist: list, label: list ? 'moderator block' : '' } }), v === 'clean' ? 'Cleared' : 'Blocked', () => { r.reload(); hl.reload(); });
  return <>
    <p className="note">When <a className="link" href="#/userapp">“Hold new uploads until scanned or reviewed”</a> is on, new uploads are held until the <a className="link" href="#/plugs">Scanner plug</a> clears them or a moderator does here. Files on the hash blocklist are always refused, and an incident is opened.</p>
    <div className="grid g2-1">
      <Card title={r.data ? `${r.data.length} ${status}` : 'Safety scan queue'} extra={<div className="row"><Fresh r={r} /><select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['pending', 'blocked', 'all'].map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select></div>}>
        {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <div className="mlist">
          {first(r.data, m => m.status === 'pending' && m.id).map(m => <div key={m.id} className="mitem" style={{ alignItems: 'flex-start' }}>
            <HeldMedia url={m.url} kind={m.kind} />
            <div className="grow"><b>{m.owner}</b> <small className="muted">{codeWord(m.kind)} · {(m.size / 1024).toFixed(0)} KB · {ago(m.at)}</small><small>{m.note}</small>{m.looksLike ? <small>Looks like a removed file: {m.looksLike}</small> : null}<small className="mono muted">{m.sha256?.slice(0, 24)}…</small><St v={m.status} />{m.status === 'pending' ? <WorkLine q="scan" id={m.id} at={m.at} label={`the file of ${m.owner}`} /> : null}</div>
            <div className="row">{m.status !== 'clean' && <button className="btn sm ghost" disabled={busy} onClick={() => verdict(m, 'clean')}>Clear</button>}{m.status !== 'blocked' && <><button className="btn sm danger" disabled={busy} onClick={() => verdict(m, 'blocked')}>Block</button><button className="btn sm danger" disabled={busy} onClick={() => verdict(m, 'blocked', true)}>Block + blocklist</button></>}</div>
          </div>)}
          {!r.data.length && <p className="empty">Nothing {status}.</p>}
        </div>}
      </Card>
      <Card title={`Hash blocklist${hl.data ? ` · ${hl.data.length}` : ''}`}>
        <div className="row"><input aria-label="SHA-256 (64 hex)" placeholder="SHA-256 (64 hex)" value={hash} onChange={e => setHash(e.target.value.trim())} className="mono" /><input aria-label="Label" placeholder="Label" value={label} onChange={e => setLabel(e.target.value)} />
          <button className="btn sm prism" disabled={busy || !/^[0-9a-fA-F]{64}$/.test(hash)} onClick={() => run(() => api<{ matchedExisting: number }>('/admin/hash-blocklist', { method: 'POST', body: { sha256: hash, label } }), 'Added', x => { setHash(''); setLabel(''); hl.reload(); r.reload(); if (x?.matchedExisting) tell(`${x.matchedExisting} stored file(s) matched and were blocked`); })}>Add</button></div>
        <div className="mlist mt">{hl.data?.map(h => <div key={h.sha256} className="mitem"><div className="grow"><code className="mono">{h.sha256.slice(0, 20)}…</code><small>{h.label} · {h.addedBy} · {ago(h.at)}</small></div>{canRemove && <button className="btn sm ghost" disabled={busy} onClick={async () => { const why = (await ask('Removing a known-abuse file lets it be uploaded again. Security staff only. Why? (at least 5 characters, recorded in Change history)') ?? '').trim(); if (why.length >= 5) run(() => api(`/admin/hash-blocklist/${h.sha256}?reason=${encodeURIComponent(why)}`, { method: 'DELETE' }), 'Removed', hl.reload); }}>Remove</button>}</div>)}</div>
      </Card>
    </div>
    <SameVideosCard />
    <CountedViewsCard />
  </>;
}

type AddonStat = { on: boolean; week: number; alertedNow?: number };
function ScheduledPostsCard() {
  const r = useApi<{ enabled: boolean; maxDays: number; maxPhotos: number; items: { id: string; author: string; text: string; publishAt: number; photos: number }[] }>('/admin/scheduled-posts');
  return <Card title="Scheduled posts & multi-photo" extra={<Fresh r={r} />}>
    <p className="note">Posts people have planned for later. Only the author sees one until then. Whether people may do this, and how far ahead, is in <a className="link" href="#/userapp">App settings for people</a>.</p>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <>
      <div className="row" style={{ gap: 8, marginBottom: 8 }}>{r.data.enabled ? <Pill tone="mint">scheduling on</Pill> : <Pill tone="gray">scheduling off</Pill>}<small>up to {r.data.maxDays} days ahead · max {r.data.maxPhotos} photos per post</small></div>
      {r.data.items.length === 0 ? <p className="muted">Nothing scheduled right now.</p> :
      <table><thead><tr><th>Goes live</th><th>Author</th><th>Caption</th><th>Photos</th></tr></thead><tbody>
        {r.data.items.map(x => <tr key={x.id}><td className="mono">{new Date(x.publishAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td><td>{x.author}</td><td>{x.text}</td><td className="num">{x.photos}</td></tr>)}
      </tbody></table>}
    </>}
  </Card>;
}

function Extras() {
  const may = useMay();
  const r = useApi<{ glow: Record<string, AddonStat>; hush: Record<string, AddonStat> }>('/admin/addons');
  const q = useApi<{ day: string; question: string; custom: boolean; answers: number }[]>('/admin/addons/spark'); const { run, busy } = useAct();
  const [edit, setEdit] = useState<Record<string, string>>({}); const fc = useApi<{ items: { id: string; purpose?: string; switchOn: boolean }[] }>(may('config.read') ? '/admin/features/center' : null);
  const about = useMemo(() => Object.fromEntries((fc.data?.items ?? []).map(i => [i.id, i])), [fc.data]);
  const flip = (k: string, name: string, was: boolean) => { const on = about[k]?.switchOn ?? was;
    return <Toggle label={name} on={on} disabled={busy || !about[k]} onClick={() => run(async () => api(`/admin/features/center/${encodeURIComponent(k)}/switch`, { method: 'PUT', body: { on: !on, reason: await noted(`${on ? 'Turn OFF' : 'Turn ON'}: ${name}`) } }), `${name} is ${on ? 'off' : 'on'} now`, fc.reload)} />; };
  const names: Record<string, [string, string]> = { dailySpark: ['Daily Spark', 'addons.glow.dailySpark'], capsules: ['Time Capsules', 'addons.glow.capsules'], kudos: ['Kudos', 'addons.glow.kudos'],
    pacts: ['Pacts', 'addons.hush.pacts'], tab: ['Hush Tab', 'addons.hush.tab'], safeArrival: ['Safe Arrival', 'addons.hush.safeArrival'] };
  const today = msToIst(Date.now()).slice(0, 10);
  const batches = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17];
  type AddonBatch = { title: string; module: string; items: { name: string; flag: string; on: boolean; week: number }[] };
  const ADDON_GET: Record<number, () => Promise<AddonBatch>> = { 2: () => api<AddonBatch>('/admin/addons/b2'), 3: () => api<AddonBatch>('/admin/addons/b3'), 4: () => api<AddonBatch>('/admin/addons/b4'), 5: () => api<AddonBatch>('/admin/addons/b5'), 6: () => api<AddonBatch>('/admin/addons/b6'), 7: () => api<AddonBatch>('/admin/addons/b7'), 8: () => api<AddonBatch>('/admin/addons/b8'), 9: () => api<AddonBatch>('/admin/addons/b9'), 10: () => api<AddonBatch>('/admin/addons/b10'), 11: () => api<AddonBatch>('/admin/addons/b11'), 12: () => api<AddonBatch>('/admin/addons/b12'), 13: () => api<AddonBatch>('/admin/addons/b13'), 14: () => api<AddonBatch>('/admin/addons/b14'), 15: () => api<AddonBatch>('/admin/addons/b15'), 16: () => api<AddonBatch>('/admin/addons/b16'), 17: () => api<AddonBatch>('/admin/addons/b17') };   // one literal api() per batch (r236 api-map reads each)
  const [more, setMore] = useState<({ n: number; title: string; module: string; items: { name: string; flag: string; on: boolean; week: number }[] } | { n: number; error: string })[]>([]);
  useEffect(() => { Promise.all(batches.map(n => ADDON_GET[n]().then(r => ({ n, ...r })).catch(e => ({ n, error: (e as Error).message })))).then(setMore); }, []);
  return <>
    <p className="note">Turn one on and people see it in the app at once. Turn it off and it disappears; what people made with it is kept. For one group of people only, use <a className="link" href="#/userapp">App settings for people</a>.</p>
    <div className="grid g2">
      {(['glow', 'hush'] as const).map(m => <Card key={m} title={m === 'glow' ? 'Glow add-ons' : 'Hush add-ons'} extra={<LivePill />}>
        {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <div className="mlist">
          {Object.entries(r.data[m]).map(([k, v]) => <div key={k} className="mitem"><div className="grow"><b>{names[k]?.[0] ?? switchName(k)}</b><small>{codeWord(about[names[k]?.[1] ?? '']?.purpose)}</small></div>
            <small>{v.week} this week{v.alertedNow ? ` · ${v.alertedNow} overdue now` : ''}</small>{flip(names[k]?.[1] ?? `addons.${m}.${k}`, names[k]?.[0] ?? switchName(k), v.on)}</div>)}
        </div>}
      </Card>)}
    </div>
    <div className="grid g2">{more.map(b => 'error' in b ? <Card key={b.n} title={`Batch ${b.n}`}><ApiErr msg={b.error} retry={() => location.reload()} /></Card>
      : <Card key={b.n} title={`${b.module === 'glow' ? 'Glow' : 'Hush'} · ${b.title}`} extra={<LivePill />}><div className="mlist">{b.items.map(i => <div key={i.flag} className="mitem"><div className="grow"><b>{i.name}</b><small>{codeWord(about[i.flag]?.purpose)}</small></div><small>{i.week} this week</small>{flip(i.flag, i.name, i.on)}</div>)}</div></Card>)}</div>
    <ScheduledPostsCard />
    <Card title="Daily Spark questions" extra={<Fresh r={q} />}>
      <p className="note">Days without a custom question use the built-in rotation. Changing today's question keeps existing answers.</p>
      {q.error ? <ApiErr msg={q.error} retry={q.reload} /> : !q.data ? <p className="loading">Loading…</p> :
      <table><thead><tr><th>Day</th><th>Question</th><th>Answers</th><th /></tr></thead><tbody>
        {q.data.map(x => <tr key={x.day} className={x.day < today ? 'dim' : ''}><td className="mono">{x.day}{x.day === today ? <> <Pill tone="violet">today</Pill></> : null}</td>
          <td>{x.day >= today ? <input style={{ width: '100%' }} aria-label="Question of the day" value={edit[x.day] ?? x.question} onChange={e => setEdit({ ...edit, [x.day]: e.target.value })} /> : x.question} {x.custom ? <Pill tone="amber">custom</Pill> : null}</td>
          <td className="num">{x.answers}</td>
          <td className="r">{x.day >= today && <div className="row">
            <button className="btn sm prism" disabled={busy || !(edit[x.day] ?? '').trim() || edit[x.day] === x.question} onClick={() => run(() => api('/admin/addons/spark', { method: 'PUT', body: { day: x.day, text: edit[x.day] } }), 'Saved successfully.', q.reload)}>Save</button>
            {x.custom && <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/addons/spark/${x.day}`, { method: 'DELETE' }), 'Back to rotation', q.reload)}>Reset</button>}</div>}</td></tr>)}
      </tbody></table>}
    </Card>
  </>;
}

type IncidentRow = { id: string; severity: string; kind: string; title: string; detail: string; status: string; userId: string | null; timeline: { at: number; by: string; note: string }[]; at: number; resolvedAt: number | null };
function Incidents() {
  const first = useUrgentFirst('incidents');
  const [status, setStatus] = useState('active'); const r = useApi<IncidentRow[]>('/admin/incidents?status=' + status); const { run, busy } = useAct();
  const [f, setF] = useState({ title: '', severity: 'medium', detail: '' }); const [notes, setNotes] = useState<Record<string, string>>({});
  const tone: Record<string, string> = { critical: 'red', high: 'red', medium: 'amber', low: 'gray' };
  const upd = (i: IncidentRow, body: Record<string, string>) => run(() => api(`/admin/incidents/${i.id}`, { method: 'PATCH', body: { ...body, note: notes[i.id] ?? '' } }), 'Updated', () => { setNotes({ ...notes, [i.id]: '' }); r.reload(); });
  return <>
    <p className="note">Playbooks: <code>docs/RUNBOOK.md</code>. Auto-opened for blocklisted uploads, scanner child-safety flags and mass-messaging waves.</p>
    <div className="grid g2-1">
      <Card title={r.data ? `${r.data.length} ${status} incidents` : 'Incidents'} extra={<div className="row"><Fresh r={r} /><select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['active', 'open', 'investigating', 'resolved', 'all'].map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select></div>}>
        {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> : <div className="mlist">
          {first(r.data, i => i.status !== 'resolved' && i.id).map(i => <div key={i.id} className="mitem" style={{ alignItems: 'flex-start' }}>
            <div className="grow"><div className="row"><Pill tone={tone[i.severity] ?? 'gray'}>{i.severity}</Pill><b>{i.title}</b><St v={i.status} /></div>
              <small className="muted">{codeWord(i.kind)} · opened {ago(i.at)}{i.userId ? ` · user ${i.userId}` : ''}</small>{i.detail && <small style={{ whiteSpace: 'pre-wrap' }}>{i.detail}</small>}{i.status !== 'resolved' ? <WorkLine q="incidents" id={i.id} at={i.at} label={i.title} /> : null}
              <ul className="small" style={{ margin: '6px 0 0', paddingLeft: 16 }}>{i.timeline.map((t, k) => <li key={k}><span className="muted">{when(t.at)} · {t.by}:</span> {t.note}</li>)}</ul>
              {i.status !== 'resolved' && <div className="row mt"><input aria-label="Timeline note" placeholder="Timeline note" value={notes[i.id] ?? ''} onChange={e => setNotes({ ...notes, [i.id]: e.target.value })} style={{ flex: 1 }} />
                <button className="btn sm ghost" disabled={busy || !(notes[i.id] ?? '').trim()} onClick={() => upd(i, {})}>Add note</button>
                {i.status === 'open' && <button className="btn sm ghost" disabled={busy} onClick={() => upd(i, { status: 'investigating' })}>Investigating</button>}
                <button className="btn sm prism" disabled={busy} onClick={() => upd(i, { status: 'resolved' })}>Resolve</button></div>}
            </div>
          </div>)}
          {!r.data.length && <p className="empty">No {status} incidents.</p>}
        </div>}
      </Card>
      <Card title="Open an incident">
        <label className="lbl">Title</label><input aria-label="What's happening" value={f.title} onChange={e => setF({ ...f, title: e.target.value })} placeholder="What's happening" />
        <label className="lbl">Severity</label><select aria-label="Severity" value={f.severity} onChange={e => setF({ ...f, severity: e.target.value })}>{['low', 'medium', 'high', 'critical'].map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select>
        <label className="lbl">Details</label><textarea aria-label="Details" rows={4} value={f.detail} onChange={e => setF({ ...f, detail: e.target.value })} />
        <button className="btn prism mt" disabled={busy || f.title.trim().length < 3} onClick={() => run(() => api('/admin/incidents', { method: 'POST', body: f }), 'Incident opened', () => { setF({ title: '', severity: 'medium', detail: '' }); r.reload(); })}>Open incident</button>
      </Card>
    </div>
  </>;
}

function Revenue() {
  // #98 / R29: one fee, the one the server books (money settings feePercent). The old settings/monetisation copy and the demo chart are gone.
  // Figures from /admin/finance/overview: live paid orders and processed refunds (test and demo orders left out), in paise.
  const st = useApi<MoneySettings>('/admin/money/settings');
  const fin = useApi<{ revenue: { gross: number; net: number; platform: number; paidOrders: number; byMonth: { month: string; gross: number; fees: number; refunded: number; orders: number }[] } }>('/admin/finance/overview?months=6');
  const { run, busy } = useAct();
  return <Gate rs={[st, fin]}>{() => {
    const s = st.data!; const fee = s.feePercent; const rv = fin.data!.revenue; const months = rv.byMonth;
    const max = Math.max(1, ...months.map(m => m.fees));
    return <>
      <div className="kpis">
        <Kpi label="Gross sales" value={paise(rv.gross)} sub={`Live · ${rv.paidOrders} paid orders`} />
        <Kpi label="Platform fee" value={s.platformFees ? fee + '%' : 'Off'} sub="Money settings (what the server books)" />
        <Kpi label="Platform revenue" value={paise(rv.platform)} sub="Fees + LoopVib's own plans" />
        <Kpi label="Refunded" value={paise(rv.gross - rv.net)} sub="Processed refunds" />
      </div>
      <div className="grid g2-1">
        <Card title="Platform fees by month" extra={<Fresh r={fin} />}>{months.every(m => !m.orders)
          ? <p className="empty">No paid orders yet. Fees appear here month by month once payments are on (live orders only; test and demo orders are left out).</p>
          : <div className="vbars">{months.map(m => <div key={m.month}><span className="num">{paise(m.fees)}</span><i style={{ height: (m.fees / max) * 160 }} /><small>{m.month}</small></div>)}</div>}</Card>
        <Card title="Platform fee">
          <div className="fee">{[5, 8, 10, 12, 15].map(p => <button key={p} disabled={busy} className={'btn ' + (fee === p ? 'prism' : 'ghost')} aria-pressed={fee === p} onClick={() => p !== fee && run(() => api('/admin/money/settings', { method: 'PUT', body: { feePercent: p } }), `Platform fee set to ${p}%`, st.reload)}>{p}%</button>)}</div>
          <p className="note">Saved in Money settings and kept in the history; it stays as you set it (never reset on a restart or deploy). New sales only. Turn fees on or off in <a href="#/money">Money switches</a>.</p>
        </Card>
      </div>
    </>;
  }}</Gate>;
}

function Announcements() {
  const r = useApi<ApiAnnouncement[]>('/admin/announcements'); const may = useMay();
  const gated = useApi<{ id: string; acks: AckCounts }[]>(may('content.read') || may('security.read') ? '/admin/announcements/rules' : null);      // UX 61: who acknowledged, where it was asked
  const ackOf = (id: string) => gated.data?.find(g => g.id === id);
  const { run, busy } = useAct();
  const [t, setT] = useState(''); const [b, setB] = useState(''); const [aud, setAud] = useState('all');
  // UX lane 1: a broadcast can also be listed on the app's What's new page (switch whatsNew; the page shows only while it is on)
  const wn = useApi<{ ids: string[] }>('/admin/announcements/whats-new'); const [listNew, setListNew] = useState(false);
  const pick = (id: string, on: boolean) => run(() => api(`/admin/announcements/${encodeURIComponent(id)}/whats-new`, { method: 'PUT', body: { on } }), on ? "Listed on What's new" : "Taken off What's new", () => wn.reload());
  return <div className="grid g1-2">
    <Card title="Compose">
      <label className="lbl">Title</label><input aria-label="e.g. Scheduled maintenance Friday" value={t} onChange={e => setT(e.target.value)} placeholder="e.g. Scheduled maintenance Friday" />
      <label className="lbl">Message</label><textarea aria-label="What should people know?" rows={5} value={b} onChange={e => setB(e.target.value)} placeholder="What should people know?" />
      <label className="lbl">Audience</label><Tabs v={aud} set={setAud} opts={[['all', 'Everyone'], ['creators', 'Creators'], ['fans', 'Fans'], ['staff', 'Staff']]} />
      <label className="row mt" style={{ gap: 8 }}><input type="checkbox" checked={listNew} onChange={e => setListNew(e.target.checked)} />Also list it on What's new in the app</label>
      <button className="btn prism mt" disabled={busy || !t.trim() || !b.trim()} onClick={() => run(() => api<{ id?: string }>('/admin/announcements', { method: 'POST', body: { title: t.trim(), body: b.trim(), audience: aud } }), 'Broadcast sent', (x) => { setT(''); setB(''); r.reload(); if (listNew && x?.id) pick(x.id, true); })}><Icon name="announcements" size={16} />Broadcast</button>
      <p className="note">Sends an in-app notice to the chosen audience only (no push or e-mail). Creators = a published Drop, Flick or Blink, or a professional/organisation account; Fans = everyone else; Staff = staff roles.</p>
    </Card>
    <Card title="Broadcasts" extra={<Fresh r={r} />}>{r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> :
      <>{r.data.map(a => <div key={a.id} className="ann"><div className="row"><b>{a.title}</b><Pill tone="violet">{a.audience}</Pill>{wn.data?.ids.includes(a.id) ? <Pill tone="violet">What's new</Pill> : null}</div><p>{a.body}</p><small>{a.by} · {when(a.at)} IST</small>{ackOf(a.id) ? <div className="mt"><AckPeople aid={a.id} title={a.title} acks={ackOf(a.id)!.acks} /></div> : null}
        {wn.data ? <button className="btn sm ghost" disabled={busy} onClick={() => pick(a.id, !wn.data!.ids.includes(a.id))}>{wn.data.ids.includes(a.id) ? "Take off What's new" : "List on What's new"}</button> : null}</div>)}
        {!r.data.length && <p className="empty">No broadcasts yet.</p>}</>}</Card>
  </div>;
}

type Matrix = { areas: { key: string; label: string }[]; permissions: string[]; roles: string[]; matrix: Record<string, string[]>; custom: Record<string, { by: string; at: number }>; editable: boolean; granular: boolean };
function Roles() {
  const r = useApi<Matrix>('/admin/roles');
  const { run, busy } = useAct();
  return <Gate rs={[r]}>{() => {
    const m = r.data!;
    const permWords = (p: string) => { const [a, v] = p.split('.'); const l = m.areas.find(x => x.key === a)?.label ?? keyInWords(a); return `${l}: ${v === 'read' ? 'look' : v === 'write' ? 'change' : keyInWords(v ?? '').toLowerCase()}`; };
    const put = (role: string, perms: string[], msg: string) => run(() => api(`/admin/roles/${role}`, { method: 'PUT', body: { perms } }), msg, r.reload);
    return <Card title="What each role may do" extra={<div className="row"><LivePill /><PageActions><button className="btn sm ghost" onClick={() => exportLater('/admin/roles.csv', 'loopvib-role-permissions.csv').catch(e => tell(e.message))}>Export CSV</button></PageActions>{!m.granular && <Pill tone="amber">Staff roles off — owner only</Pill>}<span className="muted small">{m.editable ? 'Click a cell to grant or revoke' : 'You can only look — only the owner edits'}</span></div>}>
      <div className="mx"><table><thead><tr><th>Permission</th><th className="c">Owner</th>{m.roles.map(x => <th key={x} className="c">{cap(x.replace('_', ' '))}{m.custom[x] && <small className="muted"> · custom</small>}</th>)}</tr></thead><tbody>
        {m.permissions.map(p => <tr key={p}><td><b>{permWords(p)}</b></td>
          <td className="c"><button className="cell on" disabled aria-label={`Owner: ${permWords(p)}`}><Icon name="check" size={14} /></button></td>
          {m.roles.map(role => { const cur = m.matrix[role] ?? []; const on = cur.includes(p); return <td key={role} className="c">
          <button aria-label={`${keyInWords(role)}: ${permWords(p)}`} aria-pressed={on} className={'cell' + (on ? ' on' : '')} disabled={!m.editable || busy}
            onClick={() => put(role, on ? cur.filter(x => x !== p) : [...cur, p], `${keyInWords(role)}: ${on ? 'may no longer' : 'may now'} – ${permWords(p)}`)}>{on && <Icon name="check" size={14} />}</button></td>; })}</tr>)}
        {m.editable && <tr><td><b>Reset to defaults</b></td><td />{m.roles.map(role => <td key={role} className="c"><button className="btn sm ghost" disabled={busy || !m.custom[role]} onClick={async () => await sure(`Set ${role} back to its standard permissions? It counts at once for everybody with this role.`) && run(() => api(`/admin/roles/${role}/reset`, { method: 'POST' }), `${role} reset`, r.reload)}>Reset</button></td>)}</tr>}
      </tbody></table></div>
      <p className="note">A tick means people with that role may do it. The owner may always do everything, and only the owner can change this table or give somebody a role. “Look” is seeing a page, “change” is saving on it.</p>
    </Card>;
  }}</Gate>;
}

/* ---------- settings ---------- */
/* R151: only what something reads. The other sections (their views stay below) saved values that nothing on the server ever asked for. */
const SET_SECTIONS: [SettingsSection, string, string][] = [['moderation', 'Moderation', 'Reason codes staff choose from in Reports to review'],
];
function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <div className="frow" role="group" aria-label={label}><div className="grow"><b>{label}</b>{hint && <small>{hint}</small>}</div><div className="fctl">{children}</div></div>;      // role: a screen reader says the name of the setting before its box
}
function Chips({ items, set, ph, mono }: { items: string[]; set: (v: string[]) => void; ph: string; mono?: boolean }) {
  const [v, setV] = useState('');
  const add = () => { const t = v.trim(); if (t && !items.includes(t)) set([...items, t]); setV(''); };
  return <div className="chips">{items.map(w => <span key={w} className={'chip' + (mono ? ' mono' : '')}>{w}<button aria-label={'Remove ' + w} onClick={() => set(items.filter(x => x !== w))}><Icon name="x" size={12} /></button></span>)}
    <input aria-label="Add a word" value={v} onChange={e => setV(e.target.value)} onKeyDown={e => e.key === 'Enter' && add()} placeholder={ph} /><button className="btn sm ghost" onClick={add} disabled={!v.trim()}>Add</button></div>;
}
type Sec<K extends SettingsSection> = { v: Settings[K]; set: (p: Partial<Settings[K]>) => void };

function SGeneral({ v, set }: Sec<'general'>) {
  return <>
    <label className="lbl">Platform name</label><input aria-label="Platform name" className="wide" value={v.name} onChange={e => set({ name: e.target.value })} />
    <label className="lbl">Tagline</label><input aria-label="Tagline" className="wide" value={v.tagline} onChange={e => set({ tagline: e.target.value })} />
    <label className="lbl">Default language</label>
    <select aria-label="Default language" value={v.language} onChange={e => set({ language: e.target.value })}>{['English (India)', 'हिन्दी (Hindi)', 'தமிழ் (Tamil)', 'తెలుగు (Telugu)', 'বাংলা (Bengali)', 'मराठी (Marathi)', 'ಕನ್ನಡ (Kannada)'].map(l => <option key={l} value={l}>{codeWord(l)}</option>)}</select>
    <div className="mt" />
    <p className="note">Maintenance mode and read-only mode are on <a className="link" href="#/flags">Emergency stops</a>.</p>
    <div className="preview-brand"><Logo /><div><b>{v.name || '—'}</b><small>{v.tagline}</small></div></div>
  </>;
}
function SSecurity({ v, set }: Sec<'security'>) {
  return <>
    <Field label="Minimum password length" hint="Applies at next password change."><input aria-label="Minimum password length" type="number" min={8} max={64} value={v.minLength} onChange={e => set({ minLength: +e.target.value })} /> <span className="muted">chars</span></Field>
    <Field label="Require symbols & mixed case"><Toggle label="Require symbols" on={v.requireSymbols} onClick={() => set({ requireSymbols: !v.requireSymbols })} /></Field>
    <Field label="Forced rotation" hint="NIST guidance: avoid forced rotation unless compromise is suspected."><select aria-label="Forced rotation" value={v.rotationDays} onChange={e => set({ rotationDays: +e.target.value })}>{[0, 90, 180, 365].map(d => <option key={d} value={d}>{d ? d + ' days' : 'Never'}</option>)}</select></Field>
    <Field label="Session timeout" hint="Idle staff and creator sessions sign out after this."><select aria-label="Session timeout" value={v.sessionMins} onChange={e => set({ sessionMins: +e.target.value })}>{[15, 30, 60, 240, 720].map(m => <option key={m} value={m}>{m < 60 ? m + ' min' : m / 60 + ' h'}</option>)}</select></Field>
    <Field label="Passkeys (WebAuthn)" hint="Allow passwordless sign-in with device passkeys."><Toggle label="Passkeys" on={v.passkeys} onClick={() => set({ passkeys: !v.passkeys })} /></Field>
    <label className="lbl">MFA enforcement per role</label>
    <div className="rolegrid">{Object.entries(v.mfa).map(([r, on]) => <div key={r} className="rolecell"><span>{r}</span><Toggle label={'MFA ' + r} on={on} onClick={() => set({ mfa: { ...v.mfa, [r]: !on } })} /></div>)}</div>
  </>;
}
function SModeration({ v, set }: Sec<'moderation'>) {
  const [code, setCode] = useState(''); const [label, setLabel] = useState('');
  return <>
    <label className="lbl">Reason codes</label>
    <table><thead><tr><th>Code</th><th>Label</th><th /></tr></thead><tbody>
      {v.reasons.map((r, i) => <tr key={r.code}><td><code>{r.code}</code></td><td><input className="wide" aria-label="Reason text" value={r.label} onChange={e => set({ reasons: v.reasons.map((x, j) => j === i ? { ...x, label: e.target.value } : x) })} /></td>
        <td className="r"><button className="btn sm danger" onClick={() => set({ reasons: v.reasons.filter((_, j) => j !== i) })}>Remove</button></td></tr>)}
      <tr><td><input aria-label="R-NEW" value={code} onChange={e => setCode(e.target.value.toUpperCase())} placeholder="R-NEW" /></td><td><input aria-label="Description" className="wide" value={label} onChange={e => setLabel(e.target.value)} placeholder="Description" /></td>
        <td className="r"><button className="btn sm ghost" disabled={!code.trim() || !label.trim() || v.reasons.some(r => r.code === code.trim())} onClick={() => { set({ reasons: [...v.reasons, { code: code.trim(), label: label.trim() }] }); setCode(''); setLabel(''); }}>Add code</button></td></tr>
    </tbody></table>
  </>;
}
function SMonetisation(_: Sec<'monetisation'>) {
  // #98 / R29: these used to be a second, unused copy of the fee and payout settings. The server only reads Money settings.
  return <p className="note">The platform fee, payouts and money switches live in <a href="#/money">Money switches</a> and <a href="#/revenue">Revenue Pulse</a>; those are the values the server uses.</p>;
}
function SNotifications({ v, set }: Sec<'notifications'>) {
  const cats = Array.from(new Set([...Object.keys(v.push), ...Object.keys(v.email)]));
  return <>
    <table><thead><tr><th>Category</th><th className="c">Push</th><th className="c">Email</th></tr></thead><tbody>
      {cats.map(c => <tr key={c}><td><b>{c}</b></td>
        <td className="c">{c in v.push ? <Toggle label={'Push ' + c} on={v.push[c]} onClick={() => set({ push: { ...v.push, [c]: !v.push[c] } })} /> : <span className="muted">—</span>}</td>
        <td className="c">{c in v.email ? <Toggle label={'Email ' + c} on={v.email[c]} onClick={() => set({ email: { ...v.email, [c]: !v.email[c] } })} /> : <span className="muted">—</span>}</td></tr>)}
    </tbody></table>
    <div className="mt" />
    <Field label="Quiet hours" hint="Non-urgent push is held during this window (user local time). Security alerts always deliver.">
      <input type="time" aria-label="Quiet hours from" value={v.quietFrom} disabled={!v.quietOn} onChange={e => set({ quietFrom: e.target.value })} /><span className="muted">to</span><input type="time" aria-label="Quiet hours to" value={v.quietTo} disabled={!v.quietOn} onChange={e => set({ quietTo: e.target.value })} />
      <Toggle label="Quiet hours" on={v.quietOn} onClick={() => set({ quietOn: !v.quietOn })} /></Field>
    <NotReady>Push/email delivery needs the notification backend; defaults are stored only.</NotReady>
  </>;
}
function SContent({ v, set }: Sec<'content'>) {
  return <>
    <label className="lbl">Maximum upload size</label>
    <div className="row"><input type="range" min={50} max={2048} step={50} value={v.maxUploadMb} onChange={e => set({ maxUploadMb: +e.target.value })} /><b className="num">{v.maxUploadMb >= 1024 ? (v.maxUploadMb / 1024).toFixed(1) + ' GB' : v.maxUploadMb + ' MB'}</b></div>
    <label className="lbl">Allowed file types</label>
    <div className="rolegrid">{Object.entries(v.types).map(([t, on]) => <div key={t} className="rolecell"><span>{t}</span><Toggle label={t} on={on} onClick={() => set({ types: { ...v.types, [t]: !on } })} /></div>)}</div>
    <div className="mt" />
    <Field label="Synthetic-media labelling required" hint="AI-generated or AI-altered media must carry a visible “Made with AI” label before release."><Toggle label="Synthetic labelling" on={v.syntheticLabel} onClick={() => set({ syntheticLabel: !v.syntheticLabel })} /></Field>
    <label className="lbl">Minimum Loop Score for public release</label>
    <div className="row"><input type="range" min={0} max={100} value={v.minLoopScore} onChange={e => set({ minLoopScore: +e.target.value })} /><b className="num">{v.minLoopScore}</b></div>
    <p className="note">Loops scoring below this stay in private testing until the creator revises them.</p>
  </>;
}
function SPrivacy({ v, set }: Sec<'privacy'>) {
  return <>
    <label className="lbl">Data retention for inactive raw uploads</label>
    <div className="row"><input type="range" min={30} max={365} step={15} value={v.retentionDays} onChange={e => set({ retentionDays: +e.target.value })} /><b className="num">{v.retentionDays} days</b></div>
    <Field label="DSAR response SLA" hint="Deadline for access/deletion requests. GDPR max is 30 days; DPDP (India) rules may be shorter."><input aria-label="DSAR response SLA" type="number" min={1} max={45} value={v.dsarSlaDays} onChange={e => set({ dsarSlaDays: +e.target.value })} /> <span className="muted">days</span></Field>
    <label className="lbl">Teen space protections (under 18)</label>
    <Field label="DMs from non-followers off" hint="Adults the teen does not follow cannot message them."><Toggle label="Teen DMs" on={v.teenDmOff} onClick={() => set({ teenDmOff: !v.teenDmOff })} /></Field>
    <Field label="Private account by default"><Toggle label="Teen private" on={v.teenPrivateDefault} onClick={() => set({ teenPrivateDefault: !v.teenPrivateDefault })} /></Field>
    <Field label="No precise location tagging"><Toggle label="Teen location" on={v.teenNoLocation} onClick={() => set({ teenNoLocation: !v.teenNoLocation })} /></Field>
  </>;
}
function SIntegrations({ v, set }: Sec<'integrations'>) {
  return <>
    <NotReady>No OAuth provider has credentials configured in this environment. “Enabled” only controls whether the button would be offered once connected.</NotReady>
    <table className="mt"><thead><tr><th>Provider</th><th>Connection</th><th className="c">Offer at sign-in</th></tr></thead><tbody>
      {v.providers.map((p, i) => <tr key={p.key}><td><b>{p.label}</b><small className="mono">{p.key}</small></td>
        <td>{p.connected ? <Pill tone="mint">connected</Pill> : <Pill tone="gray">not connected</Pill>}</td>
        <td className="c"><Toggle label={p.label} on={p.enabled} onClick={() => set({ providers: v.providers.map((x, j) => j === i ? { ...x, enabled: !x.enabled } : x) })} /></td></tr>)}
    </tbody></table>
  </>;
}
function SBranding({ v, set }: Sec<'branding'>) {
  const keys = Object.keys(v) as (keyof Settings['branding'])[];
  return <>
    <div className="swatches">{keys.map(k => <label key={k} className="swatch"><i style={{ background: v[k] }} /><div><b>--{k}</b><small className="mono">{v[k].toUpperCase()}</small></div>
      <input type="color" value={v[k]} onChange={e => set({ [k]: e.target.value })} aria-label={k} /></label>)}</div>
    <label className="lbl">Preview</label>
    <div className="bpreview" style={{ ['--bp' as string]: `linear-gradient(135deg, ${v.violet}, ${v.pink} 60%, ${v.tangerine})` }}>
      <div className="bp-hero"><span style={{ color: v.lime }} className="eyebrow">Loop Score 82</span><h2>Your World. Your People. Your Moments.</h2>
        <div className="row"><span className="bp-btn">Open Loop</span><span className="bp-chip" style={{ background: v.mint }}>Approved</span><span className="bp-chip" style={{ background: v.lime, color: '#120F24' }}>New</span></div></div>
      <div className="bp-bar"><i /></div>
    </div>
    <p className="note">Preview only — production apps read tokens from docs/DESIGN_SYSTEM.md at build time.</p>
  </>;
}
function SAdmins({ v, set }: Sec<'admins'>) {
  const [email, setEmail] = useState('');
  return <>
    <table><thead><tr><th>Staff</th><th>Role</th><th>MFA</th><th>Last sign-in</th><th /></tr></thead><tbody>
      {v.staff.map((st, i) => { const upd = (p: Partial<Staff>) => set({ staff: v.staff.map((x, j) => j === i ? { ...x, ...p } : x) }); return <tr key={st.id}>
        <td><div className="who"><span className="av">{st.name[0]}</span><div><b>{st.name}</b><small>{st.email}</small></div></div></td>
        <td><select aria-label="Role" value={st.role} disabled={st.id === 's1'} onChange={e => upd({ role: e.target.value as Staff['role'] })}>{STAFF_ROLES.map(r => <option key={r} value={r}>{codeWord(r)}</option>)}</select></td>
        <td>{st.mfa ? <Pill tone="mint">on</Pill> : <button className="btn sm ghost" onClick={() => upd({ mfa: true })}>Require MFA</button>}</td>
        <td className="muted">{st.last ? when(st.last) : 'Invited'}</td>
        <td className="r">{st.id !== 's1' && <button className="btn sm danger" onClick={() => set({ staff: v.staff.filter((_, j) => j !== i) })}>Remove</button>}</td></tr>; })}
    </tbody></table>
    <div className="row mt"><input aria-label="new.staff@vibeloop" value={email} onChange={e => setEmail(e.target.value)} placeholder="new.staff@vibeloop" /><button className="btn sm ghost" disabled={!/^\S+@\S+$/.test(email)} onClick={() => { set({ staff: [...v.staff, { id: 's' + Date.now(), email, name: email.split('@')[0], role: 'Read-only', mfa: true, last: '' }] }); setEmail(''); }}>Invite as Read-only</button></div>
    <p className="note">Invites are recorded only — email delivery needs the backend. The primary super admin cannot be demoted.</p>
  </>;
}
const SEC_VIEWS: { [K in SettingsSection]: (p: Sec<K>) => ReactNode } = { general: SGeneral, security: SSecurity, moderation: SModeration, monetisation: SMonetisation, notifications: SNotifications, content: SContent, privacy: SPrivacy, integrations: SIntegrations, branding: SBranding, admins: SAdmins };

function SettingsPanel<K extends SettingsSection>({ section, saved, reload }: { section: K; saved: Settings[K]; reload: () => void }) {
  const { run, busy } = useAct();
  const [draft, setDraft] = useState(saved);
  const dirty = JSON.stringify(draft) !== JSON.stringify(saved);
  const View = SEC_VIEWS[section] as (p: Sec<K>) => ReactNode;
  const meta = SET_SECTIONS.find(x => x[0] === section)!;
  return <Card title={meta[1]} extra={<div className="row"><LivePill />{dirty ? <Pill tone="amber">Unsaved changes</Pill> : <Pill tone="gray">Saved</Pill>}</div>} className="setpanel">
    <p className="note">{meta[2]}. Stored at <code>settings/{section}</code>.</p>
    <View v={draft} set={p => setDraft(d => ({ ...d, ...p }))} />
    <ReviewSave was={saved} now={draft} dirty={dirty} busy={busy} msg="All changes saved. Every save is written to Change history." onDiscard={() => setDraft(saved)} onSave={() => run(() => kvPut('settings', section, draft), 'Saved successfully.', reload)} label="Save changes" />
  </Card>;
}
function SettingsPage() {
  const { sub } = useContext(RouteCtx);
  const st = useSettings();
  const sec = (SET_SECTIONS.some(x => x[0] === sub) ? sub : 'moderation') as SettingsSection;
  return <div className="setgrid">
    <nav className="subnav card">{SET_SECTIONS.map(([k, l]) => <a key={k} href={'#/settings/' + k} className={k === sec ? 'on' : ''}><Icon name={k} size={16} /><span>{l}</span></a>)}</nav>
    <Gate rs={[st]}>{() => <SettingsPanel key={sec + JSON.stringify(st.settings![sec])} section={sec} saved={st.settings![sec]} reload={st.reload} />}</Gate>
  </div>;
}

/* ---------- emoji ---------- */
function Moji({ id, size = 40, uid }: { id: number; size?: number; uid: string }) {
  return <span className="moji" style={{ width: size, height: size }} dangerouslySetInnerHTML={{ __html: vibemojiSvg(id, uid) }} />;
}
function Emoji() {
  const kv = useKv<{ enabled: boolean }>('emoji');
  const { run, busy } = useAct();
  const [q, setQ] = useState(''); const [cat, setCat] = useState('All');
  const [sel, setSel] = useState<number | null>(() => { const m = location.hash.match(/[?&]open=(\d+)/); return m ? +m[1] : null; });
  const list = VIBEMOJI.filter(e => (cat === 'All' || e.category === cat) && (e.name + ' ' + e.id).toLowerCase().includes(q.toLowerCase()));
  const d = sel ? VIBEMOJI[sel - 1] : null;
  const off = (id: number) => kv.data?.[String(id)]?.enabled === false;
  const offCount = Object.values(kv.data ?? {}).filter(v => v?.enabled === false).length;
  if (kv.error) return <ApiErr msg={kv.error} retry={kv.reload} />;
  return <>
    <Card title="Reaction set" extra={<span className="muted small">Shown on Loops, Sparks and chat</span>}>
      <div className="reacts">{REACTIONS.map(r => <button key={r.key} className="react" onClick={() => setSel(r.id)}><Moji id={r.id} size={44} uid={'r' + r.key} /><b>{r.label}</b><small className="mono">{r.key} · #{r.id}</small></button>)}</div>
    </Card>
    <div className={'grid ' + (d ? 'g2-1' : '')}>
      <Card title={`${list.length} of ${VIBEMOJI.length} VibeMoji`} extra={<div className="row"><LivePill /><span className="muted small">{offCount} disabled</span><Search v={q} set={setQ} ph="Search name or #id" /></div>}>
        <div className="row catrow"><Tabs v={cat} set={setCat} opts={[['All', 'All'], ...VIBEMOJI_CATEGORIES.map(c => [c, c] as [string, string])]} /></div>
        <SavedFilterBar table="emoji" f={{ cat: [cat, setCat, 'All'], q: [q, setQ] }} />
        <div className="mojigrid">{list.map(e => <button key={e.id} title={e.name} className={'mcell' + (sel === e.id ? ' on' : '') + (off(e.id) ? ' off' : '')} onClick={() => setSel(e.id)}><Moji id={e.id} uid={'g'} /></button>)}
          {!list.length && <p className="empty">No VibeMoji match “{q}”.</p>}</div>
      </Card>
      {d && <Card title="Details" className="mdetail" extra={<button className="iconbtn" aria-label="Close" onClick={() => setSel(null)}><Icon name="x" size={16} /></button>}>
        <div className="mbig"><Moji id={d.id} size={160} uid="big" /></div>
        <h2 className="mname">{d.name}</h2>
        <div className="kv"><span>ID</span><b className="mono">#{d.id}</b><span>Category</span><b><Pill tone="violet">{d.category}</Pill></b><span>Recipe</span><b className="mono small">shape {d.shape} · pal {d.pal} · eyes {d.eyes} · mouth {d.mouth} · acc {d.acc}</b>
          <span>Reaction</span><b>{REACTIONS.find(r => r.id === d.id)?.label ?? '—'}</b></div>
        <Field label="Enabled in pickers" hint={off(d.id) ? 'Hidden from users. Existing uses still render.' : 'Visible in emoji pickers.'}><Toggle label="Enabled" disabled={busy || !kv.data} on={!off(d.id)} onClick={() => run(() => kvPut('emoji', String(d.id), { enabled: off(d.id), name: d.name }), `#${d.id} ${d.name} ${off(d.id) ? 'enabled' : 'disabled'}`, kv.reload)} /></Field>
        <div className="row mt">{[24, 32, 48, 64].map(z => <Moji key={z} id={d.id} size={z} uid={'s' + z} />)}</div>
        <VibeMojiPicture key={d.id} id={d.id} />
      </Card>}
    </div>
    <EmojiKeyboardAdmin />
  </>;
}

/* ---------- features ---------- */
const prdTone = (r?: string) => !r ? 'gray' : r === 'Admin' ? 'amber' : 'violet';
const prdLabel = (r?: string) => !r ? 'Planned' : r === 'Admin' ? 'Admin' : 'Preview';
function Features() {
  const kv = useKv<{ on: boolean }>('feature');
  const { run, busy } = useAct();
  const prdOn = (n: number) => kv.data?.['prd.' + n]?.on ?? !!PRD[n - 1]?.route;
  const featOn = (n: number) => kv.data?.['social.' + n]?.on ?? !!ALL_FEATURES.find(x => x.n === n)?.route;
  const flip = (k: string, on: boolean, name: string) => run(() => kvPut('feature', k, { on: !on, name }), `${name} ${on ? 'off' : 'on'}`, kv.reload);
  const [tab, setTab] = useState<'prd' | 'social'>(() => location.hash.includes('tab=social') ? 'social' : 'prd');
  const [q, setQ] = useState(''); const [f, setF] = useState<'all' | 'preview' | 'planned'>('all');
  const overlaps = ALL_FEATURES.filter(x => x.same).length;
  const social = ALL_FEATURES.filter(x => !x.same);
  const unique = PRD.length + social.length;
  const prev = PRD.filter(x => x.route && x.route !== 'Admin').length + social.filter(x => x.route).length;
  const admin = PRD.filter(x => x.route === 'Admin').length;
  const ql = q.toLowerCase();
  const fOk = (r?: string) => f === 'all' || (f === 'planned') === !r;
  const goPrd = (n: number) => { setTab('prd'); setF('all'); setQ(''); setTimeout(() => document.getElementById('prd-' + n)?.scrollIntoView({ block: 'center' }), 0); };
  return <>
    <div className="kpis">
      <Kpi label="Unique capabilities" value={String(unique)} sub={`${PRD.length} PRD + ${ALL_FEATURES.length} social − ${overlaps} overlaps`} />
      <Kpi label="Preview" value={String(prev)} sub="Mobile screen · no backend yet" />
      <Kpi label="Admin" value={String(admin)} sub="Staff admin panel" />
      <Kpi label="Planned" value={String(unique - prev - admin)} sub="Not built" />
    </div>
    <NotReady>No feature is “Live”: Preview means an on-device screen exists in the mobile build with no production backend. Flags are saved to <code>feature/&lt;key&gt;</code> via the API and kept in the history.</NotReady>
    {kv.error && <ApiErr msg={kv.error} retry={kv.reload} />}
    <div className="row"><Tabs v={tab} set={setTab} opts={[['prd', `Creator platform · ${PRD.length} (PRD)`], ['social', `Social · ${ALL_FEATURES.length}`]]} />
      <Search v={q} set={setQ} ph="Search features" /><Tabs v={f} set={setF} opts={[['all', 'All'], ['preview', 'Built'], ['planned', 'Planned']]} />
      <span className="muted small">{tab === 'prd' ? `${PRD.filter(x => prdOn(x.n)).length} flags on` : `${ALL_FEATURES.filter(x => !x.same && featOn(x.n)).length} flags on`}</span></div>
    {tab === 'prd' ? <div className="grid g2">{PRD_GROUPS.map(g => { const items = PRD.filter(x => x.group === g && fOk(x.route) && x.name.toLowerCase().includes(ql)); if (!items.length) return null;
      return <Card key={g} title={g} extra={<span className="muted small">{items.length} features</span>} className="fsec"><div className="fsec-bar" style={{ background: 'var(--prism)' }} />
        {items.map(x => <div key={x.n} id={'prd-' + x.n} className="frow"><span className="fn mono">{String(x.n).padStart(3, '0')}</span><div className="grow"><b>{x.name}</b>{x.route && x.route !== 'Admin' && <small>screen <code>{x.route}</code></small>}</div>
          <Pill tone={prdTone(x.route)}>{prdLabel(x.route)}</Pill>
          <Toggle label={'Flag ' + x.name} disabled={busy || !kv.data} on={prdOn(x.n)} onClick={() => flip('prd.' + x.n, prdOn(x.n), x.name)} /></div>)}
      </Card>; })}</div>
    : <div className="grid g2">{SECTIONS.map(sec => { const items = sec.features.filter(x => fOk(x.same ? PRD[x.same - 1].route : x.route) && (x.name + ' ' + x.desc).toLowerCase().includes(ql)); if (!items.length) return null; return <Card key={sec.key} title={sec.title} extra={<span className="muted small">{sec.sub}</span>} className="fsec">
      <div className="fsec-bar" style={{ background: sec.color }} />
      {items.map(x => <div key={x.n} className="frow"><span className="fn mono">{String(x.n).padStart(3, '0')}</span><div className="grow"><b>{x.name}</b><small>{x.desc}{x.route && <> · screen <code>{x.route}</code></>}</small></div>
        {x.same ? <button className="pill violet samepill" title={PRD[x.same - 1].name} onClick={() => goPrd(x.same!)}>Same as PRD #{x.same} →</button> : <>
        <Pill tone={x.route ? 'violet' : 'gray'}>{x.route ? 'Preview' : 'Planned'}</Pill>
        <Toggle label={'Flag ' + x.name} disabled={busy || !kv.data} on={featOn(x.n)} onClick={() => flip('social.' + x.n, featOn(x.n), x.name)} /></>}</div>)}
    </Card>; })}</div>}
  </>;
}

/* ---------- global search ---------- */
function GlobalSearch() {
  const { q: rq } = useContext(RouteCtx);
  const [q, setQ] = useState(rq);
  useEffect(() => setQ(rq), [rq]);
  const t = rq.trim().toLowerCase();
  const r = useApi<SearchResult>(t ? '/admin/search?q=' + encodeURIComponent(rq.trim()) : null);
  const found = useApi<{ items: ExactItem[] }>(t.length > 1 ? '/admin/exact?q=' + encodeURIComponent(rq.trim()) : null); const one = found.data?.items ?? [];
  useEffect(() => { if (one.length === 1) location.replace(exactHref(one[0])); }, [found.data]);      // the ID of one account or order: straight to its page
  const has = (...xs: (string | number)[]) => xs.join(' ').toLowerCase().includes(t) || matches(t, ...xs);   // task words, synonyms, one wrong letter (adminFind)
  const d = r.data;
  const groups: [string, string, { k: string; title: ReactNode; sub: ReactNode; tag?: ReactNode; href: string }[]][] = !t || !d ? [] : [
    ['Users', 'users', d.users.map(u => ({ k: u.id, title: u.name, sub: `${u.handle} · ${u.email} · ${cap(u.role)}`, tag: u.suspended ? <Pill tone="red">suspended</Pill> : <Pill tone="mint">active</Pill>, href: '#/users?open=' + u.id }))],
    ['Posts', 'moderation', d.posts.map(p => ({ k: p.id, title: p.text.slice(0, 80), sub: p.id, href: '#/moderation' }))],
    ['Loops', 'features', d.loops.map(l => ({ k: l.id, title: l.title, sub: l.id, href: '#/dashboard' }))],
    ['Promos', 'promos', (d.promos ?? []).map(p => ({ k: p.id, title: p.title, sub: `${p.id} · ${p.placement.join(', ')}`, tag: p.active ? <Pill tone="mint">active</Pill> : <Pill tone="gray">paused</Pill>, href: '#/promos?edit=' + p.id }))],
    ['Stores and products', 'shop', (d.shop ?? []).map(x => ({ k: 'sh' + x.id, title: x.title, sub: x.sub, tag: <Pill tone={x.state === 'open' || x.state === 'live' ? 'mint' : 'gray'}>{codeWord(x.state)}</Pill>, href: deskHref(x.desk, x.id) }))],
    ['Uploads', 'uploads', (d.uploads ?? []).map(m => ({ k: m.id, title: m.name ?? m.id, sub: `${m.kind} · ${m.mime} · ${bytes(m.size)}`, href: '#/uploads' }))],
    ['Audit entries', 'audit', d.audit.slice(0, 8).map(a => ({ k: 'a' + a.id, title: actionWords(a.action), sub: `#${a.id} · ${detailWords(a.detail)}`, href: '#/audit' }))],
    ['VibeMoji', 'emoji', VIBEMOJI.filter(e => has(e.name, e.category, '#' + e.id)).slice(0, 12).map(e => ({ k: 'e' + e.id, title: <span className="row"><Moji id={e.id} size={24} uid="sr" />{e.name}</span>, sub: `#${e.id} · ${e.category}`, href: '#/emoji?open=' + e.id }))],
  ];
  useEffect(() => { if (t) noteSearch(localStorage, rq); }, [rq]); const [mine, setMine] = useState(() => searches(localStorage));
  const extra = useCfgSearch(t);
  const mextra = useMoneySearch(t);
  const cextra = useContentSearch(t);
  if (d) groups.splice(1, 0, ...extra, ...mextra, ...cextra);
  const total = groups.reduce((a, g) => a + g[2].length, 0);
  return <>
    <Card><form className="bigsearch" onSubmit={e => { e.preventDefault(); location.hash = '#/search?q=' + encodeURIComponent(q); }}><Icon name="search" size={20} /><input aria-label="Search users, content, pages, tickets, reviews, promos, plans, config, emoji…" autoFocus value={q} onChange={e => setQ(e.target.value)} placeholder="Search users, content, pages, tickets, reviews, promos, plans, config, emoji…" /><button className="btn sm prism">Search</button></form>
      <p className="note">{!t ? 'Users (name, email, @handle), posts, Loops, stores, products, promos, uploads and audit entries are searched on the server; settings, screens, switches, zones, creator tiers, words in other languages, local groups, Backstage Pass plans, Stash products, Boosts, Plugs, CMS pages, reviews, Speak Up tickets and the masked OTP log come from their admin APIs; features and VibeMoji from the bundled catalog.' : r.loading ? 'Searching…' : `${total} result${total === 1 ? '' : 's'} for “${rq.trim()}” across ${groups.filter(g => g[2].length).length} groups.`}</p></Card>
    {!t && (mine.recent.length || mine.saved.length) ? <Card title="Your searches" extra={<button className="btn sm ghost" onClick={() => { clearSearches(localStorage); setMine(searches(localStorage)); }}>Clear</button>}><div className="row wrap">{[...mine.saved.map(x => ['Saved', x]), ...mine.recent.map(x => ['Recent', x])].map(([k, x]) => <a key={k + x} className="pill" href={'#/search?q=' + encodeURIComponent(x)} title={k}>{k === 'Saved' ? <Icon name="star" size={12} filled /> : null}{x}</a>)}</div><p className="note">Kept only in this browser: the words, never the results.</p></Card> : null}
    {t ? <button className="btn sm ghost" onClick={() => { saveSearch(localStorage, rq); setMine(searches(localStorage)); }}><Icon name="star" size={14} /> Save this search</button> : null}
    {one.length > 1 ? <Card title="This order has more than one store"><div className="mlist">{one.map(x => <a key={x.id} href={exactHref(x)} className="sres"><Icon name="search" size={16} /><div className="grow"><b>{x.title}</b><small>{x.sub}</small></div></a>)}</div></Card> : null}
    <div className="grid g2">{groups.filter(g => g[2].length).map(([label, icon, rows]) => <Card key={label} title={label} extra={<Pill tone="violet">{rows.length}</Pill>}>
      <div className="mlist">{rows.map(r => <a key={r.k} href={r.href} className="sres"><Icon name={icon} size={16} /><div className="grow"><b>{r.title}</b><small>{r.sub}</small></div>{r.tag}</a>)}</div></Card>)}</div>
    {r.error && <ApiErr msg={r.error} retry={r.reload} />}
    {t && d && !total && <Card><p className="empty">Nothing matches “{rq.trim()}”.</p></Card>}
  </>;
}


/* ===================== App control — server-driven config ===================== */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type J = any;
const MODS = ['social', 'chat'] as const;
const FEATURE_KEYS = ['dswitch', 'swipeWorlds', 'chatBubble', 'post2chat', 'draftBridge', 'focusSwitch', 'statuses', 'towns', 'viewOnce', 'sendLater', 'polls', 'fadeChat', 'chatLock', 'payouts', 'paidLoops', 'live',
  'money', 'subscriptions', 'store', 'tips', 'ads', 'platformFees', 'blog', 'news', 'appLinks', 'reviews', 'productReviews', 'vouches', 'speakUp', 'promos',
  'chatCopy', 'quickPolish', 'phrasebook', 'smartChips', 'slashCommands', 'mysteryDrop', 'togetherTimer', 'placeDrop', 'partyChat', 'readAloud', 'chatExport', 'hopBack', 'hopShare', 'outbox', 'fileDrop', 'lenses', 'autoEdit', 'miniVote', 'pin3', 'saveStack', 'loveTrail', 'moodDrop', 'emojiSuggest',
  'realtime', 'readReceipts', 'typing', 'voiceNotes', 'calls', 'push', 'e2ee', 'snaps', 'storyViewers', 'followRequests', 'liveCamera', 'demoMode', 'chatMedia', 'moodMedia', 'hushSettings',
  'feedDial', 'moodRing', 'echoes', 'hiddenVault', 'showNotReady', 'blinkChains', 'canvasPosts', 'watchParty', 'personas', 'videoRender', 'callsV2', 'darkroom', 'autoCaptions', 'rtlLayout',
  'searchV2', 'highlights', 'blinkStickers', 'wellbeing', 'copyrightFlow', 'commentsV2', 'notInterested', 'watchEvents', 'drafts', 'audioPosts', 'sounds', 'gifLibrary', 'moodCircle', 'richReplies', 'hoodWatch', 'places', 'orbit', 'shoppingTags', 'broadcastChannels'];
const FEATURE_DESC: Record<string, string> = {
  sealed: "Hush · Sealed encryption. Phones can't run it yet: turned on, nobody can send anything in Hush from the phone app. In a browser only text in encrypted chats is sent",
  rtlLayout: 'Right-to-left layout for Urdu, Kashmiri and Sindhi (opt-in until every screen is checked mirrored)',
  moodCircle: 'Hush · Mood Circle (choose who sees a Mood, hide from, mute, report)', richReplies: 'Glow · Photo + VibeMoji comments', hoodWatch: 'Hush · Hood Watch (rules, join approvals, mod deletes, ban list)',
  shoppingTags: 'Glow · Shopping tags on Drops (tag your Stash products; needs Stash on)', broadcastChannels: 'Hush · Broadcast channels (one-to-many updates, no ads)',
  searchV2: 'Search v2 (typo-tolerant people, suggestions, history)', highlights: 'Blink archive + Glints', gifLibrary: 'GIFs from uploads (shared pack reviewed first)', blinkStickers: 'Blink stickers (quiz/slider/question/countdown/link)', wellbeing: 'Wellbeing (daily limit, breaks, bedtime, quiet mode)', copyrightFlow: 'Copyright reports + counter-notices', commentsV2: 'Comment edit + pin', notInterested: 'Not interested (feed)', watchEvents: 'View + watch-time tracking', drafts: 'Draft sync', audioPosts: 'Audio posts', sounds: 'Sound library', places: 'Places: location search, map previews, Nearby', orbit: 'Orbit Map: friend location sharing (off until privacy sign-off)',
  feedDial: 'Glow · Feed Dial (users tune Mix: Friends to Discover, Calm to Hype)', moodRing: 'Mood Ring (live Mood colours avatar rings)', echoes: 'Glow · Echo (10-second voice reactions on Drops)',
  hiddenVault: 'Hush · Hidden Vault (PIN-locked chats, decoy PIN)', blinkChains: 'Glow · Blink Chains (friends add frames to one group story)', canvasPosts: 'Glow · Canvas posts (audio + caption layers on a Drop)',
  watchParty: 'Hush · Watch-party (watch a Flick together in sync)', personas: 'Personas (public / Inner Circle / work faces)', videoRender: 'Glow · Video render worker (bake trim/speed, faststart, poster frames)', callsV2: 'Hush · Calls v2 (auto-reconnect on network drop, speaker/earpiece, in-call status)', darkroom: 'Glow · Darkroom (crop/rotate/flip, stickers, drawing on posts)', autoCaptions: 'Glow · Auto captions for video Drops (self-hosted whisper.cpp on the render worker; off until CPU is measured)', showNotReady: 'Show "not ready yet" notices (testers only)',
  dswitch: 'Social and Chat module switch', swipeWorlds: 'Swipe between Social and Chat', chatBubble: 'Floating chat bubble over Glow (off by default — the Glow and Hush switch is the chat entry)', post2chat: 'Share a post into a chat',
  draftBridge: 'Carry drafts between modules', focusSwitch: 'Focus mode mutes the other module', statuses: 'Vibes (24h statuses)', towns: 'Towns (communities)', viewOnce: 'View-once messages',
  sendLater: 'Scheduled messages', polls: 'Polls in chats', fadeChat: 'Disappearing messages', chatLock: 'Lock a chat behind device auth', payouts: 'Creator payouts', paidLoops: 'Paid Loops', live: 'Live sessions',
  money: 'Money master switch (set from Money switches)', subscriptions: 'Backstage Pass plans', store: 'Stash creator store', tips: 'Props (tips)', ads: 'Boosts (sponsored cards)', platformFees: 'Platform fee on paid orders',
  blog: 'The Loopdown / Hush Notes (blog)', news: 'Fresh Wire (news)', appLinks: 'Get the Apps page', reviews: 'Reviews master switch', productReviews: 'Real Talk product reviews (needs Stash)', vouches: 'Vouches (creator reviews)', speakUp: 'Speak Up reports & tickets', promos: 'LoopVib brand promos',
  chatCopy: 'Hush · Copy & Paste', quickPolish: 'Hush · Quick Polish (on-device grammar)', phrasebook: 'Hush · Phrasebook (common phrases)', smartChips: 'Hush · Smart reply chips', slashCommands: 'Hush · Slash commands', mysteryDrop: 'Hush · Mystery Drop', togetherTimer: 'Hush · Together Timer', placeDrop: 'Hush · Place Drop (location card)', partyChat: 'Hush · Party Chat (24h group)', readAloud: 'Hush · Read Aloud', chatExport: 'Hush · Chat export', hopBack: 'Hop Back between modules', hopShare: 'Hop Share to latest chat', outbox: 'Offline Outbox', fileDrop: 'Hush · File Drop (1 GB)', lenses: 'Glow · Vibe Tints', autoEdit: 'Glow · Auto Edit for video', miniVote: 'Glow · Mini Vote polls', pin3: 'Glow · Pin 3', saveStack: 'Glow · Save Stack', loveTrail: 'Glow · Love Trail', moodDrop: 'Mood Drop', emojiSuggest: 'Emoji suggestions while typing',
  realtime: 'Realtime gateway (live messages over WebSocket)', readReceipts: 'Read receipts (seen ticks)', typing: 'Typing indicators', voiceNotes: 'Voice notes in chats', calls: 'Voice & video calls (WebRTC)', push: 'Push notifications (Expo)',
  e2ee: 'End-to-end encryption (1:1 text, only when both devices have keys)', snaps: 'Zaps (view-once photo drops)', storyViewers: 'Blink viewers list', followRequests: 'Follow requests for private accounts', liveCamera: 'Live camera with lens overlays', demoMode: 'Offline demo button on sign-in', chatMedia: 'Hush · Photos & videos in chats', moodMedia: 'Hush · Photo & video Moods', hushSettings: 'Hush · Control Room (Hush settings)',
};
const SCREEN_TABS = ['Home', 'Explore', 'Create', 'Motion', 'Profile', 'Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe', 'NewLoop', 'LoopDetail', 'FanReact', 'Archive', 'Copilot', 'Editor', 'Audio', 'Memory',
  'ReleaseGate', 'Earnings', 'Payout', 'Notifications', 'Settings', 'Loops', 'Library', 'Sparks', 'NewPost', 'Vault', 'ChatThread', 'Search', 'Live', 'Emoji', 'Features', 'Growth', 'Trust', 'Learn',
  'SettingsHub', 'ChatRoom', 'NewChat', 'ShareToChat', 'ChatSearch', 'Starred', 'MyCode', 'StatusCompose', 'StatusView', 'CreateTown', 'TownRoom', 'ChangeHandle', 'ChatSecurity', 'LanguageRegion',
  'BubbleMojiGallery', 'Accounts', 'CreatorHub', 'CreateHub'];
const SCREEN_KEYS = [...new Set([...SCREEN_TABS, ...APP_SCREENS])];   // R160: every screen of the app, the tabs first
const SCREEN_DESC: Record<string, string> = { CreatorHub: 'Creator Studio dashboard', CreateHub: 'Creator Tools', Vault: 'Keepers' };
const navDef = (xs: [string, string, string][]) => xs.map(([key, label, icon], i) => ({ key, label, icon, enabled: true, order: i + 1 }));
/** Mirrors the server's built-in BASE (backend/app/config_resolver.py) so the editor can show inherited values. */
const CFG_DEFAULTS: J = {
  modules: { social: true, chat: true },
  nav: { social: navDef([['Home', 'Home', 'home'], ['Explore', 'Explore', 'compass'], ['Create', 'Create', 'plus'], ['Motion', 'Motion', 'play'], ['Profile', 'Profile', 'user']]),
    chat: navDef([['Chats', 'Chats', 'message'], ['Friends', 'Friends', 'users'], ['Vibes', 'Vibes', 'sparkle'], ['Towns', 'Towns', 'town'], ['ChatMe', 'Me', 'user']]) },
  // V2 §0.2 tab sets (vlq #350), used only while features.navV2 is on
  navV2: { social: navDef([['Today', 'Today', 'home'], ['Explore', 'Explore', 'compass'], ['Create', 'Create', 'plus'], ['Spaces', 'Nooks', 'town'], ['Me', 'Me', 'user']]),
    chat: navDef([['Inbox', 'Inbox', 'message'], ['Rooms', 'Rooms', 'town'], ['Work', 'Work', 'users'], ['VaultTab', 'Vault', 'sparkle'], ['HushMe', 'Me', 'user']]) },
  screens: {}, features: {},   // R94 J3v2: never seeded ON; useLayerEditor fills them from the server registry's defaults
  limits: { maxAccounts: 5, maxGroupSize: 50, statusHours: 24, editWindowMin: 15, undoWindowMin: 60 }, fees: { platformFee: 0.08 }, languages: { strings: {} }, moduleNames: { social: 'Glow', chat: 'Hush' },
};
type ThemeMod = Record<string, string>;
type Preset = ThemeMod & { key: string; default: boolean };
const THEME_COLORS: Record<string, string[]> = { social: ['primary', 'secondary', 'tertiary', 'accent', 'bg', 'surface', 'ink'], chat: ['primary', 'secondary', 'accent', 'bg', 'surface', 'ink'] };
/** Mirrors THEME_PRESETS defaults in backend/app/config_resolver.py (base theme). */
CFG_DEFAULTS.designs = { stage: false, tiles: false, aura: false, saffron: false, clean: false, midnight: false, default: 'current', userChoice: true };
CFG_DEFAULTS.theme = {
  social: { preset: 'studio', primary: '#5B4CF5', secondary: '#7C6CFF', tertiary: '#A99BFF', accent: '#D4FF3F', bg: '#F5F5F7', surface: '#FFFFFF', ink: '#0A0A0F', navStyle: 'pill', radius: 'soft', density: 'comfy' },
  chat: { preset: 'mono', primary: '#0D9488', secondary: '#0EA5A0', accent: '#FF6B4A', bg: '#F3F6F6', surface: '#FFFFFF', ink: '#0B1416', navStyle: 'dock', radius: 'soft', density: 'comfy' },
};
const LIMIT_DESC: Record<string, string> = { maxAccounts: 'Accounts per email', maxGroupSize: 'Members per group chat', statusHours: 'Vibe lifetime (hours)', editWindowMin: 'Message edit window (min)', undoWindowMin: 'Unsend window (min)', nearbyMaxKm: 'Nearby max radius (km, ≤25)', orbitTtl1Min: 'Orbit timer option 1 (min, 0 = off)', orbitTtl2Min: 'Orbit timer option 2 (min, 0 = off)', orbitTtl3Min: 'Orbit timer option 3 (min, ≤1440)', orbitMaxViewers: 'Orbit friends per share', platformFee: 'Platform fee (fraction, 0.08 = 8%)' };
const LANG_NAMES: Record<string, string> = { en: 'English', hi: 'Hindi', ta: 'Tamil', te: 'Telugu', kn: 'Kannada', ml: 'Malayalam', mr: 'Marathi', bn: 'Bengali', gu: 'Gujarati', pa: 'Punjabi', ur: 'Urdu', es: 'Spanish', fr: 'French' };

const isObj = (x: unknown): x is Record<string, J> => !!x && typeof x === 'object' && !Array.isArray(x);
const clone = <T,>(x: T): T => (x === undefined ? x : JSON.parse(JSON.stringify(x)));
/** Same deep-merge as the server: dicts recurse, nav lists merge by item key and sort by order, everything else replaces. */
function cfgMerge(a: J, b: J): J {
  if (isObj(a) && isObj(b)) { const o: J = { ...a }; for (const k of Object.keys(b)) o[k] = k in a ? cfgMerge(a[k], b[k]) : clone(b[k]); return o; }
  if (Array.isArray(a) && Array.isArray(b) && [...a, ...b].every(x => isObj(x) && 'key' in x)) {
    const idx = new Map<string, J>(a.map(x => [x.key, { ...x }]));
    for (const x of b) idx.set(x.key, cfgMerge(idx.get(x.key) ?? {}, x));
    return [...idx.values()].sort((p, q) => (p.order ?? 99) - (q.order ?? 99));
  }
  return clone(b);
}
const withLabels = (cfg: J): J => { const c = clone(cfg); const s = c.languages?.strings ?? {}; for (const m of MODS) for (const it of c.nav?.[m] ?? []) it.label = s['nav.' + it.key] ?? it.label; return c; };
const humanize = (s: string) => s.replace(/([a-z])([A-Z])/g, '$1 $2').replace(/^./, c => c.toUpperCase());
const EN_SPECIAL: Record<string, string> = { 'dswitch.toSocial': 'Go to Social', 'dswitch.toChat': 'Go to Chat', 'common.TurnedOff': 'Turned off in your region', 'nav.ChatMe': 'Me' };
const enFor = (k: string) => EN_SPECIAL[k] ?? humanize(k.split('.').slice(1).join('.') || k);
type Zone = { name: string; countries: string[]; states?: string[] };
type Slab = { key: string; name: string; minFollowers: number; maxFollowers?: number };
type Langs = { available: string[]; default: string };
type LayersRes = { version: number; layers: Record<string, J> };

/** Read / write one query parameter of the hash route (e.g. #/navigation?layer=country:IN). */
const hp = (k: string) => new URLSearchParams(location.hash.split('?')[1] ?? '').get(k);
const setHp = (k: string, v: string | null) => {
  const [p, qs = ''] = location.hash.split('?'); const u = new URLSearchParams(qs);
  if (v) u.set(k, v); else u.delete(k);
  const s = u.toString(); location.hash = p + (s ? '?' + s : '');
};

function useLayerEditor() {
  useContext(RouteCtx); // re-render on hash change
  const layer = hp('layer') || 'base';
  const toast = useContext(ToastCtx);
  const { run, busy } = useAct();
  const lr = useApi<LayersRes>('/admin/config/layers');
  const zones = useApi<Record<string, Zone>>('/admin/zones');
  const slabs = useApi<Slab[]>('/admin/slabs');
  const langs = useApi<Langs>('/admin/languages');
  const reg = useApi<RegRow[]>('/admin/features/registry');       // R94 J3v2: what an unset feature really is (its code default, mostly OFF)
  const defaults = useMemo(() => ({ ...CFG_DEFAULTS, features: registryDefaults(reg.data) }), [reg.data]);
  const savedStr = JSON.stringify(lr.data?.layers[layer] ?? {});
  const [draft, setDraft] = useState<J>({});
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setDraft(JSON.parse(savedStr)); setErr(null); }, [savedStr, layer]);
  const exists = !!lr.data && layer in lr.data.layers;
  const isLang = layer.startsWith('lang:');
  const inherited = layer === 'base' ? defaults : cfgMerge(defaults, lr.data?.layers.base ?? {});
  const eff = withLabels(cfgMerge(inherited, draft));
  const upd = (f: (d: J) => void) => setDraft((d: J) => { const n = clone(d); f(n); return n; });
  const dirty = JSON.stringify(draft) !== savedStr;
  const [why, setWhy] = useState(''); useEffect(() => setWhy(''), [savedStr, layer]);
  const risk = useMemo(() => dirty ? riskyChanges(JSON.parse(savedStr), draft, k => reg.data?.find(r => r.key === k)?.sensitivity) : { risky: [], high: [] }, [dirty, savedStr, draft, reg.data]);      // UX 45
  const save = async () => {
    if (risk.high.length && !await sure(`Save for ${layerName(layer)}: ${risk.high.map(keyInWords).join(', ')}? This touches money, rights or what protects people.`)) return;
    const q = was(lr.data?.layers[layer]), w = risk.risky.length && why.trim() ? `${q ? '&' : '?'}why=${encodeURIComponent(why.trim())}` : '';
    return run(() => api<{ version: number }>(`/admin/config/${encodeURIComponent(layer)}${q}${w}`, { method: 'PUT', body: tagLike(draft, lr.data?.layers[layer]), asked: true }).catch(e => { setErr((e as Error).message); throw e; }),
      undefined, () => { setErr(null); setWhy(''); toast('Saved successfully.'); lr.reload(); });
  };
  const remove = () => run(() => api<{ version: number }>(`/admin/config/${encodeURIComponent(layer)}` + was(lr.data?.layers[layer]), { method: 'DELETE' }).catch(e => { setErr((e as Error).message); throw e; }),
    undefined, () => { toast('Deleted. These people have the normal settings again.'); lr.reload(); });
  return { layer, lr, zones, slabs, langs, draft, setDraft, upd, dirty, err, save, remove, why, setWhy, risk, discard: () => { setDraft(JSON.parse(savedStr)); setErr(null); }, saved: JSON.parse(savedStr) as Record<string, unknown>, exists, isLang, inherited, eff, busy, rs: [lr, zones, slabs, langs, reg] as Res<unknown>[] };
}
type LE = ReturnType<typeof useLayerEditor>;

function LayerBar({ e, note }: { e: LE; note: ReactNode }) {
  const [kind, val] = e.layer.includes(':') ? e.layer.split(':') : ['base', ''];
  const zs = Object.keys(e.zones.data!); const ss = e.slabs.data!.map(s => s.key); const ls = e.langs.data!.available.filter(l => l !== 'en');
  const first: Record<string, string> = { base: 'base', country: 'country:IN', zone: 'zone:' + zs[0], slab: 'slab:' + ss[0], lang: 'lang:' + (ls[0] ?? 'hi') };
  const go = (k: string) => setHp('layer', k === 'base' ? null : k);
  return <Card className="layerbar" title="Who this applies to" extra={<div className="row"><LivePill />
    {e.dirty ? <Pill tone="amber">Unsaved changes</Pill> : e.exists || e.layer === 'base' ? <Pill tone="gray">Saved</Pill> : <Pill tone="amber">New group · not saved</Pill>}</div>}>
    <p className="note">Settings apply in this order: <b>all India → zone → creator tier → language</b>. A later one wins over an earlier one. {note}</p>
    <div className="row">
      <div className="tabs">{(['base', 'country', 'zone', 'slab', 'lang'] as const).map(k => <button key={k} aria-pressed={kind === k} className={kind === k ? 'on' : ''} onClick={() => go(first[k])}>{LAYER_KIND[k]}</button>)}</div>
      {kind === 'zone' && <select aria-label="Zone" value={val} onChange={ev => go('zone:' + ev.target.value)}>{zs.map(z => <option key={z} value={z}>{z} · {e.zones.data![z].name}</option>)}</select>}
      {kind === 'slab' && <select aria-label="Slab" value={val} onChange={ev => go('slab:' + ev.target.value)}>{e.slabs.data!.map(s => <option key={s.key} value={s.key}>{s.key} · {s.name}</option>)}</select>}
      {kind === 'lang' && <select aria-label="Language" value={val} onChange={ev => go('lang:' + ev.target.value)}>{ls.map(l => <option key={l} value={l}>{l} · {LANG_NAMES[l] ?? l}</option>)}</select>}
      <span className="editing">Editing <code>{layerName(e.layer)}</code></span>
    </div>
    <div className="row mt small muted">Saved for:{Object.keys(e.lr.data!.layers).sort().map(k => <button key={k} aria-pressed={k === e.layer} className={'chip lchip' + (k === e.layer ? ' on' : '')} onClick={() => go(k)}>{layerName(k)}</button>)}</div>
    {e.err && <div className="errbox" role="alert">Server rejected the save: {e.err}</div>}
    {e.dirty ? <Changes was={e.saved} now={e.draft} /> : null}
    {e.risk.risky.length ? <label className="small whyline">Why? This change touches money, keys, rights or safety, so a reason is kept in the history (5 characters or more).
      <input aria-label="Why this change" maxLength={300} value={e.why} onChange={ev => e.setWhy(ev.target.value)} /></label> : null}
    <div className={'savebar' + (e.dirty ? ' dirty' : '')}>
      <span>{e.dirty ? `Unsaved changes for ${layerName(e.layer)}.` : 'Saving applies at once and is written to Change history.'}</span>
      <div className="row">{e.layer !== 'base' && e.exists && <button className="btn sm danger" disabled={e.busy} onClick={async () => { if (await sure(`Delete the settings of ${e.layer}? People there get the wider settings at once. The history can put them back.`)) e.remove(); }}>Delete this group's settings</button>}
        <button className="btn sm ghost" disabled={!e.dirty || e.busy} onClick={e.discard}>Discard</button>
        <button className="btn sm prism" disabled={!e.dirty || e.busy || (e.risk.risky.length > 0 && e.why.trim().length < 5) || MODS.some(m => { const v = e.isLang ? e.draft.languages?.strings?.['module.' + m] : e.draft.moduleNames?.[m]; return v !== undefined && !!modNameErr(v); })} onClick={e.save}>Save</button></div>
    </div>
  </Card>;
}
/** Small tri-state marker: whether this layer sets the value or inherits it. */
const LAYER_KIND = { base: 'Everyone', country: 'India', zone: 'Zone', slab: 'Creator tier', lang: 'Language' } as const;
/** Plain name for a stored layer key: "zone:IN-SOUTH" reads "Zone IN-SOUTH", "base" reads "Everyone". */
const layerName = (k: string) => { const [kind, id] = k.split(':'); const n = LAYER_KIND[kind as keyof typeof LAYER_KIND]; return !n ? k : kind === 'base' || kind === 'country' ? n : `${n} ${id ?? ''}`.trim(); };
const Src = ({ set }: { set: boolean }) => set ? <Pill tone="violet">changed here</Pill> : <Pill tone="gray">normal setting</Pill>;

function NavigationPage() {
  const e = useLayerEditor();
  return <Gate rs={e.rs}>{() => <>
    <LayerBar e={e} note={e.isLang ? 'A language layer can only rename items; renames are saved as nav.<Key> strings.' : 'The order, on/off and names here are saved for the group of people chosen above.'} />
    <ModuleNames e={e} />
    <div className="grid g2">{MODS.map(m => <NavModule key={m} e={e} mod={m} />)}</div>
    {!e.isLang && <NavV2 e={e} />}
  </>}</Gate>;
}
/** Module names shown in the app's D-Switch and titles (moduleNames, or module.* strings on a language layer). */
function modNameErr(v: string) {
  const t = v.trim();
  if (!t) return 'Required';
  if (t !== v) return 'Remove leading/trailing spaces';
  if (t.length > 16) return 'Max 16 characters';
  if (!/[\p{L}\p{N}]/u.test(t)) return 'Needs a letter or number';
  return null;
}
function ModuleNames({ e }: { e: LE }) {
  const inh = (m: string) => e.inherited.moduleNames?.[m] ?? CFG_DEFAULTS.moduleNames[m];
  const own = (m: string): string | undefined => e.isLang ? e.draft.languages?.strings?.['module.' + m] : e.draft.moduleNames?.[m];
  const val = (m: string) => own(m) ?? inh(m);
  const set = (m: string, v: string) => e.upd(d => {
    if (e.isLang) { d.languages ??= {}; d.languages.strings ??= {}; d.languages.strings['module.' + m] = v; }
    else { d.moduleNames = { ...(d.moduleNames ?? {}), [m]: v }; }
  });
  const clear = (m: string) => e.upd(d => {
    if (e.isLang) { delete d.languages?.strings?.['module.' + m]; }
    else if (d.moduleNames) { delete d.moduleNames[m]; if (!Object.keys(d.moduleNames).length) delete d.moduleNames; }
  });
  const label: Record<string, string> = { social: 'Social module name', chat: 'Chat module name' };
  return <Card title="Module names" className="modnames" extra={<Src set={MODS.some(m => own(m) !== undefined)} />}>
    <p className="note">Shown in the app’s D-Switch and screen titles. {e.isLang ? 'Saved as module.social / module.chat strings for this language.' : 'Saved for the group chosen above; a language can translate them.'}</p>
    <div className="row modnames-body">
      <div className="grow">{MODS.map(m => { const v = val(m); const er = modNameErr(v); return <label key={m} className="field" data-modname={m}>
        <span className="small muted">{label[m]}</span>
        <div className="row"><input aria-label={label[m]} value={v} maxLength={16} onChange={ev => set(m, ev.target.value)} />
          {own(m) !== undefined && <button className="linkbtn small" onClick={() => clear(m)}>clear</button>}</div>
        <small className={er ? 'bad' : 'muted'}>{er ?? `${v.trim().length}/16 · ${own(m) !== undefined ? 'changed here' : 'normal setting'}`}</small></label>; })}</div>
      <div className="dswitch-pv" aria-label="D-Switch preview">
        <span className="small muted">D-Switch preview</span>
        <div className="dswitch">{MODS.map((m, i) => <span key={m} className={i === 0 ? 'on' : ''}>{val(m).trim() || '—'}</span>)}</div>
      </div>
    </div>
  </Card>;
}
function NavModule({ e, mod, field = 'nav' }: { e: LE; mod: typeof MODS[number]; field?: 'nav' | 'navV2' }) {
  const items: J[] = e.eff[field]?.[mod] ?? CFG_DEFAULTS[field][mod];
  const modOn = e.eff.modules[mod] !== false;
  const write = (list: J[]) => e.upd(d => { d[field] ??= {}; d[field][mod] = list.map((x, i) => ({ key: x.key, label: x.label, icon: x.icon, enabled: x.enabled !== false, order: i + 1 })); });
  const move = (i: number, dir: number) => { const l = [...items]; [l[i], l[i + dir]] = [l[i + dir], l[i]]; write(l); };
  const setLabel = (i: number, label: string) => e.isLang
    ? e.upd(d => { d.languages ??= {}; d.languages.strings ??= {}; d.languages.strings['nav.' + items[i].key] = label; })
    : write(items.map((x, j) => j === i ? { ...x, label } : x));
  const modSet = e.draft.modules && mod in e.draft.modules;
  return <Card title={`${cap(mod)} module`} className={'navmod' + (modOn ? '' : ' modoff')} extra={<div className="row"><Src set={!!modSet} /><span className="small muted">{modOn ? 'On' : 'Off'}</span>
    <Toggle label={`${mod} module`} on={modOn} disabled={e.isLang} onClick={() => e.upd(d => { d.modules = { ...(d.modules ?? {}), [mod]: !modOn }; })} /></div>}>
    <p className="note">Bottom tabs of the {cap(mod)} module, in order. {e.draft.nav?.[mod] || (e.isLang && items.some(i => e.draft.languages?.strings?.['nav.' + i.key])) ? 'This group has its own list.' : 'Follows the normal list. Edit it to give this group its own.'}</p>
    {items.map((it, i) => <div key={it.key} className={'navrow' + (it.enabled === false ? ' off' : '')} data-nav={`${mod}-${it.key}`}>
      <span className="fn">{i + 1}</span><span className="tico"><Icon name={'t-' + it.icon} size={18} /></span>
      <div className="grow"><input aria-label={`${it.key} label`} value={it.label} maxLength={30} onChange={ev => setLabel(i, ev.target.value)} /><small><code>{it.key}</code></small></div>
      <button className="iconbtn sm" aria-label="Move up" disabled={e.isLang || i === 0} onClick={() => move(i, -1)}><Icon name="up" size={15} /></button>
      <button className="iconbtn sm" aria-label="Move down" disabled={e.isLang || i === items.length - 1} onClick={() => move(i, 1)}><Icon name="down" size={15} /></button>
      <Toggle label={`${it.key} enabled`} on={it.enabled !== false} disabled={e.isLang} onClick={() => write(items.map((x, j) => j === i ? { ...x, enabled: x.enabled === false } : x))} />
    </div>)}
    <TabBar items={items} />
  </Card>;
}
/** V2 §0.2 tab sets (vlq #350): one switch, then the same editor over navV2. Old tab deep links map to the new tabs. */
function NavV2({ e }: { e: LE }) {
  const on = e.eff.features?.navV2 === true;
  return <Card title="New bottom buttons (Today, Explore, Create, Nooks, Me)" extra={<div className="row"><Src set={e.draft.features && 'navV2' in e.draft.features} /><span className="small muted">{on ? 'On' : 'Off'}</span>
    <Toggle label="New bottom buttons" on={on} onClick={() => e.upd(d => { d.features = { ...(d.features ?? {}), navV2: !on }; })} /></div>}>
    <p className="note">Turn this on to give people the new set of buttons below instead of the ones above. Links to an old button open the matching new one.</p>
    <div className="grid g2">{MODS.map(m => <NavModule key={m} e={e} mod={m} field="navV2" />)}</div>
  </Card>;
}
function TabBar({ items }: { items: J[] }) {
  const on = items.filter(x => x.enabled !== false);
  return <div className="tabbar">{on.length ? on.map((it, i) => <div key={it.key} className={i === 0 ? 'on' : ''}><Icon name={'t-' + it.icon} size={18} /><span>{it.label}</span></div>) : <span className="small">No tabs</span>}</div>;
}



function ScreensPage() {
  const e = useLayerEditor();
  const [q, setQ] = useState('');
  return <Gate rs={e.rs}>{() => <>
    <LayerBar e={e} note="A screen that is off is hidden in the app. Its server routes close only through the feature switch it belongs to (Features page). Account, safety, law and money-owed screens are always on." />
    <Areas e={e} />
    <ButtonSwitches e={e} />
    <Card title={`Screens · ${SCREEN_KEYS.length}`} extra={<div className="row"><Pill tone="red">{SCREEN_KEYS.filter(k => e.eff.screens[k] === false).length} off</Pill><Search v={q} set={setQ} ph="Filter screens…" /></div>}>
      {e.isLang && <div className="notready"><Icon name="key" size={16} /><span>A language can’t switch screens. Pick everyone, a zone or a creator tier above.</span></div>}
      <div className="sgrid">{SCREEN_KEYS.filter(k => (k + ' ' + k.replace(/([a-z0-9])([A-Z])/g, '$1 $2') + ' ' + (SCREEN_DESC[k] ?? '')).toLowerCase().includes(q.toLowerCase())).map(k => {
        const on = e.eff.screens[k] !== false || ESSENTIAL_SCREENS.includes(k); const set = e.draft.screens && k in e.draft.screens;
        return <div key={k} className={'stile' + (on ? '' : ' off') + (set ? ' set' : '')} data-screen={k}>
          <div className="grow"><b>{k.replace(/([a-z0-9])([A-Z])/g, '$1 $2')}</b>{SCREEN_DESC[k] && <small>{SCREEN_DESC[k]}</small>}<small>{set ? <button className="linkbtn" onClick={() => e.upd(d => { delete d.screens[k]; })}>changed here · put back</button> : 'normal setting'}</small></div>
          {ESSENTIAL_SCREENS.includes(k) ? <Pill tone="gray">always on</Pill> : <Toggle label={k} on={on} disabled={e.isLang} onClick={() => e.upd(d => { d.screens = { ...(d.screens ?? {}), [k]: !on }; })} />}</div>;
      })}</div>
    </Card>
  </>}</Gate>;
}

function LimitsPage() {
  const e = useLayerEditor();
  const num = (sec: 'limits' | 'fees', k: string) => {
    const set = e.draft[sec] && k in e.draft[sec];
    return <Field key={k} label={keyWords(k)} hint={LIMIT_DESC[k]}><Src set={!!set} /><input type="number" aria-label={k} disabled={e.isLang} step={sec === 'fees' ? 0.01 : 1} min={0} value={e.eff[sec][k] ?? ''}
      onChange={ev => e.upd(d => { d[sec] = { ...(d[sec] ?? {}), [k]: ev.target.value === '' ? 0 : Number(ev.target.value) }; })} />
      {set && <button className="iconbtn sm" aria-label={'Clear ' + k} onClick={() => e.upd(d => { delete d[sec][k]; })}><Icon name="x" size={13} /></button>}</Field>;
  };
  return <Gate rs={e.rs}>{() => <>
    <LayerBar e={e} note="Limits and fees are the numbers the app and the server use. Nothing changes until you press Save." />
    <p className="note">Looking for an on/off switch? They are all in <a className="link" href="#/switches">All switches</a>.</p>
    <div className="grid g2">
      <Card title="Limits">{Object.keys(e.eff.limits).map(k => num('limits', k))}</Card>
      <Card title="Fees">{Object.keys(e.eff.fees).map(k => num('fees', k))}<p className="note">The platform fee is written as a part of 1 (0.1 = 10%). Today it is {(Number(e.eff.fees.platformFee) * 100).toFixed(1)}%.</p></Card>
    </div>
  </>}</Gate>;
}

function SlabsPage() {
  const s = useApi<Slab[]>('/admin/slabs');
  const lr = useApi<LayersRes>('/admin/config/layers');
  const { run, busy } = useAct();
  const [draft, setDraft] = useState<Slab[] | null>(null);
  useEffect(() => { if (s.data) setDraft(clone(s.data)); }, [s.data]);
  return <Gate rs={[s, lr]}>{() => {
    if (!draft) return null;
    const dirty = JSON.stringify(draft) !== JSON.stringify(s.data);
    const set = (i: number, p: Partial<Slab>) => setDraft(d => d!.map((x, j) => j === i ? { ...x, ...p } : x));
    return <>
      <Card title="Creator tiers" extra={<div className="row"><LivePill />{dirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}</div>}>
        <p className="note">A creator is placed in the first tier whose follower range contains their follower count. Leave max empty for “and up”.</p>
        <table><thead><tr><th>Key</th><th>Name</th><th>Min followers</th><th>Max followers</th><th>Has settings of its own</th><th></th></tr></thead><tbody>
          {draft.map((x, i) => { const L = lr.data!.layers['slab:' + x.key]; return <tr key={i}>
            <td><input className="mono" aria-label="key" value={x.key} onChange={ev => set(i, { key: ev.target.value.toLowerCase() })} /></td>
            <td><input aria-label="name" value={x.name} onChange={ev => set(i, { name: ev.target.value })} /></td>
            <td><input type="number" min={0} aria-label="min" value={x.minFollowers} onChange={ev => set(i, { minFollowers: Math.trunc(Number(ev.target.value)) })} /></td>
            <td><input type="number" min={0} aria-label="max" value={x.maxFollowers ?? ''} placeholder="∞" onChange={ev => { const n = { ...x }; if (ev.target.value === '') delete n.maxFollowers; else n.maxFollowers = Math.trunc(Number(ev.target.value)); setDraft(d => d!.map((y, j) => j === i ? n : y)); }} /></td>
            <td>{L ? <span className="row">{Object.keys(L).map(k => <Pill key={k} tone="violet">{k}</Pill>)}</span> : <span className="muted small">none</span>} <a className="link small" href={'#/limits?layer=slab:' + x.key}>Edit →</a></td>
            <td className="r"><button className="iconbtn sm" aria-label="Remove tier" onClick={() => setDraft(d => d!.filter((_, j) => j !== i))}><Icon name="x" size={13} /></button></td></tr>; })}
        </tbody></table>
        <button className="btn sm ghost mt" onClick={() => setDraft(d => [...d!, { key: 'new', name: 'New tier', minFollowers: 0 }])}>Add tier</button>
        <ReviewSave was={s.data} now={draft} dirty={dirty} busy={busy} msg="Saving applies at once and is written to Change history." onDiscard={() => setDraft(clone(s.data!))} onSave={() => run(() => api('/admin/slabs', { method: 'PUT', body: draft }), 'Saved successfully.', s.reload)} label="Save slabs" />
      </Card>
      <Card title="Creator tiers, from low to high"><div className="ladder">{draft.map(x => <div key={x.key}><b>{x.name}</b><small className="mono">{x.minFollowers.toLocaleString('en-IN')} – {x.maxFollowers != null ? x.maxFollowers.toLocaleString('en-IN') : '∞'}</small></div>)}</div></Card>
    </>;
  }}</Gate>;
}

function LanguagesPage() {
  useContext(RouteCtx);
  const lg = useApi<Langs>('/admin/languages');
  const lr = useApi<LayersRes>('/admin/config/layers');
  const toast = useContext(ToastCtx);
  const { run, busy } = useAct();
  const [ld, setLd] = useState<Langs | null>(null);
  useEffect(() => { if (lg.data) setLd(clone(lg.data)); }, [lg.data]);
  const code = hp('lang') || 'ta';
  const layer = lr.data?.layers['lang:' + code] ?? {};
  const savedStr = JSON.stringify(layer.languages?.strings ?? {});
  const [sd, setSd] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const [nk, setNk] = useState(''); const [q, setQ] = useState('');
  useEffect(() => { setSd(JSON.parse(savedStr)); setErr(null); }, [savedStr, code]);
  return <><Gate rs={[lg, lr]}>{() => {
    if (!ld) return null;
    const ldDirty = JSON.stringify(ld) !== JSON.stringify(lg.data);
    const keys = [...new Set([...MODS.flatMap(m => CFG_DEFAULTS.nav[m].map((i: J) => 'nav.' + i.key)), ...Object.values(lr.data!.layers).flatMap(l => Object.keys(l.languages?.strings ?? {})), ...Object.keys(sd)])].sort();
    const enNav = Object.fromEntries(MODS.flatMap(m => CFG_DEFAULTS.nav[m].map((i: J) => ['nav.' + i.key, i.label])));
    const sDirty = JSON.stringify(sd) !== savedStr;
    const shown = keys.filter(k => (k + ' ' + (sd[k] ?? '')).toLowerCase().includes(q.toLowerCase()));
    const done = keys.filter(k => sd[k]).length;
    return <>
      <div className="grid g2">
        <Card title="Available languages" extra={<div className="row"><LivePill />{ldDirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}</div>}>
          <Chips mono items={ld.available} set={a => setLd({ ...ld, available: a.map(x => x.toLowerCase()) })} ph="Add code (e.g. gu)…" />
          <Field label="Default language" hint="Used when the user and device give none"><select aria-label="Default language" value={ld.default} onChange={ev => setLd({ ...ld, default: ev.target.value })}>{ld.available.map(l => <option key={l} value={l}>{l} · {LANG_NAMES[l] ?? l}</option>)}</select></Field>
          {ldDirty ? <Changes was={lg.data} now={ld} /> : null}
          <div className={'savebar' + (ldDirty ? ' dirty' : '')}><span>{ldDirty ? 'Unsaved.' : 'The default must be in the list (server-checked).'}</span>
            <div className="row"><button className="btn sm ghost" disabled={!ldDirty || busy} onClick={() => setLd(clone(lg.data!))}>Discard</button>
              <button className="btn sm prism" disabled={!ldDirty || busy} onClick={() => run(() => api('/admin/languages', { method: 'PUT', body: ld }), 'Saved successfully.', lg.reload)}>Save languages</button></div></div>
        </Card>
        <Card title="Translation coverage" extra={<Fresh r={lr} />}>{ld.available.some(l => l !== 'en') ? null : <p className="small muted">Only English so far.</p>}{ld.available.filter(l => l !== 'en').map(l => { const n = Object.keys(lr.data!.layers['lang:' + l]?.languages?.strings ?? {}).length;
          return <a key={l} href={'#/languages?lang=' + l} className={'qrow langrow' + (l === code ? ' on' : '')}><span><b>{LANG_NAMES[l] ?? l}</b> <code>{l}</code></span><Bar v={n} max={Math.max(keys.length, 1)} /><span className="num">{n}/{keys.length}</span></a>; })}</Card>
      </div>
      <Card title={`Strings · lang:${code} (${LANG_NAMES[code] ?? code})`} extra={<div className="row"><Pill tone="violet">{done}/{keys.length} translated</Pill>{sDirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}<Search v={q} set={setQ} ph="Filter keys…" /></div>}>
        <p className="note">Empty means the app falls back to English. <code>nav.&lt;Key&gt;</code> strings also rename bottom tabs. Saved for the group <code>lang:{code}</code>.</p>
        <table className="strings"><thead><tr><th>Key</th><th>English fallback</th><th>{LANG_NAMES[code] ?? code}</th></tr></thead><tbody>
          {shown.map(k => <tr key={k} className={sd[k] ? '' : 'missing'}><td className="mono small">{k}</td><td className="muted">{enNav[k] ?? enFor(k)}</td>
            <td><input className="wide" aria-label={k} value={sd[k] ?? ''} placeholder="(English)" onChange={ev => setSd(s => { const n = { ...s }; if (ev.target.value) n[k] = ev.target.value; else delete n[k]; return n; })} /></td></tr>)}
        </tbody></table>
        <form className="row mt" onSubmit={ev => { ev.preventDefault(); const k = nk.trim(); if (k) setSd(s => ({ ...s, [k]: s[k] ?? '…' })); setNk(''); }}><input aria-label="section.NewKey" className="mono" placeholder="section.NewKey" value={nk} onChange={ev => setNk(ev.target.value)} /><button className="btn sm ghost" disabled={!nk.trim()}>Add key</button></form>
        {err && <div className="errbox" role="alert">Server rejected the save: {err}</div>}
        {sDirty ? <Changes was={JSON.parse(savedStr)} now={sd} /> : null}
        <div className={'savebar' + (sDirty ? ' dirty' : '')}><span>{sDirty ? `Unsaved strings for ${code}.` : 'Saving applies at once and is written to Change history.'}</span>
          <div className="row"><button className="btn sm ghost" disabled={!sDirty || busy} onClick={() => setSd(JSON.parse(savedStr))}>Discard</button>
            <button className="btn sm prism" disabled={!sDirty || busy} onClick={() => run(() => api<{ version: number }>(`/admin/config/${encodeURIComponent('lang:' + code)}`, { method: 'PUT', body: { ...layer, languages: { ...(layer.languages ?? {}), strings: sd } } }).catch(e => { setErr((e as Error).message); throw e; }),
              undefined, () => { setErr(null); toast('Saved successfully.'); lr.reload(); })}>Save strings</button></div></div>
      </Card>
    </>;
  }}</Gate><PlaceLanguages /></>;
}

const PREVIEW_DEVICES = [  // CSS px of common Indian phones, shown at half size
  { key: 'small', label: 'Small (320×568)', w: 160, h: 284 },
  { key: 'regular', label: 'Regular (360×780)', w: 180, h: 390 },
  { key: 'large', label: 'Large (412×915)', w: 206, h: 458 },
  { key: 'tablet', label: 'Tablet (768×1024)', w: 384, h: 512 },
];
function PreviewPage() {
  useContext(RouteCtx);
  const country = 'IN';   /* India-only (owner 13 Dec) */ const lang = hp('lang') || 'en'; const slab = hp('slab') || '';
  const zone = hp('zone') || ''; const plat = hp('platform') || ''; const ver = hp('version') || ''; const [vv, setVv] = useState(ver); useEffect(() => setVv(ver), [ver]);
  const zn = useApi<Record<string, { name?: string }>>('/admin/zones');
  const lg = useApi<Langs>('/admin/languages'); const sl = useApi<Slab[]>('/admin/slabs'); const fc = useApi<{ items: About[] }>('/admin/features/center'); if (fc.data) nameSwitches(fc.data.items);
  const p = useApi<J>(`/admin/config/preview?country=${country}&lang=${lang}${slab ? '&slab=' + slab : ''}${zone ? '&zone=' + encodeURIComponent(zone) : ''}${plat ? '&platform=' + plat : ''}${/^\d+(\.\d+){0,2}$/.test(ver) ? '&version=' + ver : ''}`);
  const dev = PREVIEW_DEVICES.find(d => d.key === (hp('device') || 'regular')) ?? PREVIEW_DEVICES[1];  // EM-04-039: several phone sizes
  return <Gate rs={[lg, sl, p]}>{() => {
    const c = p.data;
    const off = (o: Record<string, boolean>) => Object.keys(o).filter(k => o[k] === false);
    const screensOff = [...new Set([...off(c.screens), ...SCREEN_KEYS.filter(k => c.screens[k] === false)])];
    return <>
      <Card title="Who do you want to be?" extra={<LivePill />}>
        <div className="row">
          <span className="small muted">Country: India</span>
          <span className="small muted">Creator tier</span><select aria-label="Creator tier" value={slab} onChange={ev => setHp('slab', ev.target.value || null)}><option value="">auto (new user → {sl.data![0]?.key})</option>{sl.data!.map(s => <option key={s.key} value={s.key}>{s.name}</option>)}</select>
          <span className="small muted">Zone</span><select aria-label="Zone" value={zone} onChange={ev => setHp('zone', ev.target.value || null)}><option value="">auto (from the country)</option>{Object.entries(zn.data ?? {}).map(([k, z]) => <option key={k} value={k}>{z?.name ?? k}</option>)}</select>
          <span className="small muted">App</span><select aria-label="App" value={plat} onChange={ev => setHp('platform', ev.target.value || null)}><option value="">any</option><option value="android">Android</option><option value="ios">iPhone</option><option value="web">Web</option></select>
          <input aria-label="App version" placeholder="Version, e.g. 1.4.0" maxLength={12} value={vv} onChange={ev => setVv(ev.target.value)} onBlur={() => setHp('version', vv.trim() || null)} onKeyDown={ev => { if (ev.key === 'Enter') setHp('version', vv.trim() || null); }} />
          <span className="small muted">Device</span><select aria-label="Device size" value={dev.key} onChange={ev => setHp('device', ev.target.value)}>{PREVIEW_DEVICES.map(d => <option key={d.key} value={d.key}>{d.label}</option>)}</select>
          <span className="small muted">Language</span><select aria-label="Language" value={lang} onChange={ev => setHp('lang', ev.target.value)}>{lg.data!.available.map(l => <option key={l} value={l}>{l} · {LANG_NAMES[l] ?? l}</option>)}</select>
        </div>
        <div className="row mt">Resolved for {Object.entries(c.resolvedFor as Record<string, string>).map(([k, v]) => <Pill key={k} tone="gray">{k}: {v}</Pill>)}
          <span className="small muted">Settings used, in this order: everyone → India → zone {c.resolvedFor.zone} → creator tier {c.resolvedFor.slab} → language {c.resolvedFor.lang} (where one has its own)</span></div>
      </Card>
      <div className="grid g1-2">
        <div className="phones">{MODS.map(m => <div key={m} className="phone" style={{ width: dev.w + 20 }}><div className="notch" />
          <div className="phone-scr" style={{ height: dev.h, fontSize: dev.w < 340 ? 13 : 15 }} title={`${dev.label}: ${dev.w}×${dev.h} (scaled ½)`}><small>{cap(m)} module</small><b>{c.nav[m].find((x: J) => x.enabled !== false)?.label ?? '—'}</b>{c.banner && <div className="pbanner">{c.banner.text}</div>}{c.modules[m] === false && <div className="phone-off">Module turned off</div>}</div>
          <TabBar items={c.modules[m] === false ? [] : c.nav[m]} /></div>)}</div>
        <div className="grid">
          <Card title="Turned off here" extra={<Pill tone="red">{screensOff.length + off(c.features).length + off(c.modules).length}</Pill>}>
            <span className="lbl">Big parts</span><div className="chips">{off(c.modules).length ? off(c.modules).map(k => <span key={k} className="chip offc">{switchName(k)}</span>) : <span className="muted small">All on</span>}</div>
            <span className="lbl">Screens</span><div className="chips">{screensOff.length ? screensOff.map(k => <span key={k} className="chip offc">{keyInWords(k)}</span>) : <span className="muted small">All on</span>}</div>
            <span className="lbl">Features</span><div className="chips">{off(c.features).length ? off(c.features).map(k => <span key={k} className="chip offc">{switchName(k)}</span>) : <span className="muted small">All on</span>}</div>
            {c.banner && <><span className="lbl">Banner</span><div className="banner info">{c.banner.text}</div></>}
          </Card>
          {c.theme && <Card title="Theme" extra={<Pill tone="gray">hash {c.theme.hash}</Pill>}>{MODS.map(m => <div key={m} className="pvtheme">
            <span className="lbl">{cap(m)} · {c.theme[m].preset} · {c.theme[m].navStyle} · {c.theme[m].radius} · {c.theme[m].density}</span>
            <div className="chips">{THEME_COLORS[m].map(k => <span key={k} className="chip tsw"><i style={{ background: c.theme[m][k] }} />{k} <code>{c.theme[m][k]}</code></span>)}</div></div>)}
            <a className="link small" href="#/appearance">Edit appearance →</a></Card>}
          <Card title="Limits & fees"><div className="kv">{limitRows({ ...c.limits, ...c.fees }).map(([k, v]) => <Fragment key={k}><span>{keyWords(k)}</span><b className="num">{v}</b></Fragment>)}</div>
            <p className="note">The app starts in <code>{c.languages.default}</code> · {Object.keys(c.languages.strings ?? {}).length} words and lines in this language.</p></Card>
        </div>
      </div>
    </>;
  }}</Gate>;
}

/* ===================== Identity & chat ===================== */
type OtpRow = { id: string; identifier: string; at: number; ip: string; verified: boolean; attempts: number; rateLimited: boolean };
type IdentityRes = { accountsPerEmail: { email: string; count: number }[]; handleChanges: { id: string; userId: string; old: string; new: string; at: number }[]; reserved: string[] };
type Town = { id: string; name: string; open: boolean; members: number; owner: string | null; suspended: boolean; at: number };
type ChatStats = { convs: number; messages: number; requestsPending: number; statuses24h: number; towns: number; townsSuspended?: number };
const KILLS: [string, string, string][] = [['otp', 'Sign-in codes and sign-up', 'Nobody gets a code and nobody can open an account.'], ['chat', 'Chats', 'Friends, messages, Moods and Hoods stop working.'], ['social', 'Posting on Glow', 'Nobody can post.']];

function KillCard({ keys }: { keys: [string, string, string][] }) {
  const kill = useKv<{ on: boolean }>('kill');
  const { run, busy } = useAct();
  const [arm, setArm] = useState<string | null>(null);
  return <Gate rs={[kill]}>{() => <Card title="Stop at once" className="ink">{keys.map(([k, l, d]) => { const on = !!kill.data![k]?.on;
    return <div key={k} className="frow"><div className="grow"><b>{l}</b><small>{d}</small>
      {arm === k && <div className="row mt"><button className="btn sm danger" disabled={busy} onClick={() => run(() => kvPut('kill', k, { on: true }), `${l} stopped`, () => { setArm(null); kill.reload(); })}>Yes, stop it now</button><button className="btn sm ghostd" onClick={() => setArm(null)}>Cancel</button></div>}</div>
      <Toggle danger disabled={busy} label={l} on={on} onClick={() => on ? run(() => kvPut('kill', k, { on: false }), `${l} works again`, kill.reload) : setArm(k)} /></div>; })}
    <p className="note">Turn one on only in an emergency: it stops that part for everyone at once, so it asks you once more. The owner can end a stop alone; for other staff a second person approves.</p></Card>}</Gate>;
}

type SmsRow = { id: string; at: number; to: string; status: string; reason: string; plug: string };
type SmsSpan = { sent: number; delivered: number; failed: number; pending: number; unknown: number; accepted: number; deliveredPct: number | null; topReasons: [string, number][] };
/** 20 Dec (vibeloop6): delivery status of each sign-in SMS from MSG91's report (switch smsTrack). Hidden while the switch is off (the server answers 404). Never a code. */
function SmsStatus() {
  const [q, setQ] = useState(''); const [st, setSt] = useState(''); const [tok, setTok] = useState('');
  const rt = useApi<{ hour: SmsSpan; day: SmsSpan; alert: string; reportSet: boolean; signupsOpen: boolean; notSentToday: { signupsShut: number; held: number } }>('/admin/otp/sms/rates');
  const ls = useApi<SmsRow[]>(rt.data ? `/admin/otp/sms?q=${encodeURIComponent(q)}&status=${st}` : null);
  if (!rt.data) return null;
  const h = rt.data.hour, d = rt.data.day; const tone = (s: string) => s === 'delivered' ? 'mint' : s === 'failed' ? 'red' : 'gray';
  const saveTok = async () => { await api('/admin/otp/sms/settings', { method: 'PUT', body: { token: tok } }); setTok(''); rt.reload(); };
  return <Card title="SMS delivery" extra={<Fresh r={rt} />}>
    {rt.data.alert && <p className="note bad" role="alert">{rt.data.alert}</p>}
    <div className="kpis">
      <Kpi label="Sent, last hour" value={String(h.sent)} sub={h.deliveredPct == null ? 'none yet' : `${h.deliveredPct}% delivered`} tone={h.failed ? 'bad' : 'good'} />
      <Kpi label="Sent, last 24 h" value={String(d.sent)} sub={`${d.delivered} delivered, ${d.failed} failed, ${d.pending + d.unknown} no report`} />
      <Kpi label="Codes not sent today" value={String(rt.data.notSentToday.signupsShut + rt.data.notSentToday.held)} sub={`${rt.data.notSentToday.signupsShut} sign-ups shut, ${rt.data.notSentToday.held} number held by a sign-up${rt.data.signupsOpen ? '' : '. Sign-ups are shut now'}`} tone={rt.data.notSentToday.signupsShut ? 'bad' : 'good'} />
      <Kpi label="Top failure" value={d.topReasons[0]?.[0] ?? 'none'} sub={d.topReasons[0] ? `${d.topReasons[0][1]} times` : ''} />
    </div>
    {!rt.data.reportSet && <div className="row"><p className="note">Delivery reports are off until a token is set. Give MSG91 the report address /hooks/msg91/dlr?token=… with the same token.</p>
      <input value={tok} onChange={e => setTok(e.target.value)} placeholder="Report token" aria-label="Report token" /><button className="btn sm" disabled={!tok} onClick={saveTok}>Save token</button></div>}
    <div className="row"><input value={q} onChange={e => setQ(e.target.value)} placeholder="Number or last 3 digits" aria-label="Search by number" />
      <Tabs v={st} set={setSt} opts={[['', 'All'], ['delivered', 'Delivered'], ['failed', 'Failed'], ['pending', 'Pending'], ['unknown', 'Unknown']]} /></div>
    <table><thead><tr><th>When</th><th>Number</th><th>Status</th><th>Reason</th></tr></thead><tbody>
      {(ls.data ?? []).map(r => <tr key={r.id}><td className="small">{when(r.at)}</td><td className="mono">{r.to}</td><td><Pill tone={tone(r.status)}>{r.status}</Pill></td><td className="small">{r.reason}</td></tr>)}
      {!(ls.data ?? []).length && <tr><td colSpan={4} className="empty">No SMS match.</td></tr>}</tbody></table>
  </Card>;
}

function OtpPage() {
  const o = useApi<OtpRow[]>('/admin/otp');
  const [f, setF] = useState<'all' | 'limited' | 'unverified'>('all');
  return <Gate rs={[o]}>{() => {
    const rows = o.data!; const shown = rows.filter(r => f === 'all' || (f === 'limited' ? r.rateLimited : !r.verified));
    return <>
      <div className="kpis">
        <Kpi label="OTP requests (newest 100)" value={String(rows.length)} sub={`${new Set(rows.map(r => r.identifier)).size} identifiers`} />
        <Kpi label="Verified" value={String(rows.filter(r => r.verified).length)} sub={rows.length ? `${Math.round(100 * rows.filter(r => r.verified).length / rows.length)}% success` : '—'} tone="good" />
        <Kpi label="Rate-limited" value={String(rows.filter(r => r.rateLimited).length)} sub="5 per identifier / IP per 15 min" tone={rows.some(r => r.rateLimited) ? 'bad' : 'good'} />
        <Kpi label="Wrong attempts" value={String(rows.reduce((a, r) => a + r.attempts, 0))} sub="Code locks after 5" />
      </div>
      <SignInProblems />
      <SmsStatus />
      <div className="grid g2-1">
        <Card title="OTP & login monitor" extra={<div className="row"><Fresh r={o} /><Tabs v={f} set={setF} opts={[['all', 'All'], ['limited', 'Rate-limited'], ['unverified', 'Unverified']]} /></div>}>
          <p className="note">Identifiers and IPs are masked by the server. Demo mode returns codes in the response; no email is sent.</p>
          <table><thead><tr><th>When</th><th>Identifier</th><th>IP</th><th>Attempts</th><th>Status</th></tr></thead><tbody>
            {shown.map(r => <tr key={r.id}><td className="small">{when(r.at)}</td><td className="mono">{r.identifier}</td><td className="mono small">{r.ip}</td><td className="num">{r.attempts}</td>
              <td><div className="row">{r.verified ? <Pill tone="mint">verified</Pill> : <Pill tone="gray">unverified</Pill>}{r.rateLimited && <Pill tone="red">rate-limited</Pill>}</div></td></tr>)}
            {!shown.length && <tr><td colSpan={5} className="empty">No OTP requests match.</td></tr>}</tbody></table>
        </Card>
        <KillCard keys={KILLS} />
      </div>
    </>;
  }}</Gate>;
}

function IdentityPage() {
  const r = useApi<IdentityRes>('/admin/identity');
  const { run, busy } = useAct();
  const [h, setH] = useState('');
  return <Gate rs={[r]}>{() => { const d = r.data!; const cap5 = 5;
    const add = () => { const v = h.trim().replace(/^@/, ''); if (v) run(() => kvPut('reserved', v, { on: true }), `Reserved @${v.toLowerCase()}`, () => { setH(''); r.reload(); }); };
    return <>
      <div className="kpis k3">
        <Kpi label="Emails with accounts" value={String(d.accountsPerEmail.length)} sub={`${d.accountsPerEmail.reduce((a, x) => a + x.count, 0)} accounts`} />
        <Kpi label="E-mails with the most accounts" value={String(d.accountsPerEmail.filter(x => x.count >= cap5).length)} sub={`One e-mail may have ${cap5} accounts`} />
        <Kpi label="Handle changes" value={String(d.handleChanges.length)} sub={`${d.reserved.length} reserved handles`} />
      </div>
      <div className="grid g2">
        <Card title="Accounts per email" extra={<Fresh r={r} />}>
          <table><thead><tr><th>Email (masked)</th><th>Accounts</th><th></th></tr></thead><tbody>{d.accountsPerEmail.slice(0, 12).map((x, i) => <tr key={i}><td className="mono">{x.email}</td>
            <td style={{ width: '40%' }}><Bar v={x.count} max={cap5} tone={x.count >= cap5 ? 'red' : 'prism'} /></td><td className="num r">{x.count}/{cap5}</td></tr>)}</tbody></table>
          {d.accountsPerEmail.length > 12 && <p className="note">+{d.accountsPerEmail.length - 12} more emails with fewer accounts.</p>}
        </Card>
        <div className="grid">
          <Card title="Reserved handles" extra={<Pill tone="violet">{d.reserved.length}</Pill>}>
            <p className="note">Reserved handles can’t be registered or changed to. Stored at <code>reserved/&lt;handle&gt;</code>; removing sets <code>{'{on:false}'}</code>.</p>
            <div className="chips">{d.reserved.map(x => <span key={x} className="chip mono">@{x}<button aria-label={'Release ' + x} disabled={busy} onClick={() => run(() => kvPut('reserved', x, { on: false }), `Released @${x}`, r.reload)}><Icon name="x" size={12} /></button></span>)}
              {!d.reserved.length && <span className="muted small">None reserved yet.</span>}</div>
            <form className="row mt" onSubmit={ev => { ev.preventDefault(); add(); }}><input className="mono" aria-label="Handle to reserve" placeholder="@brandname" value={h} onChange={ev => setH(ev.target.value)} maxLength={21} /><button className="btn sm prism" disabled={!h.trim() || busy}>Reserve</button></form>
          </Card>
          <Card title="Handle changes">
            <table><thead><tr><th>When</th><th>User</th><th>Old</th><th>New</th></tr></thead><tbody>{d.handleChanges.map(x => <tr key={x.id}><td className="small">{when(x.at)}</td><td className="mono small">{x.userId}</td><td className="mono">{x.old}</td><td className="mono">{x.new}</td></tr>)}
              {!d.handleChanges.length && <tr><td colSpan={4} className="empty">No handle changes yet.</td></tr>}</tbody></table>
          </Card>
        </div>
      </div>
    </>; }}</Gate>;
}

function ChatPage() {
  const [q, setQ] = useState(''), [only, setOnly] = useState(false); const st = useApi<ChatStats>('/admin/chat-stats');
  const tw = useMore<Town>(`/admin/towns?q=${encodeURIComponent(q.trim())}${only ? '&suspended=true' : ''}`);
  const { run, busy } = useAct(); const again = () => { tw.reload(); st.reload(); };
  return <Gate rs={[st, tw]}>{() => { const s = st.data!;
    return <>
      <div className="kpis k5">
        <Kpi label="Conversations" value={String(s.convs)} /><Kpi label="Messages" value={String(s.messages)} /><Kpi label="Pending requests" value={String(s.requestsPending)} sub="Friend + message requests" />
        <Kpi label="Vibes (24h)" value={String(s.statuses24h)} /><Kpi label="Towns" value={String(s.towns)} sub={`${n0(s.townsSuspended)} suspended`} />
      </div>
      <Card title="Towns" extra={<div className="row"><Fresh r={tw} /><Search v={q} set={setQ} ph="Search name or owner" /></div>}>
        <label className="row"><input type="checkbox" checked={only} onChange={e => setOnly(e.target.checked)} /> Suspended only</label>
        <table><thead><tr><th>Town</th><th>Owner</th><th>Members</th><th>Access</th><th>Created</th><th>Status</th><th className="r">Suspend</th></tr></thead><tbody>
          {tw.data!.map(t => <tr key={t.id} className={t.suspended ? 'dim' : ''}><td><b title={t.id}>{t.name}</b></td><td className="mono">{t.owner ?? '—'}</td><td className="num">{t.members}</td>
            <td>{t.open ? <Pill tone="mint">open</Pill> : <Pill tone="violet">invite-only</Pill>}</td><td className="small">{when(t.at)}</td><td><St v={t.suspended ? 'suspended' : 'active'} /></td>
            <td className="r"><Toggle danger label={'Suspend ' + t.name} disabled={busy} on={t.suspended} onClick={() => run(() => api(`/admin/towns/${t.id}`, { method: 'PATCH', body: { suspended: !t.suspended } }), `${t.name} ${t.suspended ? 'restored' : 'suspended'}`, again)} /></td></tr>)}
          {!tw.data!.length && <tr><td colSpan={7} className="empty">{q.trim() || only ? 'No town matches.' : 'No towns yet.'}</td></tr>}</tbody></table><MoreRows r={tw} />
        <p className="note">People who are not members cannot find a suspended Hood. Every change is kept in the history.</p>
      </Card>
      <KillCard keys={[KILLS[1]]} />
    </>; }}</Gate>;
}

/** A saved settings group in words: "base" is everyone, "zone:IN-SOUTH" a zone, "lang:ta" a language, "slab:pro" a creator tier. */
export const layerWords = (k: string) => { const [kind, v = ''] = k.split(':'); return k === 'base' ? 'Everyone' : kind === 'zone' ? `Zone ${v}` : kind === 'lang' ? `Language ${v}` : kind === 'slab' ? `Creator tier ${v}` : kind === 'country' ? (v === 'IN' ? 'India' : `Country ${v}`) : k; };
function DashConfig() {
  const lr = useApi<LayersRes>('/admin/config/layers');
  const cs = useApi<ChatStats>('/admin/chat-stats');
  return <div className="grid g1-2">
    <Card title="App settings" extra={<a className="link" href="#/preview">See the app as people do →</a>}>
      {lr.error ? <span className="red small">{lr.error}</span> : !lr.data ? <p className="loading">Loading…</p> : <>
        <div className="cfgv"><strong>{lr.data.version}</strong><span>saves so far · settings are kept for {Object.keys(lr.data.layers).length} groups of people. Tap one to open it.</span></div>
        <div className="chips">{Object.keys(lr.data.layers).sort().map(k => <a key={k} className="chip" href={'#/navigation' + (k === 'base' ? '' : '?layer=' + k)}>{layerWords(k)}</a>)}</div></>}
    </Card>
    <Card title="Hush chat" extra={<a className="link" href="#/chat">Open chat settings →</a>}>
      {cs.error ? <span className="red small">{cs.error}</span> : !cs.data ? <p className="loading">Loading…</p> :
        <div className="minis">{([['Chats', cs.data.convs], ['Messages', cs.data.messages], ['Requests waiting', cs.data.requestsPending], ['Statuses today', cs.data.statuses24h], ['Local groups', cs.data.towns]] as [string, number][]).map(([l, v]) => <div key={l}><strong>{v}</strong><span>{l}</span></div>)}</div>}
    </Card>
  </div>;
}

/* ===================== Money & growth (v3) ===================== */
type MoneySettings = { money: boolean; subscriptions: boolean; store: boolean; tips: boolean; ads: boolean; platformFees: boolean; adAutoTopup?: boolean; feePercent: number; minPayout: number; currency: string };
type PlanRow = { features?: string[]; id?: string; name: string; perks: string[]; period: 'month' | 'quarter' | 'year'; prices: Record<string, number>; active: boolean; demo?: boolean; sort: number };
type CountryPricing = Record<string, { currency: string; symbol: string }>;
type AdRow = { id?: string; title: string; body: string; cta: string; url: string; sponsor: string; places: string[]; active: boolean; demo?: boolean; impressions?: number };
type AdSlabs = Record<string, { enabled: boolean; places: string[]; frequency: number }>;
type Price = { amount: number; currency: string; display: string };
type ProductRow = { id: string; creatorId: string; creatorHandle?: string; title: string; desc: string; price: Price; kind: string; stock: number | null; active: boolean; demo: boolean; inShop?: boolean };
type OrderRow = { id: string; kind: string; amount: number; currency: string; provider: string; status: string; fee: number; testMode: boolean; at: number };
type Income = { currency: string; paidOrders: number; pending: number; activeSubscriptions: number; adImpressions: number; note: string;
  totals: { fees: number; subs: number; own?: number; store: number; tips: number; ads: number; platform: number }; byDay: { day: string; fees: number; subs: number; own?: number; store: number; tips: number; orders: number }[] };
type Plug = Record<string, string | boolean | null | undefined> & { configured: boolean; mode?: string };
const MONEY_SWITCHES: [keyof MoneySettings, string, string][] = [
  ['subscriptions', 'Backstage Pass', 'Monthly plans fans subscribe to (subscriptions)'], ['store', 'Stash', 'Creator store for digital & physical goods'],
  ['tips', 'Props', 'Fans tip creators directly'], ['ads', 'Boosts', 'Sponsored cards in feeds, for the creator tiers that have them on'], ['platformFees', 'Platform fee', 'Take a % of Stash sales and Props when they are paid'],
  ['adAutoTopup', 'Automatic top-up of ad wallets', 'A business can let its ad wallet fill up by itself when it gets low. Test money only for now. A second person approves the change']];
const paise = (n: number, sym = '₹') => sym + (n / 100).toLocaleString('en-IN', { minimumFractionDigits: n % 100 ? 2 : 0, maximumFractionDigits: 2 });
const clone2 = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
const SaveBar = ReviewSave;

function CashFlowPage() {
  const st = useApi<MoneySettings>('/admin/money/settings');      // the switch first: no money call while money is off
  const inc = useApi<Income>(st.data?.money ? '/admin/money/income' : null);
  if (st.data && !st.data.money) return <NotReady>Money is off. The app hides every money screen and the server refuses every money request. Turn it on in <a className="link" href="#/money">Money switches</a>.</NotReady>;
  return <Gate rs={[inc, st]}>{() => {
    const i = inc.data!, s = st.data!, t = i.totals; const ours = (d: Income['byDay'][number]) => d.fees + d.subs + (d.own ?? 0); const max = Math.max(1, ...i.byDay.map(ours));
    return <>
      {!s.money && <NotReady>Money is switched off — the app hides every money screen and the server refuses every money request. Turn it on in <a className="link" href="#/money">Money switches</a>.</NotReady>}
      <div className="kpis">
        <Kpi label="Platform income" value={paise(t.platform)} sub="Fees, plans, own sales and ads" tone={t.platform ? 'good' : ''} />
        <Kpi label="Paid orders" value={String(i.paidOrders)} sub={`${i.pending} awaiting payment`} />
        <Kpi label="Active Backstage Passes" value={String(i.activeSubscriptions)} sub={paise(t.subs) + ' collected'} />
        <Kpi label="Boost impressions" value={i.adImpressions.toLocaleString('en-IN')} sub={t.ads ? `Ad income ${paise(t.ads)} (when delivered)` : 'No ad income yet'} />
      </div>
      <div className="grid g2-1">
        <Card title="Income by day" extra={<Fresh r={inc} />}>{i.byDay.length ? <div className="vbars">{i.byDay.slice(-14).map(d => <div key={d.day}><span className="num">{paise(ours(d))}</span><i style={{ height: (ours(d) / max) * 160 }} /><small>{d.day.slice(5)}</small></div>)}</div>
          : <div className="empty"><b>No real income yet.</b><br />Nothing is counted until a payment provider confirms a payment with a signed webhook. Demo plans and products never count here.</div>}</Card>
        <Card title="Breakdown"><div className="kv"><span>Platform fees</span><b>{paise(t.fees)}</b><span>Backstage Pass</span><b>{paise(t.subs)}</b><span>RAJI, services, joining fees</span><b>{paise(t.own ?? 0)}</b><span>Stash sales (creators)</span><b>{paise(t.store)}</b><span>Props (creators)</span><b>{paise(t.tips)}</b><span>Boosts</span><b>{paise(t.ads)}</b></div>
          <p className="note">{i.note}</p></Card>
      </div>
    </>;
  }}</Gate>;
}

function MoneyPage() {
  const st = useApi<MoneySettings>('/admin/money/settings');
  const plugs = useApi<Record<string, Plug>>(useMay()('config.read') ? '/admin/integrations' : null);
  const { run, busy } = useAct();
  const [d, setD] = useState<MoneySettings | null>(null);
  useEffect(() => { if (st.data) setD(clone2(st.data)); }, [st.data]);
  return <Gate rs={[st]}>{() => {
    if (!d) return null;
    const dirty = JSON.stringify(d) !== JSON.stringify(st.data); const set = (p: Partial<MoneySettings>) => setD({ ...d, ...p });
    const payReady = !plugs.data || ['razorpay', 'cashfree', 'phonepe', 'paytm', 'payu'].some(k => plugs.data?.[k]?.configured);
    return <>
      <EarnSwitches />
      <ProfessionPrices />
      <Card title="Master switch" extra={<div className="row"><LivePill />{d.money ? <Pill tone="mint">Money ON</Pill> : <Pill tone="gray">Money OFF</Pill>}</div>}>
        <Field label="Money" hint="Off = the app hides everything about money and the server refuses every money request. Each module below also needs its own switch."><Toggle label="Money master switch" on={d.money} onClick={() => set({ money: !d.money })} /></Field>
        {!payReady && <NotReady>No payment Plug is connected — even with money on, checkout answers “Payments not configured by admin”. Connect <a className="link" href="#/plugs">Razorpay or Cashfree</a>.</NotReady>}
      </Card>
      <Card title="Modules">
        {MONEY_SWITCHES.map(([k, l, h]) => <Field key={k} label={l} hint={h + (!d.money ? ' Works only while Money, above, is on.' : '')}><Toggle label={l} on={!!d[k]} onClick={() => set({ [k]: !d[k] } as Partial<MoneySettings>)} /></Field>)}
        <Field label="Platform fee" hint="Taken when a Stash order or Props payment is confirmed."><input aria-label="Platform fee" type="number" min={0} max={50} step={0.5} value={d.feePercent} onChange={e => set({ feePercent: +e.target.value })} /> <span className="muted">%</span></Field>
        <Field label="Minimum Cashout" hint="Smallest balance a creator can withdraw."><span className="muted">₹</span><input aria-label="Minimum Cashout" type="number" min={0} value={d.minPayout / 100} onChange={e => set({ minPayout: Math.round(+e.target.value * 100) })} /></Field>
        <Field label="Base currency" hint="All prices are in Indian rupees."><select aria-label="Base currency" value={d.currency} onChange={e => set({ currency: e.target.value })}><option>INR</option></select></Field>
        <SaveBar careful was={st.data} now={d} dirty={dirty} busy={busy} msg="Saving applies at once and is written to Change history." onDiscard={() => setD(clone2(st.data!))}
          onSave={async () => { const adsChanged = (d as any).ads !== (st.data as any).ads; const reason = adsChanged ? await noted(`ads ${(d as any).ads ? 'on' : 'off'}`) : ''; run(() => api<MoneySettings & { configVersion: number }>('/admin/money/settings', { method: 'PUT', body: { ...d, ...(reason ? { reason } : {}) } }), 'Saved successfully.', st.reload); }} label="Save money settings" />
      </Card>
    </>;
  }}</Gate>;
}

/** R153: a plan for businesses. What it raises is set in Limits (businessPlanSeats, businessPlanUpdates). */
function PlanForBusiness({ p, set }: { p: PlanRow; set: (f: string[]) => void }) {
  const m = useApi<{ type: string }>(`/admin/money/plans/${encodeURIComponent(p.id!)}/meta`); const { run, busy } = useAct(); const f = p.features ?? [];
  if (!m.data) return null;
  const biz = m.data.type === 'business';
  return <div className="row small"><label className="row"><input type="checkbox" checked={biz} disabled={busy} onChange={() => run(() => api(`/admin/money/plans/${encodeURIComponent(p.id!)}/meta`, { method: 'PUT', body: { ...m.data, type: biz ? 'individual' : 'business' } }), biz ? 'An ordinary plan again' : 'This plan is for businesses', m.reload)} />For businesses</label>
    {biz ? [['business_team', 'More people in the team'], ['business_updates', 'More updates a day'], ['ads_manager', 'Ads Manager, app and website']].map(([k, l]) => <label key={k} className="row"><input type="checkbox" checked={f.includes(k)} onChange={() => set(f.includes(k) ? f.filter(x => x !== k) : [...f, k])} />{l}</label>) : null}</div>;
}

/* One page, three ways in (pages/Payments.tsx): the menu's names open it at their part. */
const PayWaysPage = () => <Payments at="ways" />;
const PlansTab = () => /[?&]old=1/.test(location.hash) ? <><p><a className="btn sm ghost" href="#/plans">Back to the eight plans</a></p><PlansPage /></> : <Payments at="plans" />;
function PlansPage() {
  const pl = useApi<PlanRow[]>('/admin/money/plans');
  const cp = useApi<CountryPricing>('/admin/money/country-pricing');
  const { run, busy } = useAct();
  const [d, setD] = useState<PlanRow[] | null>(null);
  useEffect(() => { if (pl.data) setD(clone2(pl.data)); }, [pl.data]);
  return <Gate rs={[pl, cp]}>{() => {
    if (!d) return null;
    const cs = Object.entries(cp.data!); const dirty = JSON.stringify(d) !== JSON.stringify(pl.data);
    const set = (i: number, p: Partial<PlanRow>) => setD(d.map((x, j) => j === i ? { ...x, ...p } : x));
    return <Card title={`Backstage Pass plans · ${d.length}`} extra={<div className="row"><LivePill />{dirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}</div>}>
      <p className="note">Prices are in rupees (₹). Plans removed here are deactivated, not deleted. The owner’s changes save at once; a price, length, free trial or new plan from other staff waits for a second person.</p>
      <PendingPlans onChanged={() => { pl.reload(); }} />
      {d.map((p, i) => <div key={p.id ?? i} className="card fsec">
        <div className="row"><input aria-label="Plan name" value={p.name} onChange={e => set(i, { name: e.target.value })} />{p.demo && <Demo />}
          <select aria-label="Period" value={p.period} onChange={e => set(i, { period: e.target.value as PlanRow['period'] })}><option value="month">per month</option><option value="quarter">per quarter</option><option value="year">per year</option></select>
          <Toggle label="Active" on={p.active} onClick={() => set(i, { active: !p.active })} /><span className="muted small">{p.active ? 'active' : 'inactive'}</span>
          <button className="iconbtn sm" aria-label="Remove plan" onClick={() => setD(d.filter((_, j) => j !== i))}><Icon name="x" size={13} /></button></div>
        {p.id ? <PlanForBusiness p={p} set={f => set(i, { features: f })} /> : null}
        <label className="lbl">Perks</label><Chips items={p.perks} set={v => set(i, { perks: v })} ph="Add a perk" />
        <label className="lbl">Price in India (₹)</label>
        <div className="row">{cs.map(([c, v]) => <label key={c} className="row small"><b className="mono">{c}</b><span className="muted">{v.symbol}</span>
          <input type="number" min={0} step={0.01} style={{ width: 90 }} aria-label={`${c} price`} value={p.prices[c] != null ? p.prices[c] / 100 : ''} placeholder="—"
            onChange={e => { const pr = { ...p.prices }; if (e.target.value === '') delete pr[c]; else pr[c] = Math.round(+e.target.value * 100); set(i, { prices: pr }); }} /></label>)}</div>
      </div>)}
      <button className="btn sm ghost mt" onClick={() => setD([...d, { name: 'New plan', perks: [], period: 'month', prices: {}, active: true, sort: d.length + 1 }])}>Add plan</button>
      <SaveBar careful was={pl.data} now={d} dirty={dirty} busy={busy} msg="Plans are shown only when Money and Backstage Pass are on." onDiscard={() => setD(clone2(pl.data!))}
        onSave={() => run(() => api('/admin/money/plans', { method: 'PUT', body: d }), 'Saved successfully.', pl.reload)} label="Save plans" />
    </Card>;
  }}</Gate>;
}

function CountriesPage() {
  const cp = useApi<CountryPricing>('/admin/money/country-pricing');
  const { run, busy } = useAct();
  const [d, setD] = useState<[string, string, string][] | null>(null);
  const reset = () => setD(Object.entries(cp.data!).map(([c, v]) => [c, v.currency, v.symbol]));
  useEffect(() => { if (cp.data) reset(); }, [cp.data]); // eslint-disable-line react-hooks/exhaustive-deps
  return <Gate rs={[cp]}>{() => {
    if (!d) return null;
    const body = Object.fromEntries(d.map(([c, cur, s]) => [c, { currency: cur, symbol: s }])); const dirty = JSON.stringify(body) !== JSON.stringify(cp.data);
    const set = (i: number, k: number, v: string) => setD(d.map((r, j) => j === i ? r.map((x, n) => n === k ? v : x) as [string, string, string] : r));
    return <Card title={`Country pricing · ${d.length}`} extra={<div className="row"><LivePill />{dirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}</div>}>
      <p className="note">Each country listed here can get its own plan price. IN (₹ INR) is the base and can’t be removed.</p>
      <table><thead><tr><th>Country (ISO2)</th><th>Currency</th><th>Symbol</th><th>Example</th><th /></tr></thead><tbody>
        {d.map(([c, cur, s], i) => <tr key={i}><td><input className="mono" aria-label="country" value={c} maxLength={2} onChange={e => set(i, 0, e.target.value.toUpperCase())} /></td>
          <td><input className="mono" aria-label="currency" value={cur} maxLength={3} onChange={e => set(i, 1, e.target.value.toUpperCase())} /></td>
          <td><input aria-label="symbol" value={s} maxLength={5} onChange={e => set(i, 2, e.target.value)} /></td><td className="muted">{s}99</td>
          <td className="r">{c !== 'IN' && <button className="iconbtn sm" aria-label="Remove country" onClick={() => setD(d.filter((_, j) => j !== i))}><Icon name="x" size={13} /></button>}</td></tr>)}
      </tbody></table>
      <button className="btn sm ghost mt" onClick={() => setD([...d, ['', '', '']])}>Add country</button>
      <SaveBar careful was={cp.data} now={body} dirty={dirty} busy={busy} msg="Every save is written to Change history." onDiscard={reset} onSave={() => run(() => api('/admin/money/country-pricing', { method: 'PUT', body }), 'Saved successfully.', cp.reload)} label="Save countries" />
    </Card>;
  }}</Gate>;
}

const PLACES = ['feed', 'explore', 'settings', 'site_watch', 'site_trending', 'site_categories', 'site_communities'];      // site: our own ads on the public video website (vl9 21 Dec), only ads the admin ticks      // the server refuses any other, e.g. the old chat_list
const PLACE_NAME: Record<string, string> = { feed: 'Home feed', explore: 'Explore', settings: 'End of settings', site_watch: 'Website: Watch', site_trending: 'Website: Trending', site_categories: 'Website: Categories', site_communities: 'Website: Communities' };
function BoostsPage() {
  const cfgOk = useMay()('config.read'); const ads = useApi<AdRow[]>('/admin/ads');
  const sl = useApi<AdSlabs>('/admin/ads/slabs');
  const slabs = useApi<Slab[]>(cfgOk ? '/admin/slabs' : null);
  const { run, busy } = useAct();
  const [d, setD] = useState<AdRow[] | null>(null); const [ds, setDs] = useState<AdSlabs | null>(null);
  useEffect(() => { if (ads.data) setD(clone2(ads.data).map(a => ({ ...a, places: a.places.filter(p => PLACES.includes(p)) }))); }, [ads.data]);
  useEffect(() => { if (sl.data && slabs.data) setDs(Object.fromEntries(slabs.data.map(s => [s.key, sl.data![s.key] ? { ...sl.data![s.key], places: sl.data![s.key].places.filter(p => PLACES.includes(p)) } : { enabled: false, places: [], frequency: 8 }]))); }, [sl.data, slabs.data]);
  return <Gate rs={cfgOk ? [ads, sl, slabs] : [ads]}>{() => {
    if (!d || (cfgOk && !ds)) return null;
    const dirty = JSON.stringify(d) !== JSON.stringify(ads.data); const sdirty = JSON.stringify(ds) !== JSON.stringify(sl.data);
    const set = (i: number, p: Partial<AdRow>) => setD(d.map((x, j) => j === i ? { ...x, ...p } : x));
    const sset = (k: string, p: Partial<AdSlabs[string]>) => setDs(x => x && { ...x, [k]: { ...x[k], ...p } });
    return <>
      {ds && slabs.data ? <Card title="Ads by creator tier" extra={<div className="row"><LivePill />{sdirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}</div>}>
        <p className="note">Boosts appear only for viewers in a creator tier that has them on, only in the chosen places, at most one per N posts — and only while Money and Boosts are on.</p>
        <table><thead><tr><th>Creator tier</th><th>Boosts</th><th>Places</th><th>Every N posts</th></tr></thead><tbody>
          {slabs.data.map(s => { const v = ds[s.key]; return <tr key={s.key}><td><b>{s.name}</b> <small className="mono muted">{s.key}</small></td>
            <td><Toggle label={`Boosts for ${s.name}`} on={v.enabled} onClick={() => sset(s.key, { enabled: !v.enabled })} /></td>
            <td><div className="row">{PLACES.filter(p => !p.startsWith('site_')).map(p => { const on = v.places.includes(p); return <button key={p} className={'btn sm ' + (on ? 'prism' : 'ghost')} aria-pressed={on} onClick={() => sset(s.key, { places: on ? v.places.filter(x => x !== p) : [...v.places, p] })}>{PLACE_NAME[p] ?? p}</button>; })}</div></td>
            <td><input type="number" min={3} max={50} aria-label="frequency" value={v.frequency} onChange={e => sset(s.key, { frequency: Math.trunc(+e.target.value) })} /></td></tr>; })}
        </tbody></table>
        <SaveBar careful was={sl.data} now={ds} dirty={sdirty} busy={busy} msg="Saved for each creator tier and kept in Change history." onDiscard={() => setDs(clone2(sl.data!))} onSave={() => run(() => api('/admin/ads/slabs', { method: 'PUT', body: ds }), 'Saved successfully.', sl.reload)} label="Save slabs" />
      </Card> : null}
      <Card title={`Boosts · ${d.length}`} extra={<div className="row"><LivePill />{dirty ? <Pill tone="amber">Unsaved</Pill> : <Pill tone="gray">Saved</Pill>}</div>}>
        <p className="note">Admin-created ads only. The app always labels them “Sponsored”. Links must be https.</p>
        <table><thead><tr><th>Title / body</th><th>Sponsor</th><th>CTA → URL</th><th>Places</th><th>Seen</th><th>Live</th><th /></tr></thead><tbody>
          {d.map((a, i) => <tr key={a.id ?? i}>
            <td><input aria-label="title" value={a.title} onChange={e => set(i, { title: e.target.value })} /><input aria-label="body" value={a.body} onChange={e => set(i, { body: e.target.value })} />{a.demo && <Demo />}</td>
            <td><input aria-label="sponsor" value={a.sponsor} onChange={e => set(i, { sponsor: e.target.value })} /></td>
            <td><input aria-label="cta" value={a.cta} onChange={e => set(i, { cta: e.target.value })} /><input className="mono" aria-label="url" value={a.url} onChange={e => set(i, { url: e.target.value })} /></td>
            <td><div className="chips">{PLACES.map(p => { const on = a.places.includes(p); return <button key={p} className={'btn sm ' + (on ? 'prism' : 'ghost')} aria-pressed={on} onClick={() => set(i, { places: on ? a.places.filter(x => x !== p) : [...a.places, p] })}>{PLACE_NAME[p] ?? p}</button>; })}</div></td>
            <td className="muted">{a.impressions ?? 0}</td>
            <td><Toggle label="Active" on={a.active} onClick={() => set(i, { active: !a.active })} /></td>
            <td className="r"><button className="iconbtn sm" aria-label="Delete ad" onClick={() => setD(d.filter((_, j) => j !== i))}><Icon name="x" size={13} /></button></td></tr>)}
        </tbody></table>
        <button className="btn sm ghost mt" onClick={() => setD([...d, { title: 'New Boost', body: '', cta: 'Learn more', url: 'https://', sponsor: '', places: ['feed'], active: false }])}>Add Boost</button>
        <SaveBar careful was={ads.data} now={d} dirty={dirty} busy={busy} msg="Removing an ad here deletes it." onDiscard={() => setD(clone2(ads.data!))} onSave={() => run(() => api('/admin/ads', { method: 'PUT', body: d }), 'Saved successfully.', ads.reload)} label="Save Boosts" />
      </Card>
    </>;
  }}</Gate>;
}

function StashPage() {
  const r = useApi<{ products: ProductRow[]; orders: OrderRow[] }>('/admin/store');
  const { run, busy } = useAct();
  return <Gate rs={[r]}>{() => <>
    <Card title={`Stash products · ${r.data!.products.length}`} extra={<Fresh r={r} />}>
      <table><thead><tr><th>Product</th><th>Creator</th><th>Price</th><th>Kind</th><th>Stock</th><th>Status</th><th /></tr></thead><tbody>
        {r.data!.products.map(p => <tr key={p.id} className={p.active ? '' : 'dim'}><td><b>{p.title}</b> {p.demo && <Demo />}<br /><small className="muted">{p.desc}</small></td>
          <td className="mono">{p.creatorHandle}</td><td>{p.price.amount ? p.price.display : 'Free'}</td><td>{codeWord(p.kind)}</td><td>{p.stock ?? '∞'}</td>
          <td>{p.active ? <Pill tone="mint">listed</Pill> : <Pill tone="red">hidden</Pill>}</td>
          <td className="r">{p.inShop ? <a className="btn sm ghost" href="#/shop">Open Shop</a> : <button disabled={busy} className={'btn sm ' + (p.active ? 'danger' : 'ghost')} onClick={() => run(() => api(`/admin/store/products/${p.id}`, { method: 'PATCH', body: { active: !p.active } }), `${p.title} ${p.active ? 'hidden' : 'listed'}`, r.reload)}>{p.active ? 'Hide' : 'Relist'}</button>}</td></tr>)}
        {!r.data!.products.length && <tr><td colSpan={7} className="empty">No products yet.</td></tr>}
      </tbody></table></Card>
    <Card title={`Stash orders · ${r.data!.orders.length}`}>
      <table><thead><tr><th>Order</th><th>Amount</th><th>Provider</th><th>Status</th><th>Fee</th><th>When</th></tr></thead><tbody>
        {r.data!.orders.map(o => <tr key={o.id}><td className="mono">{o.id}</td><td>{paise(o.amount)}</td><td>{codeWord(o.provider)}{o.testMode && <Pill tone="amber">test</Pill>}</td><td><St v={o.status} /></td><td>{paise(o.fee)}</td><td className="muted">{when(o.at)}</td></tr>)}
        {!r.data!.orders.length && <tr><td colSpan={6} className="empty">No orders yet — orders appear when a fan checks out with a connected payment Plug.</td></tr>}
      </tbody></table></Card>
  </>}</Gate>;
}

const PLUGS: { k: string; name: string; desc: string; fields: [string, string, boolean][] }[] = [
  { k: 'razorpay', name: 'Razorpay', desc: 'Payment Links for Backstage Pass, Stash and Props. Test keys start with rzp_test_.', fields: [['keyId', 'Key ID', false], ['keySecret', 'Key secret', true], ['webhookSecret', 'Webhook secret', true]] },
  { k: 'cashfree', name: 'Cashfree', desc: 'Payment Links via Cashfree PG. Test mode uses sandbox.cashfree.com.', fields: [['appId', 'App ID', false], ['secretKey', 'Secret key', true], ['webhookSecret', 'Webhook secret (optional — falls back to secret key)', true]] },
  { k: 'msg91', name: 'MSG91', desc: 'Sign-in and sign-up codes by SMS and email. SMS: a DLT-approved template with ##OTP##. Email: a template with {{otp}} and {{name}}. "Configured" needs the auth key plus both templates.', fields: [['authKey', 'Auth key (shared)', true], ['smsTemplateId', 'SMS template ID (SendOTP, DLT approved)', false], ['emailTemplateId', 'Email template ID', false], ['emailSender', 'From email (verified domain)', false], ['emailFromName', 'From name (default LoopVib)', false], ['dltTemplateId', 'DLT template ID (stored for records)', false]] },
  { k: 'maps', name: 'Maps', desc: 'Place search & location tags. Google Geocoding or Mapbox.', fields: [['key', 'API key / access token', true]] },
  { k: 'turn', name: 'TURN (calls)', desc: 'Relay for voice & video calls behind strict NATs. Use a shared secret (coturn use-auth-secret) for short-lived credentials, or a static username + credential.', fields: [['urls', 'URLs (comma-separated turn:, turns:, stun:)', false], ['username', 'Static username', false], ['credential', 'Static credential', true], ['sharedSecret', 'Shared secret (coturn static-auth-secret)', true]] },
  { k: 'expo', name: 'Expo push', desc: 'Push notifications via the Expo Push API. Works without a token; add an access token if Enhanced Push Security is on.', fields: [['accessToken', 'Access token (optional)', true]] },
  { k: 'payu', name: 'PayU', desc: 'PayU checkout. Used only when you pick it as a payment route in Connect. PayU needs the payer to have an email address.', fields: [['merchantKey', 'Merchant key', false], ['salt', 'Salt (v2)', true], ['webhookSecret', 'Webhook secret (optional)', true]] },
  { k: 'phonepe', name: 'PhonePe', desc: 'PhonePe checkout. Used only when you pick it as a payment route in Connect. Webhook: choose SHA in PhonePe, and enter its username:password here.', fields: [['clientId', 'Client ID', false], ['clientVersion', 'Client version', false], ['clientSecret', 'Client secret', true], ['webhookSecret', 'Webhook username:password', true]] },
  { k: 'paytm', name: 'Paytm', desc: 'Paytm checkout. Used only when you pick it as a payment route in Connect.', fields: [['mid', 'Merchant ID (MID)', false], ['website', 'Website name (optional)', false], ['merchantKey', 'Merchant key', true]] },
  { k: 'jioTrueConnect', name: 'Jio TrueConnect (SMS)', desc: 'Alternative DLT SMS route. Stored encrypted now; login SMS uses MSG91 until this adapter ships.', fields: [['apiKey', 'API key', true], ['entityId', 'DLT entity ID', false], ['senderId', 'Sender ID (header)', false], ['templateId', 'OTP template ID', false], ['apiUrl', 'API base URL', false]] },
  { k: 'razorpayx', name: 'RazorpayX (creator payouts)', desc: 'Sends creator payouts. Nothing is paid out until payouts are switched on.', fields: [['keyId', 'Key ID', false], ['accountNumber', 'Account number', false], ['keySecret', 'Key secret', true], ['webhookSecret', 'Webhook secret', true]] },
  { k: 'cashfreePayouts', name: 'Cashfree Payouts', desc: 'The other way to send creator payouts.', fields: [['clientId', 'Client ID', false], ['clientSecret', 'Client secret', true], ['webhookSecret', 'Webhook secret', true]] },
  { k: 'livekit', name: 'LiveKit', desc: 'Media server for Glow Live and big group calls.', fields: [['url', 'Server URL (wss://)', false], ['apiKey', 'API key', false], ['apiSecret', 'API secret', true]] },
  { k: 'scanner', name: 'Safety scanner', desc: 'Checks uploads. Test sends one empty request.', fields: [['url', 'URL', false], ['apiKey', 'API key', true]] },
  ...([['stays', 'Hotels and stays'], ['trains', 'Trains'], ['buses', 'Buses'], ['flights', 'Flights'], ['cabs', 'Cabs'], ['foodOrders', 'Food'], ['weather', 'Weather']] as const).map(([k, t]) => ({
    k, name: `Travel: ${t}`, desc: k === 'trains' ? 'Paste the partner’s key here (stored encrypted, never shown again). Live PNR status and fares use it when “Live train status and fares” is on.' : 'Paste the partner’s key here. It is stored encrypted; the app does not call this partner yet.',
    fields: [['partner', 'Partner name', false], ['apiUrl', k === 'trains' ? 'Live status address, with {pnr}' : 'API address', false], ['apiKey', 'API key', true], ['apiSecret', 'Secret (optional)', true],
      ...(k === 'trains' ? [['faresUrl', 'Fares address, with {from} {to} {date}', false], ['keyHeader', 'Header the key goes in (Authorization)', false], ['keyPrefix', 'Text before the key (optional)', false]] : [])] as [string, string, boolean][] })),
  { k: 'travelBooking', name: 'Travel: Booking', desc: 'The booking partner’s key. Booking opens only after this key is saved, switched on here, and the owner turns on “Booking in LoopVib”.', fields: [['provider', 'Partner name', false], ['url', 'API address', false], ['apiKey', 'API key', true], ['keyHeader', 'Header the key goes in', false]] },
  { k: 'googleSignIn', name: 'Sign in with Google', desc: 'OAuth client ID(s) from Google Cloud Console (free; comma-separated for web / Android / iOS). Only existing accounts sign in; new people finish the normal sign-up.', fields: [['clientIds', 'OAuth client ID(s)', false]] },
  { k: 'googleAnalytics', name: 'Google Analytics', desc: 'Optional. Only the key check works so far; nothing about people is sent. The check needs “Outside ad services” switched on.', fields: [['measurementId', 'Measurement ID (starts with G-)', false], ['apiSecret', 'API secret (Measurement Protocol)', true]] },
  { k: 'googleAds', name: 'Google Ads', desc: 'Optional. Only the key check works so far; nothing about people is sent. The check needs “Outside ad services” switched on.', fields: [['customerId', 'Customer ID (10 numbers)', false], ['developerToken', 'Developer token', true], ['clientId', 'OAuth client ID', false], ['clientSecret', 'OAuth client secret', true], ['refreshToken', 'Refresh token', true], ['apiVersion', 'API version, like v26 (optional)', false]] },
  { k: 'metaAds', name: 'Meta ads (Facebook and Instagram)', desc: 'Optional. Only the key check works so far; nothing about people is sent. The check needs “Outside ad services” switched on and a test event code.', fields: [['pixelId', 'Pixel ID', false], ['accessToken', 'Access token of the Conversions API', true], ['testEventCode', 'Test event code (Events Manager)', false], ['apiVersion', 'API version, like v27.0 (optional)', false]] },
  { k: 'smtp', name: 'SMTP email', desc: 'Your own mail server for sign-in codes and notices (alternative to MSG91 email). Test logs in without sending.', fields: [['host', 'Host', false], ['port', 'Port (587 = STARTTLS)', false], ['username', 'Username', false], ['password', 'Password', true], ['fromEmail', 'From email', false], ['fromName', 'From name', false]] },
  { k: 'ai', name: 'AI / chatbot', desc: 'Key for AI features and the assistant (Anthropic, OpenAI or Google Gemini). Test lists models — no tokens are spent.', fields: [['apiKey', 'API key', true], ['model', 'Model (optional)', false]] },
];
function PlugCard({ p, v: v0, reload }: { p: typeof PLUGS[number]; v?: Plug; reload: () => void }) {
  const v: Plug = v0 ?? { configured: false, mode: '' };
  const { run, busy } = useAct();
  const [d, setD] = useState<Record<string, string | boolean>>({});
  const [res, setRes] = useState<{ ok: boolean; message: string } | null>(null);
  const val = (k: string) => (k in d ? d[k] : v[k]) as string | boolean | undefined;
  const dirty = Object.keys(d).length > 0;
  return <Card title={p.name} extra={<div className="row">{v.configured ? <Pill tone="mint">connected</Pill> : <Pill tone="gray">not set</Pill>}{!!val('mode') && <Pill tone={val('mode') === 'live' ? 'red' : 'amber'}>{String(val('mode'))}</Pill>}</div>}>
    <p className="note">{p.desc}</p>
    {!!v0?.mode && <Field label="Mode" hint="Test uses the test keys, so no real money moves."><Tabs v={String(val('mode'))} set={m => setD({ ...d, mode: m })} opts={[['test', 'Test'], ['live', 'Live']]} /></Field>}
    {!v0 && <p className="note">This Plug isn’t on the server yet — update the backend to save it.</p>}
    {p.k === 'maps' && <Field label="Provider"><select aria-label="Provider" value={String(val('provider'))} onChange={e => setD({ ...d, provider: e.target.value })}><option value="google">Google</option><option value="mapbox">Mapbox</option></select></Field>}
    {p.k === 'ai' && <Field label="Provider"><select aria-label="Provider" value={String(val('provider') || 'anthropic')} onChange={e => setD({ ...d, provider: e.target.value })}><option value="anthropic">Anthropic (Claude)</option><option value="openai">OpenAI</option><option value="gemini">Google Gemini</option></select></Field>}
    {v0 && 'enabled' in v0 && p.k !== 'msg91' && <Field label="Enabled" hint="Off = keys kept but not used."><Toggle label={`${p.name} enabled`} on={!!val('enabled')} onClick={() => setD({ ...d, enabled: !val('enabled') })} /></Field>}
    {p.k === 'msg91' && <Field label="Send login codes via MSG91" hint="Off = demo codes only."><Toggle label="MSG91 enabled" on={!!val('enabled')} onClick={() => setD({ ...d, enabled: !val('enabled') })} /></Field>}
    {p.fields.map(([k, l, secret]) => <Field key={k} label={l} hint={secret ? (v[k] ? `Saved: ${v[k]}` : 'Not saved') : undefined}>
      <input type={secret ? 'password' : 'text'} autoComplete="off" className="mono" aria-label={`${p.name} ${l}`} value={k in d ? String(d[k]) : secret ? '' : String(v[k] ?? '')}
        placeholder={secret ? (v[k] ? 'Leave blank to keep' : 'Paste secret') : ''} onChange={e => setD({ ...d, [k]: e.target.value })} /></Field>)}
    <div className="row mt">
      <button className="btn sm prism" disabled={!dirty || busy} onClick={() => run(() => api('/admin/integrations', { method: 'PUT', body: { [p.k]: d } }), `${p.name} saved`, () => { setD({}); reload(); })}>Save</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api<{ ok: boolean; message: string }>(`/admin/integrations/${p.k}/test`, { method: 'POST' }), undefined, setRes)}>Test connection</button>
      {res && <span className={'small ' + (res.ok ? '' : 'red')} data-test-result><Icon name={res.ok ? 'check' : 'x'} size={14} /> {res.message}</span>}
    </div>
  </Card>;
}
function PlugsPage() {
  const r = useApi<Record<string, Plug>>('/admin/integrations');
  return <Gate rs={[r]}>{() => <>
    <div className="notready"><Icon name="key" size={16} /><span><b>Keys you enter are encrypted; we never show them again.</b> Saved secrets appear only as ••••last4. Leave a secret blank to keep it.</span></div>
    <div className="grid g2">{PLUGS.map(p => <PlugCard key={p.k} p={p} v={r.data![p.k]} reload={r.reload} />)}</div>
  </>}</Gate>;
}

/** Search groups for money pages: plans, Stash products, Boosts, Plugs. */
function useMoneySearch(t: string) {
  const on = !!t;
  const pl = useApi<PlanRow[]>(on ? '/admin/money/plans' : null);
  const st = useApi<{ products: ProductRow[] }>(on ? '/admin/store' : null);
  const ads = useApi<AdRow[]>(on ? '/admin/ads' : null);
  const ig = useApi<Record<string, Plug>>(on ? '/admin/integrations' : null);
  if (!on) return [];
  const has = (...xs: (string | number | undefined)[]) => xs.join(' ').toLowerCase().includes(t) || matches(t, ...xs);   // task words, synonyms, one wrong letter (adminFind)
  type Row = { k: string; title: ReactNode; sub: ReactNode; tag?: ReactNode; href: string };
  const g: [string, string, Row[]][] = [
    ['Backstage Pass plans', 'plans', (pl.data ?? []).filter(p => has(p.name, p.id, p.perks.join(' '), 'plan backstage subscription')).map(p => ({ k: p.id ?? p.name, title: p.name, sub: `${p.id} · ${Object.entries(p.prices).map(([c, a]) => `${c} ${a / 100}`).join(', ')}`, tag: p.active ? <Pill tone="mint">active</Pill> : <Pill tone="gray">inactive</Pill>, href: '#/plans' }))],
    ['Stash products', 'stash', (st.data?.products ?? []).filter(p => has(p.title, p.desc, p.id, p.creatorHandle, 'stash store product')).map(p => ({ k: p.id, title: p.title, sub: `${p.creatorHandle} · ${p.price.display}`, tag: p.active ? undefined : <Pill tone="red">hidden</Pill>, href: '#/stash' }))],
    ['Boosts', 'boosts', (ads.data ?? []).filter(a => has(a.title, a.sponsor, a.body, a.url, 'boost ad sponsored')).map(a => ({ k: a.id ?? a.title, title: a.title, sub: `${a.sponsor} · ${a.places.join(', ')}`, href: '#/boosts' }))],
    ['Plugs', 'plugs', PLUGS.filter(p => has(p.k, p.name, p.desc, 'plug integration keys')).map(p => ({ k: p.k, title: p.name, sub: p.desc, tag: ig.data?.[p.k]?.configured ? <Pill tone="mint">connected</Pill> : <Pill tone="gray">not set</Pill>, href: '#/plugs' }))],
  ];
  return g;
}


/* ===================== Brand & community — Promos, Uploads, Members ===================== */
type PromoTarget = { global: boolean; countries: string[]; zones: string[]; states: string[] };
type PromoRow = { tag?: string; id?: string; title: string; body: string; kind: string; mediaUrl: string | null; url: string | null; cta: string | null; placement: string[];
  target: PromoTarget; startAt: number | null; endAt: number | null; active: boolean; priority: number; by?: string; at?: number; label?: string };
type PromoPreview = { country: string; state: string; zones: string[]; enabled: boolean; items: PromoRow[] };
const PROMO_PLACES: [string, string][] = [['home_banner', 'Home banner'], ['feed', 'Feed card'], ['chat_list', 'Chat list'], ['splash', 'Splash'], ['explore', 'Explore']];
const PROMO_KINDS = ['banner', 'card', 'video', 'image', 'link', 'post'];
const NEW_PROMO: PromoRow = { title: '', body: '', kind: 'card', mediaUrl: null, url: 'https://vibeloop.app', cta: 'Learn more', placement: ['feed'],
  target: { global: true, countries: [], zones: [], states: [] }, startAt: null, endAt: null, active: true, priority: 0 };
const mediaSrc = (u: string | null) => !u ? null : u.startsWith('/media/') ? API_URL + u : u;
const toLocal = msToIst; const fromLocal = istToMs;
const targetText = (t: PromoTarget) => t.global ? 'Global' : [t.countries.length && t.countries.join(', '), t.zones.length && 'zone ' + t.zones.join(', '), t.states.length && 'state ' + t.states.join(', ')].filter(Boolean).join(' · ') || '—';
const windowText = (p: PromoRow) => {
  const now = Date.now();
  if (p.startAt && p.startAt > now) return <Pill tone="amber">starts {when(p.startAt)}</Pill>;
  if (p.endAt && p.endAt < now) return <Pill tone="gray">ended</Pill>;
  return p.endAt ? <span className="muted small">until {when(p.endAt)}</span> : <span className="muted small">always on</span>;
};

function PromoCard({ p, place }: { p: PromoRow; place: string }) {
  const img = mediaSrc(p.mediaUrl);
  const media = img ? (p.kind === 'video' ? <video src={img} muted /> : <img src={img} alt="" />) : <div className="pc-ph"><Icon name="promos" size={22} /></div>;
  return <div className={'pcard pc-' + place}>
    {place !== 'chat_list' && <div className="pc-media">{media}</div>}
    {place === 'chat_list' && <span className="pc-dot"><Icon name="promos" size={16} /></span>}
    <div className="pc-body"><span className="pc-label">{p.label ?? 'From LoopVib'}</span><b>{p.title || 'Promo title'}</b>{p.body && <small>{p.body}</small>}</div>
    {p.cta && <span className="pc-cta">{p.cta}</span>}
  </div>;
}

function PromosPage() {
  const list = useApi<PromoRow[]>('/admin/promos');
  const cfgOk = useMay()('config.read'); const zones = useApi<Record<string, Zone>>(cfgOk ? '/admin/zones' : null);
  const layers = useApi<LayersRes>(cfgOk ? '/admin/config/layers' : null);
  const { run, busy } = useAct();
  const editId = hp('edit');
  const [d, setD] = useState<PromoRow | null>(null);
  const [pct, setPct] = useState<number | null>(null);
  useEffect(() => {
    if (!list.data) return;
    if (editId === 'new') setD(clone2(NEW_PROMO)); else if (editId) { const x = list.data.find(p => p.id === editId); setD(x ? clone2(x) : null); } else setD(null);
  }, [editId, list.data]);
  const [pc, setPc] = useState(hp('pc') ?? 'IN'); const [ps, setPs] = useState(hp('ps') ?? 'TN'); const [pp, setPp] = useState(hp('pp') ?? '');
  const prev = useApi<PromoPreview>(`/admin/promos/preview?country=${encodeURIComponent(pc)}&state=${encodeURIComponent(ps)}${pp ? '&placement=' + pp : ''}`);
  const open = (id: string | null) => setHp('edit', id);
  return <Gate rs={cfgOk ? [list, zones, layers] : [list]}>{() => {
    const base = layers.data?.layers.base ?? {};
    const enabled = base.features?.promos !== false;
    const flip = () => run(() => api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...(base.features ?? {}), promos: !enabled } } }), `Promos ${enabled ? 'switched off' : 'switched on'} for everyone`, layers.reload);
    const set = (p: Partial<PromoRow>) => setD(x => x && { ...x, ...p });
    const setT = (p: Partial<PromoTarget>) => setD(x => x && { ...x, target: { ...x.target, ...p } });
    const shownTag = d?.tag ?? '';      // UX 56: what this page showed; empty = no check
    const save = () => d && run(() => d.id ? api(`/admin/promos/${d.id}?was=${shownTag}`, { method: 'PATCH', body: d }).catch(e => { list.reload(); throw e; }) : api<PromoRow>('/admin/promos', { method: 'POST', body: d }), d.id ? 'Saved successfully.' : 'Promo created', () => { list.reload(); prev.reload(); open(null); });
    const upload = async (f: File | undefined) => {
      if (!f) return; setPct(0);
      await run(() => uploadFile(f, setPct), 'Media uploaded', r => set({ mediaUrl: r.url, kind: r.kind === 'video' ? 'video' : d?.kind === 'video' ? 'image' : d?.kind ?? 'image' }));
      setPct(null);
    };
    return <>
      <Card title="Promos" extra={<div className="row"><Fresh r={list} />{cfgOk ? <><span className="small muted">Promos</span><Toggle label="Promos switch" on={enabled} onClick={flip} disabled={busy} /></> : null}<PageActions><button className="btn sm prism" onClick={() => open('new')}><Icon name="t-plus" size={14} />New promo</button></PageActions></div>}>
        <p className="note">Our own brand promotions — shown to everyone the targeting matches, labelled “From LoopVib”. Not ads: no sponsor, no money switch. {enabled ? '' : <b className="red">Promos are switched off for every country.</b>}</p>
        <table><thead><tr><th>Promo</th><th>Placements</th><th>Targeting</th><th>Schedule</th><th className="c">Priority</th><th>Status</th><th /></tr></thead><tbody>
          {list.data!.map(p => <tr key={p.id} className={p.active ? '' : 'dim'}>
            <td><div className="who"><span className="pthumb">{p.mediaUrl ? <img src={mediaSrc(p.mediaUrl)!} alt="" /> : <Icon name="promos" size={16} />}</span><div><b>{p.title}</b><small>{codeWord(p.kind)} · {p.cta ?? 'no CTA'} → {p.url ?? '—'}</small></div></div></td>
            <td><div className="chips">{p.placement.map(x => <span key={x} className="tag">{PROMO_PLACES.find(y => y[0] === x)?.[1] ?? x}</span>)}</div></td>
            <td className="small">{targetText(p.target)}</td>
            <td>{windowText(p)}</td>
            <td className="c num">{p.priority}</td>
            <td>{p.active ? <Pill tone="mint">active</Pill> : <Pill tone="gray">paused</Pill>}</td>
            <td className="r"><button className="btn sm ghost" onClick={() => open(p.id!)}>Edit</button></td></tr>)}
          {!list.data!.length && <tr><td colSpan={7} className="empty">No promos yet.</td></tr>}
        </tbody></table>
      </Card>
      {d && <div className="grid g1-2">
        <Card title={d.id ? `Edit · ${d.title}` : 'New promo'} className="peditor" extra={d.id ? <code>{d.id}</code> : undefined}>
          <span className="lbl">Title</span><input className="wide" aria-label="title" maxLength={120} value={d.title} onChange={e => set({ title: e.target.value })} placeholder="Kovai creators meetup" />
          <span className="lbl">Body</span><textarea rows={2} aria-label="body" maxLength={500} value={d.body} onChange={e => set({ body: e.target.value })} />
          <div className="fgrid">
            <label><span className="lbl">Kind</span><select value={d.kind} onChange={e => set({ kind: e.target.value })}>{PROMO_KINDS.map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select></label>
            <label><span className="lbl">Priority</span><input type="number" min={-100} max={1000} value={d.priority} onChange={e => set({ priority: Math.trunc(+e.target.value) })} /></label>
            <label><span className="lbl">CTA label</span><input maxLength={30} value={d.cta ?? ''} onChange={e => set({ cta: e.target.value || null })} /></label>
            <label><span className="lbl">CTA link</span><input className="mono" value={d.url ?? ''} onChange={e => set({ url: e.target.value || null })} placeholder="https://" /></label>
          </div>
          <span className="lbl">Media</span>
          <div className="row"><label className="btn sm ghost"><Icon name="uploads" size={14} />{pct !== null ? `Uploading ${pct}%` : 'Upload image / video'}<input type="file" hidden accept="image/*,video/mp4,video/quicktime,video/webm" onChange={e => upload(e.target.files?.[0])} /></label>
            <input className="mono grow" aria-label="media url" value={d.mediaUrl ?? ''} onChange={e => set({ mediaUrl: e.target.value || null })} placeholder="/media/… or https://…" /></div>
          <span className="lbl">Placements</span>
          <div className="chips">{PROMO_PLACES.map(([k, l]) => { const on = d.placement.includes(k); return <button key={k} className={'btn sm ' + (on ? 'prism' : 'ghost')} aria-pressed={on} onClick={() => set({ placement: on ? d.placement.filter(x => x !== k) : [...d.placement, k] })}>{l}</button>; })}</div>
          <span className="lbl">Targeting</span>
          <div className="ptarget">
            <Field label="Global" hint="Everyone, every country. Turn off to target places."><Toggle label="Global" on={d.target.global} onClick={() => setT({ global: !d.target.global })} /></Field>
            {!d.target.global && <>
              <div className="trow"><b>Countries</b><Chips items={d.target.countries} set={v => setT({ countries: v.map(x => x.toUpperCase().slice(0, 2)) })} ph="ISO2, e.g. IN" mono /></div>
              <div className="trow"><b>Zones</b><div className="chips">{Object.entries(zones.data ?? {}).map(([k, z]) => { const on = d.target.zones.includes(k); return <button key={k} title={z.name} className={'btn sm ' + (on ? 'prism' : 'ghost')} aria-pressed={on} onClick={() => setT({ zones: on ? d.target.zones.filter(x => x !== k) : [...d.target.zones, k] })}>{k}</button>; })}</div></div>
              <div className="trow"><b>States</b><Chips items={d.target.states} set={v => setT({ states: v.map(x => x.toUpperCase().slice(0, 3)) })} ph="e.g. TN" mono /></div>
              <p className="note">Filled lists combine with AND — countries IN + states TN reaches Tamil Nadu only.</p></>}
          </div>
          <span className="lbl">Schedule</span>
          <div className="fgrid"><label><small>Starts (India time)</small><input type="datetime-local" value={toLocal(d.startAt)} onChange={e => set({ startAt: fromLocal(e.target.value) })} /></label>
            <label><small>Ends (India time)</small><input type="datetime-local" value={toLocal(d.endAt)} onChange={e => set({ endAt: fromLocal(e.target.value) })} /></label></div>
          <Field label="Active" hint="Paused promos are never served."><Toggle label="Active" on={d.active} onClick={() => set({ active: !d.active })} /></Field>
          <div className="row end mt">{d.id && <button className="btn sm danger" disabled={busy} onClick={async () => await sure(`Delete “${d.title}”?`) && run(() => api(`/admin/promos/${d.id}`, { method: 'DELETE' }), 'Promo deleted', () => { list.reload(); prev.reload(); open(null); })}>Delete</button>}
            <button className="btn sm ghost" onClick={() => open(null)}>Cancel</button><button className="btn sm prism" disabled={busy || !d.title.trim() || !d.placement.length} onClick={save}>{d.id ? 'Save promo' : 'Create promo'}</button></div>
        </Card>
        <Card title="Live preview" extra={<span className="muted small">{d.placement.length} placement{d.placement.length === 1 ? '' : 's'}</span>}>
          <div className="pprev">{d.placement.map(pl => <div key={pl}><span className="lbl">{PROMO_PLACES.find(x => x[0] === pl)?.[1]}</span><PromoCard p={d} place={pl} /></div>)}
            {!d.placement.length && <p className="empty">Pick at least one placement.</p>}</div>
        </Card>
      </div>}
      <Card title="Preview as" extra={<div className="row"><input className="cc" aria-label="preview country" value={pc} maxLength={2} onChange={e => setPc(e.target.value.toUpperCase())} />
        <input className="cc" aria-label="preview state" value={ps} maxLength={3} placeholder="state" onChange={e => setPs(e.target.value.toUpperCase())} />
        <select aria-label="preview placement" value={pp} onChange={e => setPp(e.target.value)}><option value="">All placements</option>{PROMO_PLACES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>}>
        {prev.error ? <ApiErr msg={prev.error} retry={prev.reload} /> : !prev.data ? <p className="loading">Loading…</p> : <>
          <p className="note">A viewer in <b>{prev.data.country || '—'}{prev.data.state ? ' / ' + prev.data.state : ''}</b> (zones {prev.data.zones.join(', ') || '—'}) sees {prev.data.items.length} promo{prev.data.items.length === 1 ? '' : 's'}, highest priority first.{!prev.data.enabled && <b className="red"> Promos are switched off for this viewer.</b>}</p>
          <div className="pgrid">{prev.data.items.map(p => <div key={p.id}><span className="lbl">{p.placement.map(x => PROMO_PLACES.find(y => y[0] === x)?.[1] ?? x).join(', ')}, priority {p.priority}</span><PromoCard p={p} place={p.placement[0]} /></div>)}
            {!prev.data.items.length && <p className="empty">Nothing matches this viewer.</p>}</div></>}
      </Card>
    </>;
  }}</Gate>;
}

type UploadRow = { id: string; name: string | null; kind: string; mime: string; size: number; owner: string | null; at: number; url: string; durationSec: number | null };
const bytes = (n: number) => n >= 1 << 30 ? (n / (1 << 30)).toFixed(2) + ' GB' : n >= 1 << 20 ? (n / (1 << 20)).toFixed(1) + ' MB' : n >= 1024 ? Math.round(n / 1024) + ' KB' : n + ' B';
function UploadsPage() {
  const [q, setQ] = useState('');
  const r = useApi<UploadRow[]>('/admin/uploads' + (q.trim() ? '?q=' + encodeURIComponent(q.trim()) : ''));
  const { run, busy } = useAct(); const [pct, setPct] = useState<number | null>(null);
  const up = async (f?: File) => { if (!f) return; setPct(0); await run(() => uploadFile(f, setPct), 'Uploaded ' + f.name, r.reload); setPct(null); };
  return <Card title={r.data ? `${r.data.length} files` : 'Uploads'} extra={<div className="row"><Fresh r={r} /><Search v={q} set={setQ} ph="Search file name or id" />
    <label className="btn sm prism"><Icon name="uploads" size={14} />{pct !== null ? `Uploading ${pct}%` : 'Upload file'}<input type="file" hidden disabled={busy} onChange={e => up(e.target.files?.[0])} /></label></div>}>
    <p className="note">Resumable uploads up to 1 GB (5 MB chunks). Type is checked by extension <i>and</i> file contents; executables and scripts are refused. Videos for posts and Blinks must be 60 s or shorter.</p>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> :
      <table><thead><tr><th>File</th><th>Kind</th><th>Size</th><th>Owner</th><th>Uploaded</th></tr></thead><tbody>
        {r.data.map(m => <tr key={m.id}><td><a className="link" href={API_URL + m.url} target="_blank" rel="noreferrer"><b>{m.name ?? m.id}</b></a><small className="mono">{m.mime}</small></td>
          <td><span className="tag">{codeWord(m.kind)}</span>{m.durationSec ? <small>{m.durationSec.toFixed(0)} s</small> : null}</td><td className="num">{bytes(m.size)}</td><td>{m.owner}</td><td className="muted">{when(m.at)}</td></tr>)}
        {!r.data.length && <tr><td colSpan={5} className="empty">No uploads yet.</td></tr>}
      </tbody></table>}
  </Card>;
}

type Member = ApiUser & { hue: number; verified: boolean; phone?: string | null; phoneVerified?: boolean; emailVerified?: boolean; avatarSocial: string | null; avatarChat: string | null; cover: string | null; lastSeenAt: number | null; lastSeenVisible: boolean;
  city: string; state: string; country: string | null; lang: string | null; pronouns: string; links: string[]; bio: string; chatBio: string;
  moodDrop: { moji: number; text: string; at: number } | null; counts: Record<string, number> };
const ago = (t: number | null) => { if (!t) return 'never'; const m = Math.round((Date.now() - t) / 60000); return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`; };
function MemberAvatar({ src, name, hue, size = 64 }: { src: string | null; name: string; hue?: number; size?: number }) {
  return src ? <img className="mav" style={{ width: size, height: size }} src={mediaSrc(src)!} alt="" /> :
    <span className="mav" style={{ width: size, height: size, fontSize: size * .38, background: `hsl(${hue ?? 250} 30% 92%)`, color: `hsl(${hue ?? 250} 35% 32%)` }}>{name.split(/\s+/).map(x => x[0]).slice(0, 2).join('').toUpperCase()}</span>;
}
type SecInfo = { failed30?: number; activeDays30?: number; history?: { id: string; device: string; ip: string; createdAt: number; lastSeen: number; endedAt: number | null }[]; twoFactor: boolean; sessions: { id: string; device: string; ip: string; createdAt: number; lastSeen: number }[]; events: { at: number; kind: string; detail: string; ip: string }[] };
/** Login safety for one member: 2FA state, signed-in devices, recent security events; support can reset 2FA or sign out everywhere. */
function MemberSecurity({ id }: { id: string }) {
  const r = useApi<SecInfo>(`/admin/users/${encodeURIComponent(id)}/security`); const { run, busy } = useAct(); const s = r.data; const [all, setAll] = useState(false); const some = all ? 50 : 8;
  return <>
    <h6 className="dsec">Login & security</h6>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !s ? <p className="loading">Loading…</p> : <>
      <div className="kv"><span>Two-factor</span><span>{s.twoFactor ? <Pill tone="mint">on</Pill> : <Pill tone="gray">off</Pill>}</span>
        <span>Devices</span><span>{s.sessions.length ? s.sessions.map(x => <div key={x.id}>{x.device} <small className="muted">· {ago(x.lastSeen)}{x.ip ? ' · ' + x.ip : ''}</small> <button className="linkbtn" disabled={busy} aria-label={`Sign out ${x.device}`} onClick={async () => { const reason = (await ask(`Sign out ${x.device}? Why (5 characters or more; kept in the history)`) ?? '').trim(); if (reason.length >= 5) run(() => api(`/admin/users/${encodeURIComponent(id)}/sessions/${encodeURIComponent(x.id)}/end`, { method: 'POST', body: { reason } }), 'This device is signed out', r.reload); }}>Sign out</button></div>) : '—'}</span>
        <span>Recent events</span><span>{s.events.length ? s.events.slice(0, some).map((e, i) => <div key={i}><b>{e.kind.replace(/_/g, ' ')}</b> <small className="muted">{e.detail} · {ago(e.at)}</small></div>) : '—'}</span>
        <span>Sign-ins</span><span>{s.history?.length ? s.history.slice(0, some).map(x => <div key={x.id}>{when(x.createdAt)} <small className="muted">· {x.device || 'unknown device'}{x.ip ? ' · ' + x.ip : ''} · {x.endedAt ? `ended ${ago(x.endedAt)}` : 'still open'}</small></div>) : '—'}</span>
        <span>Failed tries, 30 days</span><b>{s.failed30 ?? 0}</b><span>Days used, of 30</span><b>{s.activeDays30 ?? 0}</b></div>
      {Math.max(s.events.length, s.history?.length ?? 0) > 8 ? <button className="linkbtn" onClick={() => setAll(x => !x)}>{all ? 'Show fewer' : 'Show all'}</button> : null}
      <div className="row mt">
        <button className="btn sm danger" disabled={busy || !s.sessions.length} onClick={() => run(() => api(`/admin/users/${encodeURIComponent(id)}/sessions/revoke`, { method: 'POST' }), 'Signed out of every device', r.reload)}>Sign out everywhere</button>
        <button className="btn sm ghost" disabled={busy} onClick={async () => { const reason = await ask('Warning shown to the member (5–300 chars, kept in the history)') ?? ''; if (reason.trim().length >= 5) run(() => api(`/admin/users/${encodeURIComponent(id)}/warn`, { method: 'POST', body: { reason: reason.trim() } }), 'Warning sent', r.reload); }}>Send warning</button>
        {s.twoFactor && <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/users/${encodeURIComponent(id)}/2fa-reset`, { method: 'POST' }), 'Two-factor reset — member signed out', r.reload)}>Reset two-factor</button>}
      </div>
      <p className="note">Reset two-factor only after confirming identity (e.g. reply from the account email). It signs the member out everywhere.</p>
    </>}
  </>;
}
type ModeInfo = { mode: 'general' | 'professional' | 'organisation'; platform: string | null; context: string; changedAt: number | null };
const MODE_LABEL: Record<string, string> = { general: 'General', professional: 'Professional', organisation: 'Organisation' };
/** #152 account mode (security perm): staff can only move an account DOWN, with a reason the member is told. */
function MemberAccountMode({ id }: { id: string }) {
  const r = useApi<ModeInfo>(`/admin/users/${encodeURIComponent(id)}/account-mode`); const { run, busy } = useAct(); const s = r.data;
  const lower = s ? (['general', 'professional'] as const).filter(m => ['general', 'professional', 'organisation'].indexOf(m) < ['general', 'professional', 'organisation'].indexOf(s.mode)) : [];
  const down = async (mode: string) => { const reason = await ask(`Move to ${MODE_LABEL[mode]}? The member is notified with this reason (at least 5 characters).`);
    if (reason && reason.trim().length >= 5) run(() => api(`/admin/users/${encodeURIComponent(id)}/account-mode`, { method: 'POST', body: { mode, reason: reason.trim() } }), `Moved to ${MODE_LABEL[mode]}`, r.reload); };
  if (r.error?.startsWith('Requires permission')) return null;  // only security staff see this section
  return <>
    <h6 className="dsec">Account mode</h6>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !s ? <p className="loading">Loading…</p> : <>
      <div className="kv"><span>Mode</span><span><Pill tone={s.mode === 'general' ? 'gray' : 'violet'}>{MODE_LABEL[s.mode]}</Pill></span>
        <span>Platform</span><span>{s.platform ?? 'not chosen'}</span><span>Using as</span><span>{s.context}</span>
        <span>Changed</span><span>{s.changedAt ? ago(s.changedAt) : '—'}</span></div>
      {lower.length > 0 && <div className="row mt">{lower.map(m => <button key={m} className="btn sm danger" disabled={busy} onClick={() => down(m)}>Move to {MODE_LABEL[m]}</button>)}</div>}
      <p className="note">Staff can only lower an account (e.g. misuse of professional tools); upgrades are the member's own choice.</p>
    </>}
  </>;
}
/** One person's billing inside their own panel. It loads only when asked for, because every look is kept in the history. */
function MemberBilling({ id }: { id: string }) {
  const [open, setOpen] = useState(false); const toast = useContext(ToastCtx);
  const fin = (useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? []).includes('finance.read');
  if (!fin) return null;
  return <><h6 className="dsec">Billing</h6>{open ? <Bills id={id} say={toast} /> : <div><button className="btn sm ghost" onClick={() => setOpen(true)}>Show orders, plans and refunds</button><p className="note">Opening this is kept in the history.</p></div>}</>;
}
type Part360 = Record<string, unknown> & { hidden?: boolean };
/** S20: what this person does across LoopVib. A part without the staff member's right says so, with no number. */
function Member360({ id }: { id: string }) {
  const r = useApi<Record<'money' | 'shop' | 'delivery' | 'safety', Part360>>('/admin/users/' + encodeURIComponent(id) + '/360');
  if (!r.data) return null;
  const name = { money: 'Money', shop: 'Shop', delivery: 'Delivery', safety: 'Safety' } as const;
  const words: Record<string, string> = { payments: 'Payments made', paid: 'Money paid', payouts: 'Payouts', paidOut: 'Money paid out', orders: 'Orders', stores: 'Works at stores', jobs: 'Delivery jobs', delivered: 'Delivered', reportsMade: 'Reports they made', reportsAbout: 'Reports about them and what they posted', reportsOpen: 'Of these, still open' };
  const show = (f: string, v: unknown) => f === 'paid' || f === 'paidOut' ? paise(Number(v)) : Array.isArray(v) ? (v.length ? v.map(x => Object.values(x as object).join(' ')).join(', ') : 'None') : typeof v === 'number' ? n0(v) : String(v);      // the server counts money in paise
  return <>{(Object.keys(name) as (keyof typeof name)[]).map(k => <div key={k}><h6 className="dsec">{name[k]}</h6>
    {r.data![k].hidden ? <p className="note">Your role does not show this part.</p> : <div className="kv">{Object.entries(r.data![k]).flatMap(([f, v]) => [<span key={f + ":k"}>{words[f] ?? f}</span>, <b key={f + ":v"}>{show(f, v)}</b>])}</div>}</div>)}</>;
}
/** Link to the one page of a person from any admin place: it opens over the current page. */
export const Who = ({ id, children }: { id?: string | null; children: import('react').ReactNode }) => id ? <a className="who-link" href={personHref(id)}>{children}</a> : <>{children}</>;
export const personHref = (id: string) => { const [p, qs = ''] = location.hash.split('?'); const u = new URLSearchParams(qs); u.set('person', id); return `${p || '#/dashboard'}?${u}`; };

/** Role, plan, sign-in and Suspend, in the person's own page. The list shows only what tells people apart (owner's list, 26 Dec). */
function MemberAccount({ m, row, changed }: { m: Member; row?: ApiUser; changed: () => void }) {
  const { run, busy } = useAct(); const me = getUser(); const may = useMay(); const u = { ...row, ...m }; const phones = (row?.phones ?? []).map(x => x === 'ios' ? 'iPhone' : x === 'android' ? 'Android' : x).join(', ');
  const shownTag = m.tag ?? '';
  const patch = (body: Partial<ApiUser>, msg: string) => run(() => api(`/admin/users/${m.id}?was=${shownTag}`, { method: 'PATCH', body }).catch(e => { changed(); throw e; }), msg, changed);      // UX 56: refused when someone else changed the account meanwhile; the page loads again
  /** UX 48: before a role changes, what the person gains and loses (staff who may see the role table). */
  const changeRole = async (role: string) => {
    let line = ''; if (may('roles.read')) try { const p = await api<CanDo>(`/admin/staff/${encodeURIComponent(m.id)}/can-do?role=${encodeURIComponent(role)}`); if (p.ifRole) line = '\n' + roleChangeLines(p.ifRole.gain, p.ifRole.lose, p.areas); } catch { /* no preview: the question still comes */ }
    if (await sure(`Change ${m.handle} from ${cap(m.role.replace(/_/g, ' '))} to ${cap(role.replace(/_/g, ' '))}?${line}`)) void patch({ role }, `${m.handle} → ${cap(role)}`);
  };
  const suspend = async () => { if (await sure(m.suspended ? `Restore ${m.name}? They can sign in and use the app again.` : `Suspend ${m.name}? They can't use the app until you restore the account.`)) void patch({ suspended: !m.suspended }, `${m.handle} ${m.suspended ? 'restored' : 'suspended'}`); };
  return <><h6 className="dsec">Account</h6>
    <div className="kv"><span>Role</span><span><select aria-label="Role" value={m.role} disabled={busy || m.id === me?.id} onChange={e => void changeRole(e.target.value)}>{ROLES.filter(x => x !== 'Analyst').map(x => <option key={x} value={x.toLowerCase()}>{x}</option>)}<optgroup label="Staff (owner only)">{STAFF.filter(x => x !== 'owner' && x !== 'admin').map(x => <option key={x} value={x} disabled={x === 'custom'}>{cap(x.replace('_', ' '))}</option>)}</optgroup></select></span>
      <span>Two-step sign-in</span><span>{u.twoFactor ? 'On' : 'Off'}</span>
      {row ? <><span>Kind</span><span>{cap(row.kind ?? 'personal')}</span><span>Plan</span><span>{row.plan ?? 'Free'}</span><span>Phone</span><span>{phones || 'Not known'}{row.phoneChecked ? ', number checked' : ''}</span><span>Last sign-in</span><span>{row.lastSignInAt ? ago(row.lastSignInAt) : 'Not known'}</span></> : null}</div>
    {m.id === me?.id ? <p className="note">This is your own account.</p> : <div className="row mt"><button disabled={busy} className={'btn sm ' + (m.suspended ? 'ghost' : 'danger')} onClick={() => void suspend()}>{m.suspended ? 'Restore' : 'Suspend'}</button>
      <a className="btn sm ghost" href={`#/accountlife?who=${encodeURIComponent(m.id)}`}>Limit some features</a>{may('trust_docs.read') ? <a className="btn sm ghost" href="#/trustdesk">Badge requests</a> : null}</div>}</>;
}
function MemberDrawer({ id, close, row, changed }: { id: string; close: () => void; row?: ApiUser; changed?: () => void }) {
  const r = useApi<Member>('/admin/users/' + encodeURIComponent(id));
  const m = r.data;
  return <Dialog backClassName="drawer-wrap" className="drawer" label="Member details" onClose={close}>
    <header className="drawer-h"><b>Member</b><button className="iconbtn sm" aria-label="Close" onClick={close}><Icon name="x" size={14} /></button></header>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !m ? <p className="loading">Loading…</p> : <>
      <div className="mhead"><MemberAvatar src={m.avatarSocial ?? m.avatarChat} name={m.name} hue={m.hue} /><div><h3>{m.name}</h3><small>{m.handle} · {m.email}{m.emailVerified ? ' (verified)' : ''}{m.phone ? ` · ${m.phone}${m.phoneVerified ? ' (verified)' : ' (unverified)'}` : ' · no phone'}</small>
        <div className="row mt">{m.suspended ? <Pill tone="red">suspended</Pill> : <Pill tone="mint">active</Pill>}<Pill tone="gray">{m.role}</Pill>{m.verified && <Pill tone="violet">verified</Pill>}</div></div></div>
      <div className="mstats">{Object.entries(m.counts).map(([k, v]) => <div key={k}><strong>{v}</strong><span>{k}</span></div>)}</div>
      <MemberAccount m={m} row={row} changed={() => { r.reload(); changed?.(); }} />
      <Member360 id={id} />
      <h6 className="dsec">Presence</h6>
      <div className="kv"><span>Last seen</span><b>{m.lastSeenAt ? <>{ago(m.lastSeenAt)} <small className="muted">{when(m.lastSeenAt)}</small></> : 'never'}</b>
        <span>Visibility</span><span>{m.lastSeenVisible ? 'Shown to friends' : <><Pill tone="amber">hidden from members</Pill> <small>Staff always see it.</small></>}</span></div>
      <h6 className="dsec">Avatars</h6>
      <div className="avs"><div><MemberAvatar src={m.avatarSocial} name={m.name} hue={m.hue} size={48} /><small>Glow (social)</small></div><div><MemberAvatar src={m.avatarChat} name={m.name} hue={m.hue} size={48} /><small>Hush (chat)</small></div>
        <p className="note">{!m.avatarSocial && !m.avatarChat ? 'No avatar uploaded — the app shows initials.' : 'Each module falls back to the other avatar.'}</p></div>
      <h6 className="dsec">Profile</h6>
      <div className="kv"><span>Pronouns</span><span>{m.pronouns || '—'}</span><span>Place</span><span>{[m.city, m.state, m.country].filter(Boolean).join(' · ') || '—'}</span>
        <span>Language</span><span>{m.lang ?? '—'}</span><span>Glow bio</span><span>{m.bio || '—'}</span><span>Hush bio</span><span>{m.chatBio || '—'}</span>
        <span>Mood Drop</span><span>{m.moodDrop ? <>{m.moodDrop.text || 'mood'} <small className="muted">#{m.moodDrop.moji} · {ago(m.moodDrop.at)}</small></> : '—'}</span>
        <span>Links</span><span>{m.links.length ? m.links.map(l => <a key={l} className="link" href={l} target="_blank" rel="noreferrer">{l}</a>) : '—'}</span>
        <span>Joined</span><span>{when(m.createdAt)}</span><span>User id</span><code>{m.id}</code></div>
      <MemberSecurity id={m.id} />
      <MemberAccountMode id={m.id} />
      <MemberFamily id={m.id} />
      <MemberSafety id={m.id} />
      <MemberBilling key={m.id} id={m.id} />
    </>}
  </Dialog>;
}

/* ===================== Live & reach ===================== */
const LIVE_PAGES: [string, string, string][] = [
  ['realtime', 'Live connections', 'WebSocket connections, online users, events per minute, redis'],
  ['render', 'Video processing queue', 'FFmpeg video renders: trim/speed, faststart, poster frames; retry failed jobs'],
  ['calls', 'Call log', 'Voice and video calls: ringing, answered, missed, rejected'],
  ['push', 'Push notifications', 'Push tokens, Expo sends, failures, test push'],
  ['e2ee', 'Chat encryption', 'End-to-end encryption: device keys, encrypted chats'],
];
type RealtimeStats = { connections: number; users: number; eventsLastMinute: number; eventsPerMinute: { minute: number | string; count: number }[]; byType: Record<string, number>; redis: boolean; note?: string };
type CallParty = { id: string; handle: string; name: string } | null;
type CallRow = { id: string; caller: CallParty; callee: CallParty; media: string; status: string; startedAt: number; answeredAt: number | null; endedAt: number | null };
type PushStats = { tokens: { total: number; byPlatform: Record<string, number>; byProvider: Record<string, number> }; last24h: { sent: number; failed: number; skipped: number }; recent: { id: string; userId: string; handle: string | null; kind: string; ok: boolean; status: string; error: string | null; at: number }[] };
type E2eeStats = { usersWithKeys: number; devices: number; e2eeConvs: number; encryptedMessages: number; note?: string };
const n0 = (x: number | undefined | null) => (x ?? 0).toLocaleString('en-IN');

function MinuteBars({ pts }: { pts: { minute: number | string; count: number }[] }) {
  const W = 640, H = 140, pad = 20; const max = Math.max(1, ...pts.map(p => p.count)); const bw = (W - pad * 2) / Math.max(1, pts.length);
  if (!pts.length) return <p className="empty">No events in the last hour.</p>;
  return <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label="Realtime events per minute, last 60 minutes">
    <line x1={pad} x2={W - pad} y1={H - pad} y2={H - pad} stroke="#E7E3F3" />
    {pts.map((p, i) => { const h = (p.count / max) * (H - pad * 2); return <rect key={i} x={pad + i * bw + 1} y={H - pad - h} width={Math.max(1, bw - 2)} height={h} rx="2" fill="#5B4CF5"><title>{`${typeof p.minute === 'number' ? new Date(p.minute).toISOString().slice(11, 16) + ' UTC' : p.minute}: ${p.count}`}</title></rect>; })}
    <text x={pad} y={H - 4} className="ax">−60 min</text><text x={W - pad} y={H - 4} textAnchor="end" className="ax">now</text>
  </svg>;
}

function RealtimePage() {
  const r = useApi<RealtimeStats>('/admin/realtime');
  useEffect(() => { const t = setInterval(r.reload, 10000); return () => clearInterval(t); }, [r.reload]);
  return <Gate rs={[r]}>{() => { const d = r.data!; const types = Object.entries(d.byType ?? {}).sort((a, b) => b[1] - a[1]); const tmax = Math.max(1, ...types.map(t => t[1]));
    return <>
      <div className="kpis">
        <Kpi label="Open sockets" value={n0(d.connections)} sub="WebSocket /ws" />
        <Kpi label="Online users" value={n0(d.users)} sub="with ≥1 socket" />
        <Kpi label="Events · last minute" value={n0(d.eventsLastMinute)} />
        <Kpi label="Fan-out" value={d.redis ? 'Redis' : 'Single node'} sub={d.redis ? 'pub/sub across workers' : 'in-process only'} tone={d.redis ? 'good' : ''} />
      </div>
      <div className="grid g2-1">
        <Card title="Events per minute" extra={<div className="row"><Fresh r={r} /></div>}><MinuteBars pts={d.eventsPerMinute ?? []} /><p className="note">Auto-refreshes every 10 s.</p></Card>
        <Card title="By event type" extra={<Fresh r={r} />}>{types.length ? types.map(([k, v]) => <div key={k} className="frow"><code className="grow">{k}</code><div style={{ width: 120 }}><Bar v={v} max={tmax} /></div><b>{n0(v)}</b></div>) : <p className="empty">No events yet.</p>}</Card>
      </div>
      {d.note && <p className="note">{d.note}</p>}
    </>; }}</Gate>;
}

/* ===================== Money ops: reconciliation (refunds: pages/Refunds.tsx) ===================== */
type ReconIssue = { kind: string; severity: string; orderId: string | null; detail: string };
type ReconRun = { id: string; kind: string; by: string; at: number; summary: Record<string, any>; issueCount?: number; issues?: ReconIssue[] };
const RECON_WORDS: Record<string, string> = { orders: 'Orders checked', paidOrders: 'Paid orders', gross: 'Paid in total', fees: 'Fees', refunded: 'Given back', net: 'After refunds', pendingRefunds: 'Refunds waiting', issues: 'Issues', errors: 'Serious issues', rows: 'Rows in the file', matched: 'Rows that fit' };
function ReconPage() {
  const runs = useApi<ReconRun[]>('/admin/money/reconcile/runs'); const { run, busy } = useAct();
  const [open, setOpen] = useState<ReconRun | null>(null);
  const [provider, setProvider] = useState<'razorpay' | 'cashfree' | 'phonepe' | 'paytm' | 'payu'>('razorpay'); const [csv, setCsv] = useState('');
  const ledger = () => run(() => api<ReconRun>('/admin/money/reconcile', { method: 'POST' }), 'Ledger check finished', x => { setOpen(x); runs.reload(); });
  const settle = () => {
    const { rows, left } = settlementRows(csv); const not = left.length ? ` Not read: ${left.length} ${left.length === 1 ? 'line' : 'lines'} (${left.slice(0, 5).map(x => x.line).join(', ')}${left.length > 5 ? ', …' : ''}).` : '';
    if (!rows.length) return tell('No row could be read. Write one order in each line: the number of the order, a comma, the amount without commas (1499 or 1499.50).');
    run(() => api<ReconRun>('/admin/money/reconcile/settlement', { method: 'POST', body: { provider, rows } }), `Compared ${rows.length} settlement rows.${not}`, x => { setOpen(x); runs.reload(); if (not) tell(`Some lines were left out: write the amount without commas.${not}`); });
  };
  const sevTone: Record<string, string> = { error: 'bad', warn: 'amber', info: 'gray' };
  return <>
    <ReconDaily ran={runs.reload} />
    <div className="grid g2">
      <Card title="Check our own records"><p className="note">Checks every order: stale unpaid, fees, missing subscriptions, over-refunds, status mismatches. Money totals count real (not test) orders only.</p>
        <button className="btn prism" disabled={busy} onClick={ledger}>Run the check</button></Card>
      <Card title="Compare the provider's settlement file"><div className="row"><select aria-label="Provider" value={provider} onChange={e => setProvider(e.target.value as any)}><option value="razorpay">Razorpay</option><option value="cashfree">Cashfree</option><option value="phonepe">PhonePe</option><option value="paytm">Paytm</option><option value="payu">PayU</option></select></div>
        <textarea className="wide" aria-label="Settlement rows" rows={5} placeholder={'One row per order: orderId, amount in ₹\nord_abc123, 499\nord_def456, 99.50'} value={csv} onChange={e => setCsv(e.target.value)} />
        <button className="btn prism" disabled={busy || !csv.trim()} onClick={settle}>Compare with our records</button></Card>
    </div>
    {open && <Card title={`${open.kind === 'ledger' ? 'Ledger check' : 'Settlement compare'} · ${when(open.at)}`} extra={<button className="btn sm ghost" onClick={() => setOpen(null)}>Close</button>}>
      <div className="kpis">{Object.entries(open.summary).filter(([, v]) => typeof v === 'number').map(([k, v]) => <Kpi key={k} label={RECON_WORDS[k] ?? k} value={['gross', 'fees', 'refunded', 'net'].includes(k) ? paise(v as number) : n0(v as number)} />)}</div>
      {open.summary.note ? <p className="note">{String(open.summary.note)}</p> : null}
      {(open.issues ?? []).length ? <table><thead><tr><th>Severity</th><th>Issue</th><th>Order</th><th>Detail</th></tr></thead><tbody>{open.issues!.map((i, n) => <tr key={n}><td><Pill tone={sevTone[i.severity] ?? 'gray'}>{i.severity}</Pill></td><td><code>{i.kind}</code></td><td className="mono">{i.orderId ?? '—'}</td><td>{i.detail}</td></tr>)}</tbody></table>
        : <p className="empty">No issues — the books balance.</p>}
    </Card>}
    <Gate rs={[runs]}>{() => <Card title="Past runs">{runs.data!.length ? <table><thead><tr><th>When</th><th>Kind</th><th>By</th><th className="num">Issues</th><th /></tr></thead><tbody>
      {runs.data!.map(x => <tr key={x.id}><td className="muted">{when(x.at)}</td><td>{codeWord(x.kind)}</td><td>{x.by}</td><td className="num">{n0(x.issueCount)}</td>
        <td className="r"><button className="btn sm ghost" onClick={() => api<ReconRun>(`/admin/money/reconcile/runs/${x.id}`).then(setOpen)}>Open</button></td></tr>)}</tbody></table> : <p className="empty">No runs yet.</p>}</Card>}</Gate>
  </>;
}

/* ===================== Pulse Analytics ===================== */
function AnalyticsPage() {
  const [days, setDays] = useState(30); const [unit, setUnit] = useState<'week' | 'day'>('week');
  const act = useApi<{ today: string; dau: number; wau: number; mau: number; stickiness: number; series: { day: string; dau: number }[]; note: string }>(`/admin/analytics/active?days=${days}`);
  const ret = useApi<{ unit: string; cohorts: { cohort: string; size: number; periods: (number | null)[] }[] }>(`/admin/analytics/retention?unit=${unit}&cohorts=8`);
  const fun = useApi<{ days: number; steps: { step: string; users: number; pct: number }[] }>(`/admin/analytics/funnel?days=${days}`);
  const heat = (v: number | null) => v == null ? 'transparent' : `rgba(91,76,245,${Math.min(0.9, 0.08 + v / 110)})`;
  return <>
    <div className="row" style={{ marginBottom: 12 }}><span className="muted">Window</span>{[7, 30, 90].map(d => <button key={d} className={'btn sm ' + (days === d ? 'ink' : 'ghost')} onClick={() => setDays(d)}>{d} days</button>)}</div>
    <Gate rs={[act]}>{() => { const a = act.data!; const max = Math.max(1, ...a.series.map(x => x.dau)); const every = Math.max(1, Math.ceil(a.series.length / 10)); return <>
      <div className="kpis"><Kpi label="DAU" value={n0(a.dau)} sub={a.today} /><Kpi label="WAU" value={n0(a.wau)} /><Kpi label="MAU" value={n0(a.mau)} /><Kpi label="Stickiness" value={`${Math.round(a.stickiness * 100)}%`} sub="DAU ÷ MAU" tone={a.stickiness >= 0.2 ? 'good' : ''} /></div>
      <Card title="Daily active accounts" extra={<Fresh r={act} />}><div className="vbars" style={{ gap: a.series.length > 14 ? 3 : 10 }}>{a.series.map((x, i) => <div key={x.day} title={`${x.day}: ${x.dau} active`} style={{ minWidth: 0 }}><span className="num">{x.dau || ''}</span><i style={{ height: Math.max(2, (x.dau / max) * 140) }} /><small>{i % every === 0 || i === a.series.length - 1 ? x.day.slice(5) : ''}</small></div>)}</div><p className="note">{a.note}</p></Card>
    </>; }}</Gate>
    <div className="grid g2">
      <Gate rs={[ret]}>{() => <Card title="Retention cohorts" extra={<div className="row"><Fresh r={ret} /><select aria-label="Unit" value={unit} onChange={e => setUnit(e.target.value as any)}><option value="week">Weekly</option><option value="day">Daily</option></select></div>}>
        <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Cohort</th><th className="num">Size</th>{ret.data!.cohorts[0]?.periods.map((_, i) => <th key={i} className="num">{unit === 'week' ? 'W' : 'D'}{i}</th>)}</tr></thead><tbody>
          {ret.data!.cohorts.map(c => <tr key={c.cohort}><td className="mono">{c.cohort}</td><td className="num">{c.size}</td>{Array.from({ length: ret.data!.cohorts[0]?.periods.length ?? 0 }, (_, i) => c.periods[i]).map((v, i) => <td key={i} className="num" style={{ background: heat(v ?? null), color: v != null && v > 55 ? '#fff' : undefined }}>{v == null ? '' : `${v}%`}</td>)}</tr>)}
        </tbody></table></div></Card>}</Gate>
      <Gate rs={[fun]}>{() => { const st = fun.data!.steps; const top = Math.max(1, st[0]?.users ?? 1); const label: Record<string, string> = { new: 'New accounts', returned: 'Came back another day', posted: 'Posted a Drop', messaged: 'Sent a Hush message' };
        return <Card title={`Activation funnel · ${fun.data!.days} days`} extra={<Fresh r={fun} />}>{st.map(x => <div key={x.step} className="frow"><span className="grow">{label[x.step] ?? x.step}</span><div style={{ width: 160 }}><Bar v={x.users} max={top} /></div><b>{n0(x.users)}</b><small className="muted"> {x.pct}%</small></div>)}</Card>; }}</Gate>
    </div>
    <ModuleStats days={days} />
  </>;
}

/* ===================== Sticker Watch (Blink sticker moderation) ===================== */
type AdminSticker = { id: string; kind: string; config: Record<string, any>; status: 'active' | 'hidden' | 'removed'; moderatedBy: string | null; moderatedAt: number | null; note: string | null; at: number;
  responses: number; reports: number; blink: { id: string; text: string; at: number; expiresAt: number | null; close: boolean } | null; author: { id: string; handle: string; name: string } | null };
type StickerResp = { userId: string; handle: string; value: Record<string, any>; at: number };
const STICKER_KINDS = ['', 'poll', 'quiz', 'slider', 'question', 'countdown', 'link', 'mention', 'music'];
const stickerSummary = (s: AdminSticker) => { const c = s.config ?? {};
  if (s.kind === 'quiz') return `${c.prompt || 'Quiz'} — ${(c.options ?? []).map((o: string, i: number) => (i === c.correct ? `${o} (correct)` : o)).join(' / ')}`;
  if (s.kind === 'poll') return `${c.prompt || 'Poll'} — ${(c.options ?? []).join(' / ')}`;
  if (s.kind === 'slider') return `${c.emoji ?? ''} ${c.prompt || 'Slider'}`;
  if (s.kind === 'link') return `${c.label || 'Link'} → ${c.url ?? ''}`;
  if (s.kind === 'countdown') return `${c.prompt || 'Countdown'}${c.endsAt ? ' · ends ' + when(c.endsAt) : ''}`;
  return String(c.prompt ?? c.question ?? c.label ?? c.emoji ?? JSON.stringify(c)).slice(0, 140); };
const respText = (v: Record<string, any>) => v.text ?? (v.option != null ? `option ${v.option}` : v.value != null ? `value ${v.value}` : v.remind ? 'set a reminder' : v.tap ? 'tapped' : JSON.stringify(v));
function StickersPage() {
  const [kind, setKind] = useState(''); const [status, setStatus] = useState('active'); const [reported, setReported] = useState(true); const [page, setPage] = useState(0);
  const qs = new URLSearchParams({ limit: '50', offset: String(page * 50) }); if (kind) qs.set('kind', kind); if (status) qs.set('status', status); if (reported) qs.set('reported', 'true');
  const r = useApi<{ items: AdminSticker[]; total: number; limit: number; offset: number }>('/admin/stickers?' + qs);
  const { run, busy } = useAct(); const [notes, setNotes] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<string | null>(null); const [resp, setResp] = useState<StickerResp[] | null>(null);
  const act = (id: string, a: 'hide' | 'remove' | 'restore') => run(() => { const body = { note: notes[id] || undefined }; return a === 'hide' ? api(`/admin/stickers/${id}/hide`, { method: 'POST', body }) : a === 'remove' ? api(`/admin/stickers/${id}/remove`, { method: 'POST', body }) : api(`/admin/stickers/${id}/restore`, { method: 'POST', body }); },
    { hide: 'Sticker hidden', remove: 'Sticker removed', restore: 'Sticker restored' }[a], r.reload);
  const showResp = (id: string) => { if (open === id) { setOpen(null); return; } setOpen(id); setResp(null); api<StickerResp[]>(`/admin/stickers/${id}/responses`).then(setResp).catch(() => setResp([])); };
  return <Gate rs={[r]}>{() => { const d = r.data!; return <Card title={`${n0(d.total)} stickers`} extra={<div className="row">
      <select aria-label="Kind" value={kind} onChange={e => { setKind(e.target.value); setPage(0); }}>{STICKER_KINDS.map(k => <option key={k} value={k}>{k ? codeWord(k) : 'All kinds'}</option>)}</select>
      <select aria-label="Status" value={status} onChange={e => { setStatus(e.target.value); setPage(0); }}>{['active', 'hidden', 'removed', ''].map(k => <option key={k} value={k}>{k ? codeWord(k) : 'Any status'}</option>)}</select>
      <label className="row"><input type="checkbox" checked={reported} onChange={e => { setReported(e.target.checked); setPage(0); }} /> Reported only</label><Fresh r={r} /></div>}>
    {d.items.length ? <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Sticker</th><th>Blink</th><th>Author</th><th className="num">Answers</th><th className="num">Reports</th><th>Status</th><th /></tr></thead><tbody>
      {d.items.map(s => <Fragment key={s.id}><tr>
        <td><Pill tone="gray">{s.kind}</Pill> <span>{stickerSummary(s)}</span><br /><small className="muted mono">{s.id} · {when(s.at)}</small></td>
        <td>{s.blink ? <><span>{s.blink.text}</span>{s.blink.close && <Pill tone="amber">close</Pill>}<br /><small className="muted">{s.blink.expiresAt && s.blink.expiresAt < Date.now() ? 'expired' : 'live'}</small></> : <span className="muted">deleted</span>}</td>
        <td>{s.author ? <><b>{s.author.name}</b><br /><small className="muted">{s.author.handle}</small></> : '—'}</td>
        <td className="num"><button className="btn sm ghost" onClick={() => showResp(s.id)}>{n0(s.responses)}</button></td>
        <td className="num">{s.reports ? <Pill tone={s.reports >= 3 ? 'bad' : 'amber'}>{s.reports}</Pill> : '0'}</td>
        <td><St v={s.status} />{s.moderatedBy && <><br /><small className="muted">{s.moderatedBy}{s.note ? ` — ${s.note}` : ''}</small></>}</td>
        <td className="r"><div className="row end"><input aria-label="Note (optional)" placeholder="Note (optional)" value={notes[s.id] ?? ''} onChange={e => setNotes({ ...notes, [s.id]: e.target.value })} />
          {s.status === 'active' && <><button className="btn sm ghost" disabled={busy} onClick={() => act(s.id, 'hide')}>Hide</button><button className="btn sm danger" disabled={busy} onClick={() => act(s.id, 'remove')}>Remove</button></>}
          {s.status !== 'active' && <button className="btn sm prism" disabled={busy} onClick={() => act(s.id, 'restore')}>Restore</button>}</div></td></tr>
        {open === s.id && <tr><td colSpan={7}>{resp == null ? <span className="muted">Loading answers…</span> : resp.length ? <div>{resp.map((x, i) => <div key={i} className="frow"><b>{x.handle}</b><span className="grow">{respText(x.value)}</span><small className="muted">{when(x.at)}</small></div>)}</div> : <span className="muted">No answers.</span>}</td></tr>}
      </Fragment>)}</tbody></table></div> : <p className="empty">No stickers match these filters.</p>}
    {d.total > 50 && <div className="row end mt"><button className="btn sm ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button><span className="muted">{page * 50 + 1}–{Math.min(d.total, (page + 1) * 50)} of {n0(d.total)}</span><button className="btn sm ghost" disabled={(page + 1) * 50 >= d.total} onClick={() => setPage(page + 1)}>Next</button></div>}
  </Card>; }}</Gate>;
}

/* ===================== Copyright Desk ===================== */
type CopyNotice = { id: string; postId: string; status: string; work: string; at: number; decidedAt: number | null; decisionNote: string; counterStatement: string | null; counteredAt: number | null;
  claimantName: string; claimantEmail: string; signature: string; filedBy: string; authorId: string; decidedBy: string | null; counterSignature: string | null; authorStrikes: number };
function CopyrightPage() {
  const first = useUrgentFirst('copyright');
  const [status, setStatus] = useState('open'); const r = useApi<CopyNotice[]>('/admin/copyright' + (status ? `?status=${status}` : ''));
  const { run, busy } = useAct(); const [notes, setNotes] = useState<Record<string, string>>({});
  const decide = (id: string, action: 'takedown' | 'reject' | 'restore') => run(() => api(`/admin/copyright/${id}/decide`, { method: 'POST', body: { action, note: notes[id] ?? '' } }),
    { takedown: 'Post taken down — author notified', reject: 'Notice rejected', restore: 'Post restored — author notified' }[action], r.reload);
  return <Gate rs={[r]}>{() => <Card title={`${r.data!.length} notices`} extra={<div className="row"><select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['open', 'taken_down', 'countered', 'rejected', 'restored', ''].map(x => <option key={x} value={x}>{x ? x.replace('_', ' ') : 'All'}</option>)}</select><Fresh r={r} /></div>}>
    {r.data!.length ? first(r.data!, n => ['open', 'countered'].includes(n.status) && n.id).map(n => <div key={n.id} className="frow" style={{ alignItems: 'flex-start', flexDirection: 'column', gap: 6, borderBottom: '1px solid var(--line)', paddingBottom: 12, marginBottom: 12 }}>
      <div className="row" style={{ flexWrap: 'wrap' }}><St v={n.status} /><code>{n.id}</code><span>post <code>{n.postId}</code></span><span className="muted">{when(n.at)}</span>{n.authorStrikes ? <Pill tone={n.authorStrikes >= 3 ? 'bad' : 'amber'}>{n.authorStrikes} strike{n.authorStrikes > 1 ? 's' : ''}</Pill> : null}</div>{['open', 'countered'].includes(n.status) ? <WorkLine q="copyright" id={n.id} at={n.status === 'countered' ? n.counteredAt ?? n.at : n.at} label={`the notice ${n.id}`} /> : null}
      <div><b>{n.claimantName}</b> <span className="muted">{n.claimantEmail} · signed “{n.signature}”</span></div>
      <div><small className="muted">Original work</small><br />{n.work}</div>
      {n.counterStatement && <div><small className="muted">Counter-notice ({n.counteredAt ? when(n.counteredAt) : ''}) · signed “{n.counterSignature}”</small><br />{n.counterStatement}</div>}
      {n.decidedBy && <div className="muted">Decided by {n.decidedBy}{n.decisionNote ? ` — ${n.decisionNote}` : ''}</div>}
      {['open', 'countered', 'taken_down'].includes(n.status) && <div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Decision note (sent to the author on restore)" className="grow" placeholder="Decision note (sent to the author on restore)" value={notes[n.id] ?? ''} onChange={e => setNotes({ ...notes, [n.id]: e.target.value })} />
        {n.status === 'open' && <><button className="btn sm danger" disabled={busy} onClick={() => decide(n.id, 'takedown')}>Take down</button><button className="btn sm ghost" disabled={busy} onClick={() => decide(n.id, 'reject')}>Reject</button></>}
        {n.status !== 'open' && <button className="btn sm prism" disabled={busy} onClick={() => decide(n.id, 'restore')}>Restore post</button>}</div>}
    </div>) : <p className="empty">No notices in this state.</p>}
  </Card>}</Gate>;
}

type RenderJob = { postId: string; src: string; status: string; attempts: number; at: number; error: string | null; out?: string; poster?: string; durationSec?: number | null };
function RenderPage() {
  const [status, setStatus] = useState('');
  const r = useApi<{ ffmpeg: boolean; counts: Record<string, number>; items: RenderJob[] }>('/admin/render' + (status ? `?status=${status}` : ''));
  const { run, busy } = useAct();
  useEffect(() => { const t = setInterval(r.reload, 10000); return () => clearInterval(t); }, [r.reload]);
  return <Gate rs={[r]}>{() => { const d = r.data!; const c = (k: string) => n0(d.counts[k] ?? 0);
    return <>
      {!d.ffmpeg && <div className="banner bad">The video tool is missing on the server, so edited videos are not prepared. People still see their edits while a video plays. Ask a developer to install it (ffmpeg).</div>}
      <div className="kpis">
        <Kpi label="Queued" value={c('queued')} sub={`${c('running')} running`} /><Kpi label="Rendered" value={c('done')} tone="good" />
        <Kpi label="Failed" value={c('failed')} tone={d.counts.failed ? 'bad' : ''} sub="after 3 attempts" /><Kpi label="Skipped" value={c('skipped')} sub="no video tool, or switched off" />
      </div>
      <Card title="Jobs" extra={<div className="row"><select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}>{['', 'queued', 'running', 'done', 'failed', 'skipped', 'dropped'].map(x => <option key={x} value={x}>{x ? codeWord(x) : 'All'}</option>)}</select><Fresh r={r} /></div>}>
        {d.items.length ? <table><thead><tr><th>Post</th><th>Status</th><th>Tries</th><th>Result</th><th>Updated</th><th /></tr></thead><tbody>
          {d.items.map(j => <tr key={j.postId}><td><code>{j.postId}</code></td><td><b>{codeWord(j.status)}</b></td><td>{j.attempts}</td>
            <td className="muted">{j.error ?? (j.out ? `${j.durationSec ? j.durationSec.toFixed(1) + ' s · ' : ''}${j.out}` : '—')}</td><td>{new Date(j.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td>
            <td className="r">{['failed', 'skipped', 'done'].includes(j.status) && <button disabled={busy} className="btn sm ghost" onClick={() => run(() => api(`/admin/render/${j.postId}/retry`, { method: 'POST' }), 'Queued again', r.reload)}>Retry</button>}</td></tr>)}
        </tbody></table> : <p className="empty">No render jobs yet — they appear when someone posts a video Drop.</p>}
      </Card>
    </>; }}</Gate>;
}

/* ===================== Finance Centre (Mission Control) ===================== */
type FinRow = { gross: number; fees: number; orders: number; refunded: number };
type FinOverview = { currency: string; generatedAt: number; notes: string[];
  revenue: { gross: number; net: number; platform: number; paidOrders: number; tax: number; pending: { count: number; amount: number }; byKind: Record<string, FinRow>; byProvider: Record<string, { gross: number; orders: number }>; byMonth: (FinRow & { month: string })[] };
  commissions: { fees: number; effectiveRate: number; byKind: Record<string, { fees: number; rate: number }> };
  refunds: { requested: { count: number; amount: number }; processing: { count: number; amount: number }; processed: { count: number; amount: number }; failed: { count: number; amount: number }; rate: number };
  settlements: { providers: Record<string, { runId: string; at: number; by: string; rows: number; matched: number; issues: number; errors: number } | null>; ledgerCheck: { runId: string; at: number; issues: number; errors: number } | null; staleDays: number | null };
  liabilities: { creators: number; earned: number; paidOut: number; pendingPayouts: number; owed: number; overpaidCreators: number; top: { creatorId: string; handle: string; name: string; earned: number; paidOut: number; pendingPayout: number; owed: number; overpaid: boolean }[] } };
const pct = (x: number) => `${(x * 100).toFixed(1)}%`;
const spaise = (n: number) => (n < 0 ? '−' + paise(-n) : paise(n));
function FinancePage() {
  const r = useApi<FinOverview>('/admin/finance/overview?months=6');
  // R26: income per stream from the books (journal revenue accounts), test mode left out; viewing is audited on the server
  const inc = useApi<{ total: number; streams: { key: string; label: string; total: number }[]; byMonth: ({ month: string; total: number } & Record<string, number | string>)[] }>('/admin/finance/income?months=6');
  return <Gate rs={[r]}>{() => { const d = r.data!; const mmax = Math.max(1, ...d.revenue.byMonth.map(m => m.gross)); const lc = d.settlements.ledgerCheck;
    return <>
      <MoneyPages />
      <Card title="Your own UPI ID and QR"><p className="small muted">Take payments straight to your company’s UPI ID, without a payment company.</p><a className="btn sm" href="#/myupi">Set my UPI ID and QR</a></Card>
      <Card title="Keys, test and Activate"><p className="small muted">Payments are set up and switched on in one place.</p><a className="btn sm" href="#/joinfees">Open payments</a></Card>
      <PayEvents />
      <FinanceRepeating />
      <FinanceStatements />
      <BrandFigures />
      <MoneyFiles />
      <ExpectedPayouts /><CompareState /><BankCheck />
      <Card title="Income by stream · last 6 months (from the books)" extra={<Fresh r={inc} />}>{inc.error ? <ApiErr msg={inc.error} retry={inc.reload} /> : !inc.data ? <p className="loading">Loading…</p>
        : !inc.data.total ? <p className="empty">No income booked yet. Each stream fills in from the journal once paid orders, ad spend or subscriptions are booked (test mode is left out).</p>
        : <table><thead><tr><th>Stream</th><th className="r">Income</th></tr></thead><tbody>{inc.data.streams.map(x => <tr key={x.key}><td>{x.label}</td><td className="r num">{paise(x.total)}</td></tr>)}
            <tr><td><b>Total</b></td><td className="r num"><b>{paise(inc.data.total)}</b></td></tr></tbody></table>}</Card>
      <div className="kpis">
        <Kpi label="Gross paid volume" value={paise(d.revenue.gross)} sub={`${n0(d.revenue.paidOrders)} live orders`} />
        <Kpi label="After refunds" value={paise(d.revenue.net)} sub="gross minus money paid back" />
        <Kpi label="GST in the books" value={paise(d.revenue.tax)} sub="owed to the government, not income" />
        <Kpi label="Started, not paid" value={paise(d.revenue.pending.amount)} sub={`${n0(d.revenue.pending.count)} in the last 7 days · not income`} />
        <Kpi label="Platform revenue" value={paise(d.revenue.platform)} sub="fees + platform plans" tone="good" />
        <Kpi label="Owed to creators" value={paise(d.liabilities.owed)} sub={`${n0(d.liabilities.creators)} creators · ${paise(d.liabilities.pendingPayouts)} in review`} tone={d.liabilities.overpaidCreators ? 'bad' : ''} />
        <Kpi label="Refunded" value={paise(d.refunds.processed.amount)} sub={`${pct(d.refunds.rate)} of volume · ${d.refunds.requested.count + d.refunds.processing.count} approved, not paid back yet`} tone={d.refunds.rate > 0.05 ? 'bad' : ''} />
      </div>
      <div className="grid g2-1">
        <Card title="Volume by month" extra={<button className="btn sm ghost" onClick={r.reload}>Refresh</button>}>
          <div className="vbars">{d.revenue.byMonth.map(m => <div key={m.month} title={`${m.month}: ${paise(m.gross)} · fees ${paise(m.fees)} · refunded ${paise(m.refunded)}`}><span className="num">{m.gross ? paise(m.gross) : ''}</span><i style={{ height: Math.max(2, (m.gross / mmax) * 140) }} /><small>{m.month.slice(2)}</small></div>)}</div>
        </Card>
        <Card title="Commission">
          <div className="frow"><span className="grow">Platform fees taken</span><b>{paise(d.commissions.fees)}</b></div>
          <div className="frow"><span className="grow">Effective rate</span><b>{pct(d.commissions.effectiveRate)}</b></div>
          {Object.entries(d.commissions.byKind).map(([k, v]) => <div key={k} className="frow"><span className="grow muted">{cap(k)}</span><span>{paise(v.fees)}</span><small className="muted"> {pct(v.rate)}</small></div>)}
        </Card>
      </div>
      <div className="grid g2">
        <Card title="Revenue by product">{Object.keys(d.revenue.byKind).length ? <table><thead><tr><th>Kind</th><th className="num">Orders</th><th className="num">Gross</th><th className="num">Fees</th><th className="num">Refunded</th></tr></thead><tbody>
          {Object.entries(d.revenue.byKind).map(([k, v]) => <tr key={k}><td>{cap(k)}</td><td className="num">{n0(v.orders)}</td><td className="num">{paise(v.gross)}</td><td className="num">{paise(v.fees)}</td><td className="num">{paise(v.refunded)}</td></tr>)}
        </tbody></table> : <p className="empty">No live paid orders yet.</p>}</Card>
        <Card title="Money the payment companies sent us" extra={<a className="btn sm ghost" href="#/recon">Reconcile →</a>}>
          {Object.keys(d.settlements.providers).length ? Object.entries(d.settlements.providers).map(([p, s]) => <div key={p} className="frow" style={{ alignItems: 'flex-start' }}>
            <div className="grow"><b>{cap(p)}</b><br /><small className="muted">{paise(d.revenue.byProvider[p]?.gross ?? 0)} volume{s ? ` · compared ${when(s.at)} · ${n0(s.matched)}/${n0(s.rows)} matched` : ''}</small></div>
            {s ? (s.errors ? <Pill tone="bad">{s.errors} errors</Pill> : <Pill tone="mint">clean</Pill>) : <Pill tone="amber">never compared</Pill>}</div>) : <p className="empty">No payments through a payment company yet.</p>}
          <div className="frow"><span className="grow">Check of our own records</span>{lc ? <><span className="muted">{when(lc.at)}</span>{lc.errors ? <Pill tone="bad">{lc.errors} errors</Pill> : <Pill tone="mint">{lc.issues} notes</Pill>}</> : <Pill tone="amber">never run</Pill>}</div>
          {d.settlements.staleDays != null && d.settlements.staleDays > 7 && <p className="note">Last ledger check was {d.settlements.staleDays} days ago — run one in Reconcile.</p>}
        </Card>
      </div>
      <Card title="Creator liabilities" extra={<a className="btn sm ghost" href="#/payouts">Payouts →</a>}>
        {d.liabilities.overpaidCreators > 0 && <div className="banner bad">{d.liabilities.overpaidCreators} creator(s) have been paid more than they earned from live orders — review before approving more payouts.</div>}
        {d.liabilities.top.length ? <table><thead><tr><th>Creator</th><th className="num">Earned</th><th className="num">Paid out</th><th className="num">In review</th><th className="num">Owed</th></tr></thead><tbody>
          {d.liabilities.top.map(c => <tr key={c.creatorId}><td><b><Who id={c.creatorId}>{c.name || c.handle}</Who></b><br /><small className="muted">{c.handle}</small></td><td className="num">{paise(c.earned)}</td><td className="num">{paise(c.paidOut)}</td><td className="num">{paise(c.pendingPayout)}</td>
            <td className="num">{c.overpaid ? <Pill tone="bad">{spaise(c.owed)}</Pill> : <b>{spaise(c.owed)}</b>}</td></tr>)}
        </tbody></table> : <p className="empty">No creator earnings yet.</p>}
      </Card>
      <ul className="note">{d.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
      <FinanceLedger />
    </>; }}</Gate>;
}

const party = (p: CallParty) => p ? <div><b>{p.name}</b><small className="muted"> {p.handle}</small></div> : <span className="muted">—</span>;
const dur = (a: number | null, b: number | null) => { if (!a || !b) return '—'; const s = Math.round((b - a) / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
function CallsPage() {
  const [status, setStatus] = useState(''); const [media, setMedia] = useState(''); const [q, setQ] = useState('');
  const qs = new URLSearchParams(); if (status) qs.set('status', status); if (media) qs.set('media', media); if (q.trim()) qs.set('q', q.trim());
  const r = useApi<CallRow[]>('/admin/calls' + (qs.toString() ? '?' + qs : ''));
  return <Card title={r.data ? `${r.data.length} calls` : 'Calls'} extra={<div className="row"><Fresh r={r} />
    <select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}><option value="">All statuses</option>{['ringing', 'answered', 'ended', 'missed', 'rejected'].map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select>
    <select aria-label="Media" value={media} onChange={e => setMedia(e.target.value)}><option value="">Voice + video</option><option value="audio">Voice</option><option value="video">Video</option></select>
    <Search v={q} set={setQ} ph="Search handle or name" /></div>}>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : !r.data ? <p className="loading">Loading…</p> :
    <table><thead><tr><th>Caller</th><th>Callee</th><th>Media</th><th>Status</th><th>Started</th><th>Talk time</th></tr></thead><tbody>
      {r.data.map(c => <tr key={c.id}><td>{party(c.caller)}</td><td>{party(c.callee)}</td><td>{c.media === 'video' ? 'Video' : 'Voice'}</td>
        <td><Pill tone={{ answered: 'mint', ended: 'gray', ringing: 'amber', missed: 'red', rejected: 'red' }[c.status] ?? 'gray'}>{c.status}</Pill></td>
        <td className="muted">{when(c.startedAt)}</td><td className="mono">{dur(c.answeredAt, c.endedAt)}</td></tr>)}
      {!r.data.length && <tr><td colSpan={6} className="empty">{status || media || q ? 'No calls match these filters.' : 'No calls yet. Calls appear here once members ring each other (needs the calls switch on).'}</td></tr>}
    </tbody></table>}
    <p className="note">Call metadata only — audio and video go peer-to-peer (or through TURN) and are never recorded.</p>
  </Card>;
}

function PushPage() {
  const r = useApi<PushStats>('/admin/push/stats');
  const { run, busy } = useAct();
  const [uid, setUid] = useState(''); const [res, setRes] = useState<{ queued: boolean; tokens: number; message: string } | null>(null);
  return <>
    <Gate rs={[r]}>{() => { const d = r.data!; const t = d.tokens ?? { total: 0, byPlatform: {}, byProvider: {} }; const l = d.last24h ?? { sent: 0, failed: 0, skipped: 0 };
      return <>
        <div className="kpis">
          <Kpi label="Push tokens" value={n0(t.total)} sub={`iOS ${n0(t.byPlatform?.ios)} · Android ${n0(t.byPlatform?.android)} · Web ${n0(t.byPlatform?.web)}`} />
          <Kpi label="Sent · 24h" value={n0(l.sent)} tone="good" />
          <Kpi label="Failed · 24h" value={n0(l.failed)} tone={l.failed ? 'bad' : ''} />
          <Kpi label="Skipped · 24h" value={n0(l.skipped)} sub={`Expo ${n0(t.byProvider?.expo)} · FCM ${n0(t.byProvider?.fcm)} phones`} />
        </div>
        <Card title="Recent sends" extra={<div className="row"><Fresh r={r} /></div>}>
          <table><thead><tr><th>Member</th><th>Kind</th><th>Result</th><th>Error</th><th>When</th></tr></thead><tbody>
            {(d.recent ?? []).map(x => <tr key={x.id}><td>{x.handle ?? <code>{x.userId}</code>}</td><td><code>{x.kind}</code></td><td>{x.ok ? <Pill tone="mint">{x.status || 'ok'}</Pill> : <Pill tone={x.status === 'skipped' ? 'gray' : 'red'}>{x.status || 'failed'}</Pill>}</td><td className="small muted">{x.error ?? '—'}</td><td className="muted">{when(x.at)}</td></tr>)}
            {!(d.recent ?? []).length && <tr><td colSpan={5} className="empty">No pushes sent yet. Members register Expo tokens from the app; then sends show here.</td></tr>}
          </tbody></table></Card>
      </>; }}</Gate>
    <PushReport />
    <Card title="Send a test push">
      <p className="note">Sends “Test from LoopVib” to every phone of one member. It can take a minute.</p>
      <form className="row" onSubmit={e => { e.preventDefault(); run(() => api<{ queued: boolean; tokens: number; message: string }>('/admin/push/test', { method: 'POST', body: { userId: uid.trim() } }), undefined, x => { setRes(x); r.reload(); }); }}>
        <PersonBox className="mono" aria-label="User id" value={uid} onChange={e => setUid(e.target.value)} placeholder="Name, @name or ID" />
        <button className="btn sm prism" disabled={busy || !uid.trim()}>Send test</button>
        {res && <span className={'small ' + (res.queued ? '' : 'red')} data-test-result><Icon name={res.queued ? 'check' : 'x'} size={14} /> {res.message} ({res.tokens} token{res.tokens === 1 ? '' : 's'})</span>}
      </form></Card>
  </>;
}

function E2eePage() {
  const r = useApi<E2eeStats>('/admin/e2ee');
  return <Gate rs={[r]}>{() => { const d = r.data!;
    return <>
      <div className="kpis">
        <Kpi label="Members with keys" value={n0(d.usersWithKeys)} />
        <Kpi label="Devices" value={n0(d.devices)} sub="public keys registered" />
        <Kpi label="1:1 chats where both have a key" value={n0(d.e2eeConvs)} />
        <Kpi label="Encrypted messages" value={n0(d.encryptedMessages)} />
      </div>
      <div className="grid g2">
        <Card title="What staff can’t see">
          <ul className="steps">
            <li><b>The text of encrypted messages.</b> A chat can hold both kinds. Our server keeps only the scrambled text; this panel shows it as “[encrypted]”.</li>
            <li>Encrypted messages can’t be searched, edited, forwarded or moderated by staff. Reports on them only include what the reporter chooses to share.</li>
            <li>Push previews for encrypted messages always say “New message”.</li>
            <li>We can still see who is in a chat, when messages were sent and how large they are.</li>
          </ul></Card>
        <Card title="What this does and does not do">
          <ul className="steps">
            <li>Each message is locked on the sender’s phone and can be opened only on the receiver’s phone (method: NaCl box).</li>
            <li><b>One weak point:</b> somebody who steals the key of a phone could also read that phone’s older messages.</li>
            <li>The key stays on the phone. On a new phone without the old key, old messages cannot be read.</li>
          </ul><SwitchHere k="e2ee" /></Card>
      </div>
      {d.note && <p className="note">{d.note}</p>}
    </>; }}</Gate>;
}

/* ===================== Learn / Help ===================== */
const GUIDES: { t: string; icon: string; href: string; link: string; steps: ReactNode[] }[] = [
  { t: 'One setting for some people only', icon: 'slabs', href: '#/preview', link: 'Open Preview as a person', steps: [
    <>Every setting starts with the value for everyone.</>,
    <>You can give one zone, one creator tier or one language its own value. It wins over the value for everyone.</>,
    <>If a person belongs to more than one, the order is: everyone, zone, creator tier, language. The last one that has its own value counts.</>,
    <>Look at the result in Preview as a person before you rely on it.</>] },
  { t: 'Take a button or screen away in one zone', icon: 'navigation', href: '#/navigation?layer=zone:IN-SOUTH', link: 'Open App navigation for India South', steps: [
    <>Open App navigation (the buttons at the bottom) or Screen switches (any screen), and choose the <b>zone</b> at the top.</>,
    <>Turn the switch off. The row then says <i>Set here</i>. Press Save.</>,
    <>At least one button has to stay. Otherwise nothing is saved and the reason is shown in red.</>,
    <>To undo it, put the setting back to normal, or delete everything that zone has of its own.</>] },
  { t: 'Somebody cannot sign in', icon: 'otp', href: '#/otp', link: 'Open Sign-in problems and codes', steps: [
    <>A person can ask for 5 codes in 15 minutes. After that they have to wait; such rows are red.</>,
    <>After 5 wrong tries a code no longer works. They ask for a new one.</>,
    <>If nobody gets a code, look at Emergency stops: “Sign-in codes” may have been stopped.</>] },
  { t: 'Pay a creator', icon: 'payouts', href: '#/payouts', link: 'Open Payouts', steps: [
    <>A creator asks for their money in the app. It appears in Payouts as waiting.</>,
    <>Approve or refuse it and write a short note. Your name and the time are kept.</>,
    <>To stop all payouts for a while, use Emergency stops. Money already on its way is not stopped.</>] },
  { t: 'Decide on a report', icon: 'moderation', href: '#/moderation', link: 'Open Reports to review', steps: [
    <>Open the report and look at the post or the person.</>,
    <>Remove it, clear it if nothing is wrong, or send it on to somebody else.</>,
    <>The reasons you can choose from are written in General settings.</>] },
];
GUIDES.push(
  { t: 'Turn on money features', icon: 'money', href: '#/money', link: 'Open Money switches', steps: [
    <>Everything about money starts <b>off</b>: people do not see it.</>,
    <>In Money switches turn on <b>Money</b>, then each part you want: Backstage Pass, Stash, Props, Boosts, our fee.</>,
    <>It counts for everyone at once. To leave one state or city out, use Zones.</>,
    <>People can pay only after a payment company is connected in Plugs.</>] },
  { t: 'Connect Razorpay test keys', icon: 'plugs', href: '#/plugs', link: 'Open Plugs', steps: [
    <>In the Razorpay Dashboard switch to <b>Test Mode</b> → Account & Settings → API Keys → generate a key (<code>rzp_test_…</code> + secret).</>,
    <>In Plugs → Razorpay keep mode <b>Test</b>, paste Key ID and Key secret, Save, then <b>Test connection</b> — the server calls Razorpay and shows the answer.</>,
    <>Add a webhook in Razorpay → Webhooks: URL <code>{API_URL}/webhooks/razorpay</code>, event <code>payment_link.paid</code>, and a secret; paste the same secret as Webhook secret here.</>,
    <>An order counts as paid only when Razorpay itself says so.</>] },
  { t: 'Connect Cashfree sandbox keys', icon: 'plugs', href: '#/plugs', link: 'Open Plugs', steps: [
    <>In the Cashfree Merchant Dashboard switch to <b>Sandbox</b> → Developers → API Keys and copy the App ID and Secret key.</>,
    <>In Plugs → Cashfree keep mode <b>Test</b> (uses <code>sandbox.cashfree.com</code>), paste both, Save and Test connection.</>,
    <>Add a webhook to <code>{API_URL}/webhooks/cashfree</code> for payment links. An order counts as paid only when Cashfree itself says so.</>] },
  { t: 'Connect PhonePe, Paytm or PayU', icon: 'plugs', href: '#/plugs', link: 'Open Plugs', steps: [
    <>In Plugs open the gateway, keep mode <b>Test</b>, paste the test keys from its dashboard, Save and <b>Test connection</b>.</>,
    <>Add the webhook in its dashboard: <code>{API_URL}/webhooks/phonepe</code>, <code>{API_URL}/webhooks/paytm</code> or <code>{API_URL}/webhooks/payu</code>.</>,
    <>In Connect pick it as the first or second payment route. Until then its keys are stored and nothing uses them.</>,
    <>An order is marked paid only after the server has asked the gateway itself.</>] },
  { t: 'Run a brand promo for one state', icon: 'promos', href: '#/promos?edit=new', link: 'Open Promos', steps: [
    <>Promos are our own brand messages (not ads): people see them marked “From LoopVib”.</>,
    <>In Promos press <b>New promo</b>. Add a title, body, CTA label and https link; upload an image or video (resumable, checked by contents) or paste a media URL.</>,
    <>Pick placements (Home banner, Feed, Chat list, Splash, Explore). Turn <b>Global</b> off, add the country India (IN) and the state Tamil Nadu (TN). Then only Tamil Nadu sees it.</>,
    <>Optionally set start/end times and a priority (higher shows first). Look at the preview, then use <b>Preview as</b> to check who sees it.</>,
    <>The switch on top of the Promos page turns every promo off at once.</>] },
  { t: 'Send login codes with MSG91', icon: 'otp', href: '#/plugs', link: 'Open Plugs', steps: [
    <>In MSG91 → Email, verify a sending domain and create a template that uses the variable <code>{'{{otp}}'}</code>.</>,
    <>In Plugs → MSG91 paste the Auth key, template ID and the From email on that domain; turn on “Send login codes via MSG91”, Save, Test connection.</>,
    <>Codes are then emailed — phone numbers are never required. If MSG91 fails, the failure is logged (masked email only) and demo codes still work in dev.</>] },
);
GUIDES.push(
  { t: 'Turn on calls with your TURN server', icon: 'calls', href: '#/plugs', link: 'Open Plugs', steps: [
    <>Calls work on STUN alone for most networks; strict NATs (offices, some mobile carriers) need a TURN relay.</>,
    <>Install <b>coturn</b> on a server with a public IP. In <code>turnserver.conf</code> set <code>use-auth-secret</code>, <code>static-auth-secret=&lt;long random string&gt;</code>, <code>realm=yourdomain</code>, and open UDP/TCP 3478 (+ 5349 for TLS) and the relay port range.</>,
    <>In Plugs → TURN paste URLs like <code>turn:turn.yourdomain:3478, turns:turn.yourdomain:5349</code> and the same value as <b>Shared secret</b>. Save, then Test connection.</>,
    <>Apps get short-lived credentials (1 h) from <code>/rtc/ice</code>; the secret never leaves the server. Make sure Calls is on in Call switches, then watch the Call log.</>] },
  { t: 'Set up push notifications', icon: 'push', href: '#/push', link: 'Open Push notifications', steps: [
    <>The app registers an <b>Expo push token</b> after the member allows notifications; tokens show in Push notifications by platform.</>,
    <>No key is needed for Expo by default. If you turned on Enhanced Push Security in your Expo project, create an access token and paste it in Plugs → Expo push.</>,
    <>Keep Push notifications switched on in All switches.</>,
    <>In Push notifications enter a member’s user id and press <b>Send test</b>; the result and any Expo error appear in Recent sends.</>] },
);
/** The sidebar: section > category > page, each a dropdown with one open at a time, and starred favourites on top (kept on this browser).
    The section and category of the page you are on open by themselves. A section with a single category shows its pages at once (hasFolders). */
function SideNav({ pages, slug, badge, v2 = false, n20 = false, n14 = false }: { pages: (readonly [string, string])[]; slug: string; badge: Partial<Record<string, number>>; v2?: boolean; n20?: boolean; n14?: boolean }) {
  const [f, setF] = useState(''); const [favs, setFavs] = useState<string[]>(loadFavs); const box = useRef<HTMLElement>(null);
  const toggle = (k: string) => { const n = favs.includes(k) ? favs.filter(x => x !== k) : [...favs, k]; setFavs(n); saveFavs(n); };
  const M = n14 ? MENU14 : MENU20; n20 = n20 || n14;      // the owner's 14 parts, or the numbered sections: the same pages
  const of = (k: string): string => n20 ? M.of(k) : v2 ? v2GroupOf(k) : groupOf(k); const subOf = (k: string) => n20 && hasFolders(M, M.of(k)) ? M.sub(k) : '';
  const ql = f.trim().toLowerCase(); const mode = `${n14}${n20}${v2}`;
  const [open, setOpen] = useState(() => ({ part: of(slug), sub: subOf(slug) })); const show = (k: string) => setOpen({ part: of(k), sub: subOf(k) });
  useEffect(() => show(slug), [slug, mode]);
  const [lit, setLit] = useState('');      // Learn Route, "Show me in the menu": open the way to the page and light its row
  useEffect(() => { const f = (e: Event) => { const d = (e as CustomEvent<string>).detail, k = TAB_OF[d] ?? d; setF(''); show(k); setLit(k); }; addEventListener(SHOW_IN_MENU, f); return () => removeEventListener(SHOW_IN_MENU, f); }, [mode]);
  useEffect(() => { if (!lit) return; const r = requestAnimationFrame(() => document.querySelector('.sidenavrow.lit')?.scrollIntoView({ block: 'center', behavior: 'smooth' })); const t = setTimeout(() => setLit(''), 4000); return () => { cancelAnimationFrame(r); clearTimeout(t); }; }, [lit]);
  // Closing the section above moves the one just pressed: keep it, and what it opened, in view.
  useEffect(() => { const b = box.current; (b?.querySelector('.navfold[data-open] .navfold[data-open]') ?? b?.querySelector('.navpart[data-open]'))?.scrollIntoView({ block: 'nearest' }); b?.querySelector('.navpart a.on')?.scrollIntoView({ block: 'nearest' }); }, [open]);
  const shown = pages.filter(([k, l]) => (ql || !TAB_OF[k]) && (!ql || l.toLowerCase().includes(ql) || k.includes(ql) || (HELP[k] ?? '').toLowerCase().includes(ql)));
  const link = ([k, l]: readonly [string, string]) => <span key={k} className={'sidenavrow' + (k === lit ? ' lit' : '')}><a href={'#/' + k} aria-current={k === slug ? 'page' : undefined} className={k === slug ? 'on' : ''}><Icon name={k} /><span>{l}</span>{!!badge[k] && <em>{badge[k]}</em>}</a>
    <button className="star" onClick={() => toggle(k)} aria-label={(favs.includes(k) ? 'Unstar ' : 'Star ') + l} aria-pressed={favs.includes(k)}><Icon name="star" size={14} filled={favs.includes(k)} /></button></span>;
  type Rows = typeof shown;
  const fold = (cls: string, name: string, its: Rows, isOpen: boolean, flip: () => void, body: () => ReactNode) => { const waits = its.reduce((n, [k]) => n + (badge[k] ?? 0), 0); const here = its.some(([k]) => k === slug);
    return <div key={name} className={'navfold ' + cls + (here ? ' here' : '')} data-open={isOpen || undefined}><button aria-expanded={isOpen} onClick={flip}><span>{name}</span>{waits && !isOpen ? <em title={`${waits} waiting`}>{waits}</em> : null}<i aria-hidden="true" /></button>{isOpen ? <div className="navin">{body()}</div> : null}</div>; };
  const fav = shown.filter(([k]) => favs.includes(k)); const parts: readonly string[] = n20 ? M.parts : v2 ? V2_GROUPS : NAV_GROUPS;
  return <nav ref={box}>
    {n20 ? null : <input className="navfilter" aria-label="Filter admin pages" placeholder="Find a page…" value={f} onChange={e => setF(e.target.value)} />}   {/* numbered sidebar: the header search finds pages, so there is one search box */}
    {fav.length ? <div className="navfavs"><h6 className="navh">Favourites</h6>{fav.map(link)}</div> : null}
    {[...parts, 'Other'].map(g => { const items = shown.filter(([k]) => of(k) === g); if (!items.length) return null; const isOpen = !!ql || open.part === g;      // a filter opens every section with a match
      return fold('navpart', g, items, isOpen, () => setOpen(isOpen ? { part: '', sub: '' } : { part: g, sub: of(slug) === g ? subOf(slug) : '' }), () => !n20 || !hasFolders(M, g) ? (n20 ? [...items].sort((a, b) => byTreeOrder(a[0], b[0])) : items).map(link)
        : M.subs(g).map(sb => { const its = items.filter(([k]) => M.sub(k) === sb).sort((a, b) => byTreeOrder(a[0], b[0])); const on = !!ql || open.sub === sb; return its.length ? fold('navcat', sb, its, on, () => setOpen({ part: g, sub: on ? '' : sb }), () => its.map(link)) : null; })); })}
  </nav>;
}

/** Learn Route: gives the page the same names, places and permissions as the menu this person sees. */
function WayfinderPage() {
  const say = useContext(ToastCtx); const mine = useContext(PermCtx); const hid = useHiddenPages(); const f = useApi<LayersRes>(mine?.perms.includes('config.read') ? '/admin/config/layers' : null).data?.layers.base?.features;
  const M = f?.adminMenu14 === true ? MENU14 : MENU20; const flat = f?.adminMenu14 !== true && f?.adminNav20 === false; const v2 = f?.adminLayoutV2 === true;      // the same order of choice as SideNav
  const place = (k: string) => flat ? (v2 ? v2GroupOf(k) : groupOf(k)) : M.of(k);
  const pages = PAGES.filter(([k]) => k !== 'wayfinder' && !HIDDEN_PAGES.includes(k) && !hid.includes(k)).map(([k, name]) => ({ key: k, name, help: HELP[k] ?? '', section: place(k), sub: !flat && hasFolders(M, M.of(k)) ? M.sub(k) : '',
    needs: !PAGE_PERM[k] || PAGE_PERM[k]!.split('|').some(x => !!mine?.perms.includes(x)) ? null : PAGE_PERM[k]! })).sort((a, b) => flat ? 0 : byTreeOrder(a.key, b.key));
  const names: readonly string[] = flat ? (v2 ? V2_GROUPS : NAV_GROUPS) : M.parts;
  return <Wayfinder pages={pages} say={say} sections={[...names, 'Other'].map(name => ({ name, subs: flat ? [''] : [...M.subs(name), ''] }))} />;
}
function LearnPage() {
  const { sub, q } = useContext(RouteCtx); const [qq, setQq] = useState(q);
  const label = (k: string) => PAGES.find(p => p[0] === k)?.[1] ?? k; const shown = PAGES.filter(p => !HIDDEN_PAGES.includes(p[0]));
  const hits = (qq.trim() ? shown.map(([k]) => [k, HELP[k] ?? ''] as const).filter(([k, t]) => (label(k) + ' ' + t + ' ' + groupOf(k)).toLowerCase().includes(qq.trim().toLowerCase())) : []);
  if (sub && shown.some(p => p[0] === sub)) return <Card title={`Help · ${label(sub)}`} extra={<Pill tone="violet">{groupOf(sub)}</Pill>}>
    <p>{HELP[sub] ?? 'No guide written for this page yet.'}</p>
    <p className="small muted">Safe steps: read the page first, and write a clear reason where one is asked for. A zone, a creator tier or a language can have its own values; use Preview as a person to check what a user sees.</p>
    <div className="row mt" style={{ gap: 8 }}><a className="btn sm prism" href={'#/' + sub}>Open {label(sub)} →</a><a className="btn sm ghost" href="#/learn">All guides</a></div></Card>;
  return <>
    <AcademyLessons />
    <Card title="Search the guides"><form onSubmit={e => { e.preventDefault(); location.hash = '#/learn?q=' + encodeURIComponent(qq.trim()); }}><input aria-label="Search guides" value={qq} onChange={e => setQq(e.target.value)} placeholder="e.g. refunds, zones, push" /></form>
      {qq.trim() ? hits.length ? <ul className="small mt">{hits.map(([k, t]) => <li key={k}><a href={'#/learn/' + k}><b>{label(k)}</b></a> · {groupOf(k)} — {t}</li>)}</ul> : <p className="muted mt">No guide matches.</p> : null}</Card>
    <div className="grid g2">{[...NAV_GROUPS, 'Other' as const].map(g => { const ks = shown.filter(p => groupOf(p[0]) === g); return ks.length ? <Card key={g} title={g}><ul className="small">{ks.map(([k, l]) => <li key={k}><a href={'#/learn/' + k}>{l}</a> — {HELP[k] ?? ''}</li>)}</ul></Card> : null; })}</div>
    <Card className="learnhero"><span className="eyebrow">Staff guides</span><h2>How LoopVib admin works</h2><p className="muted">Short how-tos for the jobs staff do most. Each one links to the page where you do it.</p></Card>
    <div className="grid g2">{GUIDES.map(g => <Card key={g.t} title={g.t} extra={<Icon name={g.icon} />}><ol className="steps">{g.steps.map((s, i) => <li key={i}>{s}</li>)}</ol><a className="btn sm ghost mt" href={g.href}>{g.link} →</a></Card>)}</div>
  </>;
}

/** Extra global-search groups for config, identity and chat data. */
function useCfgSearch(t: string) {
  const on = !!t;
  const lr = useApi<LayersRes>(on ? '/admin/config/layers' : null);
  const zs = useApi<Record<string, Zone>>(on ? '/admin/zones' : null);
  const sl = useApi<Slab[]>(on ? '/admin/slabs' : null);
  const tw = useApi<Town[]>(on ? '/admin/towns' : null);
  const tp = useApi<Record<string, Preset[]>>(on ? '/admin/theme/presets' : null);
  const ot = useApi<OtpRow[]>(on ? '/admin/otp' : null);
  const rg = useApi<RegRow[]>(on ? '/admin/features/registry' : null); const mine = useContext(PermCtx)?.perms ?? [];
  const fc = useApi<{ items: About[] }>(on && mine.includes('config.read') ? '/admin/features/center' : null); const about = useMemo(() => Object.fromEntries((fc.data?.items ?? []).map(i => [i.id, i])), [fc.data]);
  const sreg = useApi<{ sections: { id: string; name: string }[]; rows: { id: string; section: string; name: string; default: unknown; rule?: { enabled?: boolean } }[] }>(on && mine.includes('config.read') ? '/admin/settings-registry' : null);
  const sd = useApi<{ desks: { key: string; name: string; group: string }[] }>(on && PAGE_PERM.shop!.split('|').some(x => mine.includes(x)) ? '/admin/shop' : null);
  const ads = useApi<{ id: string; name: string; advertiser: string; status: string }[]>(on && mine.some(x => x.startsWith('adreview')) ? '/admin/ad-campaigns' : null);
  const hid = useHiddenPages(); const has = (...xs: (string | number)[]) => xs.join(' ').toLowerCase().includes(t) || matches(t, ...xs);   // task words, synonyms, one wrong letter (adminFind)
  if (!on) return [];
  const strings = new Map<string, string>();
  for (const [k, l] of Object.entries(lr.data?.layers ?? {})) for (const s of Object.keys(l.languages?.strings ?? {})) if (!strings.has(s)) strings.set(s, k.split(':')[1] ?? '');
  type Row = { k: string; title: ReactNode; sub: ReactNode; tag?: ReactNode; href: string };
  const g: [string, string, Row[]][] = [
    ['Pages', 'search', PAGES.filter(([k, title]) => !HIDDEN_PAGES.includes(k) && !hid.includes(k) && (!PAGE_PERM[k] || PAGE_PERM[k]!.split('|').some(x => mine.includes(x))) && has(title, HELP[k] ?? '', sectionOf(k))).slice(0, 12).map(([k, title]) => ({ k, title, sub: [sectionOf(k), HELP[k]].filter(Boolean).join(' · '), href: '#/' + k }))],
    ['Shop desks', 'shop', (sd.data?.desks ?? []).filter(x => has(x.name, x.group)).slice(0, 10).map(x => ({ k: 'sd' + x.key, title: x.name, sub: `Shop · ${x.group}`, href: deskHref(x.key) }))],
    ['Config layers', 'navigation', Object.keys(lr.data?.layers ?? {}).filter(k => has(k, Object.keys(lr.data!.layers[k]).join(' '))).map(k => ({ k, title: <code>{k}</code>, sub: Object.keys(lr.data!.layers[k]).join(', ') || 'empty', href: k.startsWith('lang:') ? '#/languages?lang=' + k.slice(5) : '#/navigation' + (k === 'base' ? '' : '?layer=' + k) }))],
    ['Themes', 'themes', [...(has('theme', 'design', 'colour', 'color') ? [{ k: 'appearance', title: 'Appearance', sub: 'Light, dark and glass, colours and wallpapers for Glow and Hush', href: '#/appearance' }] : []),
      ...Object.entries(tp.data ?? {}).flatMap(([m, ps]) => ps.filter(p => has(p.key, m + ' theme', p.primary)).map(p => ({ k: m + p.key, title: <span className="row"><span className="sw">{[p.primary, p.secondary, p.accent].map(x => <i key={x} style={{ background: x }} />)}</span>{cap(p.key)}</span>, sub: `${cap(m)} preset · ${p.navStyle} · ${p.primary}`, href: '#/themes' }))),
      ...Object.entries(lr.data?.layers ?? {}).filter(([, l]) => l.theme && has('theme')).map(([k, l]) => ({ k: 'tl' + k, title: <code>{k}</code>, sub: 'theme: ' + Object.entries(l.theme as Record<string, ThemeMod>).map(([m, v]) => `${m} ${v.preset ?? 'custom'}`).join(', '), href: '#/themes' + (k === 'base' ? '' : '?layer=' + k) }))]],
    ['User App Settings', 'userapp', has('user app', 'settings', 'defaults', 'limits', 'maintenance', 'sign-up', 'signup', 'min version', 'force update', 'otp', 'group size', 'file size', 'voice note', 'blink', 'privacy', 'edit window', 'unsend', 'reports', 'lenses', 'reactions', 'hashtags', 'mentions', 'read receipts', 'last seen', 'typing', 'fade', 'calls', 'mood') ? [{ k: 'userapp', title: 'User App Settings', sub: 'What people start with, and the limits, in Glow, Hush and the whole app', href: '#/userapp' }] : []],
    ['All switches', 'switches', has('switch', 'switches', 'flag', 'flags', 'bulk', 'on/off') ? [{ k: 'switches', title: 'All switches', sub: 'Every feature flag and screen switch with bulk on/off', href: '#/switches' }] : []],
    ['Module names', 'navigation', has('module name', 'module names', 'rename module', 'd-switch', 'dswitch', 'glow', 'hush') ? [{ k: 'modnames', title: 'Module names', sub: 'Rename Glow and Hush for everyone or for one group', href: '#/navigation' }] : []],
    ['Screens', 'screens', SCREEN_KEYS.filter(k => has(k, SCREEN_DESC[k] ?? '')).slice(0, 10).map(k => ({ k, title: k, sub: `screens.${k}${SCREEN_DESC[k] ? ' · ' + SCREEN_DESC[k] : ''}`, href: '#/screens' }))],
    ['Live & reach', 'realtime', LIVE_PAGES.filter(x => has(...x)).map(([slug, title, sub]) => ({ k: slug, title, sub, href: '#/' + slug }))],
    ['Settings', 'switchdesk', switchFind(rg.data ?? [], t, k => switchWords(k, about[k], FEATURE_DESC[k])).slice(0, 20).map(x => ({ x, w: switchWords(x.key, about[x.key], FEATURE_DESC[x.key]) })).map(({ x, w }) => { const on = featureOn(lr.data?.layers.base?.features?.[x.key], x.key, rg.data); return { k: x.key, title: w.name, sub: <>{w.notice ? <>{w.notice} · </> : null}{sectionOf('switchdesk')} · <code>{x.key}</code></>, tag: <Pill tone={on ? 'violet' : 'gray'}>{on ? 'ON' : 'OFF'}</Pill>, href: '#/switchdesk?q=' + encodeURIComponent(x.key) }; })],
    ['People\'s settings', 'settingsregistry', (sreg.data?.rows ?? []).filter(x => has(x.name, x.id)).slice(0, 12).map(x => { const off = x.rule?.enabled === false; return { k: 'sr' + x.id, title: x.name, sub: `${sectionOf('settingsregistry')} · ${sreg.data!.sections.find(s => s.id === x.section)?.name ?? x.section}`, tag: <Pill tone={off ? 'gray' : 'violet'}>{off ? 'Hidden from people' : 'Shown to people'}</Pill>, href: '#/settingsregistry?q=' + encodeURIComponent(x.id) }; })],
    ['Ads', 'adsdesk', (ads.data ?? []).filter(c => has(c.name, c.advertiser, c.id)).slice(0, 10).map(c => ({ k: 'ad' + c.id, title: c.name, sub: `${c.advertiser} · ${sectionOf('adsdesk')}`, tag: <Pill tone={c.status === 'active' ? 'violet' : 'gray'}>{c.status}</Pill>, href: '#/adsdesk' }))],
    ['Zones', 'zones', Object.entries(zs.data ?? {}).filter(([k, z]) => has(k, z.name, z.countries.join(' '))).map(([k, z]) => ({ k, title: `${k} · ${z.name}`, sub: z.countries.join(', ') || 'no countries', href: '#/zones' }))],
    ['Slabs', 'slabs', (sl.data ?? []).filter(s => has(s.key, s.name)).map(s => ({ k: s.key, title: s.name, sub: `slab:${s.key} · ${s.minFollowers}+ followers`, href: '#/slabs' }))],
    ['Language strings', 'languages', [...strings].filter(([s, l]) => has(s) || t === l).slice(0, 10).map(([s, l]) => ({ k: s, title: <code>{s}</code>, sub: `English: ${enFor(s)}`, href: '#/languages?lang=' + (t.length <= 3 && t === l ? l : l || 'ta') }))],
    ['Towns', 'chat', (tw.data ?? []).filter(x => has(x.name, x.id, x.owner ?? '')).map(x => ({ k: x.id, title: x.name, sub: `${x.owner ?? ''} · ${x.members} members`, tag: x.suspended ? <Pill tone="red">suspended</Pill> : undefined, href: '#/chat' }))],
    ['OTP log (masked)', 'otp', (ot.data ?? []).filter(x => has(x.identifier, x.ip)).slice(0, 8).map(x => ({ k: x.id, title: <span className="mono">{x.identifier}</span>, sub: `${when(x.at)} · ${x.ip}`, tag: x.rateLimited ? <Pill tone="red">rate-limited</Pill> : x.verified ? <Pill tone="mint">verified</Pill> : undefined, href: '#/otp' }))],
  ];
  return g;
}

/* ---------- widgets ---------- */
function Search({ v, set, ph }: { v: string; set: (s: string) => void; ph: string }) {
  return <label className="search"><Icon name="search" size={16} /><input value={v} onChange={e => set(e.target.value)} placeholder={ph} /></label>;
}
function Tabs<T extends string>({ v, set, opts }: { v: T; set: (t: T) => void; opts: [T, string][] }) {
  return <div className="tabs">{opts.map(([k, l]) => <button key={k} className={v === k ? 'on' : ''} aria-pressed={v === k} onClick={() => set(k)}>{l}</button>)}</div>;
}

const VIEWS: Record<Slug, ComponentType> = {  // one page per line (sorted): add yours as a new line
  appfamily: AppFamily,
  blueprint: Blueprint,
  abuse: Abuse,
  adsdesk: AdsDesk,
  bizapi: BizApiDesk,
  promolinks: PromoLinks,
  assessq: AssessmentItems,
  learnroute: LearnRouteDesk,
  wayfinder: WayfinderPage,
  explog: ExperimentLog,
  shopdelivery: ShopDelivery,
  shopdispatch: ShopDispatch,
  bookall: BookingsAll,
  shop: () => <><ShopDesk /><ShopStarter /><LiftQueuePlaces /><HelperSkillsSeen /><TravelPhrases /><TripFactsTables /></>,
  earlyaccess: EarlyAccess,
  reach: ReachOverview,
  monetization: () => <><MonetizationEligibility /><CreatorRewardsCard /></>,
  brandbooks: () => <BrandBooks />,
  creatorincome: CreatorIncome,
  allkeys: AllKeys,
  analytics: AnalyticsPage,
  peopledesk: PeopleDesk,
  branddesk: BrandDesk,
  tours: Tours,
  accountlife: AccountLife,
  governance: Governance,
  opsdesk: OpsDesk,
  taglines: Taglines,
  mediacdn: MediaCdn,
  announcements: Announcements,
  appeals: Appeals,
  approvals: Approvals,
  settingsapprovals: SettingsApprovals,
  audit: Audit,
  bi: BiPage,
  blog: BlogPage,
  boosts: BoostsPage,
  calls: CallsPage,
  campaigns: Campaigns,
  cashflow: CashFlowPage,
  channels: ChannelsPage,
  chat: ChatPage,
  copyright: CopyrightPage,
  costs: Costs,
  countries: CountriesPage,
  dashboard: Dashboard,
  e2ee: E2eePage,
  earn: EarnBooksPage,
  emoji: Emoji,
  chatmoods: ChatMoodDesk,
  extras: Extras,
  addondesk: AddonDesk,
  ideas: IdeaBoard,
  handydesk: HandyDesk,
  otherapps: OtherApps,
  morecontrols: MoreControls,
  madebypeople: MadeByPeople,
  smartrules: SmartRules,
  skydesk: SkyDesk,
  legaldesk: LegalDesk,
  companylegal: CompanyLegal,
  features: Features,
  feedsearch: FeedSearch,
  finance: FinancePage,
  flags: Flags,
  pinning: PinningPage,
  phonestried: PhonesTriedPage,
  geo: GeoIndia,
  grievance: GrievanceDesk,
  helpcentre: HelpCentre,
  supportdesk: SupportDesk,
  compliance: CompliancePage,
  creators: CreatorDeskPage,
  creatordeals: CampaignDeskPage,
  hooddesk: HoodDeskPage,
  pulse: PulsePage,
  health: VitalsPage,
  i18n: Translations,
  identity: IdentityPage,
  incidents: Incidents,
  kyc: KycDesk,
  workdesk: WorkDesk,
  languages: LanguagesPage,
  learn: LearnPage,
  limits: LimitsPage,
  location: LocationPage,
  travel: TravelPage,
  vibemap: VibeMapPage,
  maker: MakerPage,
  moderation: Moderation,
  connections: ConnectionsDesk,
  money: MoneyPage,
  navigation: NavigationPage,
  otp: OtpPage,
  pages: PagesPage,
  myupi: Payments,
  burnrate: BurnRate,
  paymethods: PayWaysPage,
  badges: BadgeDesk,
  glowtools: GlowTools,
  motion: MotionGraphics,
  effects: EffectsDesk,
  socialengines: EnginesDesk,
  vibemarks: VibeMarks,
  stickerpacks: StickerPacks,
  hooks: HookTemplatesPage,
  payouts: Payouts,
  plans: PlansTab,
  plugs: PlugsPage,
  presets: MediaPresets,
  catalog10k: Catalog10k,
  preview: PreviewPage,
  privacy: Privacy,
  promocentre: PromotionCentre,
  promos: PromosPage,
  push: PushPage,
  realtime: RealtimePage,
  recon: ReconPage,
  refunds: RefundsPage,
  disputes: DisputesPage,
  render: RenderPage,
  retention: Retention,
  workpricing: WorkPricing,
  adspricing: AdsPricing,
  freeads: FreeAds,
  gamesdesk: GamesDesk,
  smartfilters: SmartFilters,
  filtermanager: FilterManager,
  launch: LaunchControl,
  switchdesk: SwitchDesk,
  a11y: A11yDesk,
  sitesdesk: SitesDesk,
  placelaunch: PlaceLaunch,
  commscal: CommsCalendar,
  settingstools: SettingsTools,
  enterprise: Enterprise,
  simpleplaces: () => <><SimplePlaces /><ModuleRules /><AdminPages pages={PAGES.filter(p => !HIDDEN_PAGES.includes(p[0])).map(p => [p[0], p[1]])} /></>,
  myday: MyDayPage,
  dailychecks: DailyChecksPage,
  gamerewards: GameRewards,
  competitions: Competitions,
  internships: Internships,
  schedules: FeatureSchedules,
  discovery: GlowDiscovery,
  moods: Moods,
  leads: LeadsDesk,
  staffaccess: StaffAccess,
  trustdesk: TrustDesk,
  emergency: EmergencyDesk,
  lawful: LawfulRequests,
  safetydesk: SafetyDesk,
  childsafety: ChildSafety,
  safetytools: SafetyTools,
  wordrules: WordRules,
  openwork: OpenWork,
  accounttools: AccountTools,
  commission: Commission,
  systemcheck: SystemCheck,
  breaches: Breaches,
  professioncerts: ProfessionCertificates,
  publicwebsite: PublicWebsite,
  accessdesk: AccessDesk,
  special: SpecialDesk,
  team: TeamDesk,
  joinfees: JoiningFees,
  rjiai: RjiAi,
  subsdesk: SubscriptionsDesk,
  safetyrules: SafetyRules,
  callsdesk: CallsDesk,
  festivals: FestivalThemes,
  noticewords: NoticeWords,
  aimodels: AiModels,
  modelsengines: ModelsEngines,
  coupons: Coupons,
  personbilling: PersonBilling,
  settingshealth: SettingsHealth,
  studioadmin: StudioAdmin,
  controltower: ControlTower,
  postdesk: PostDesk,
  settingsregistry: SettingsRegistry,
  onetap: OneTapDesk,
  themesmod: ThemeModeration,
  privacyctl: PrivacyControls,
  revenue: Revenue,
  reviews: ReviewsPage,
  rights: RightsRegistry,
  roles: () => <><Roles /><OwnRoles /></>,
  scan: ScanQueue,
  screens: ScreensPage,
  search: GlobalSearch,
  settings: SettingsPage,
  slabs: SlabsPage,
  sounds: SoundsPage,
  wordcards: WordCardsPage,
  campus: CampusCollegesPage,
  matchvibes: MatchVibesPage,
  moments: MomentsSettingsPage,
  obart: OnboardingArtPage,
  gifs: GifReviewPage,
  connect: ConnectPage,
  statusnotices: StatusNoticesPage,
  appfeedback: AppFeedbackPage,
  sparkboost: BoostsDesk,
  speakup: SpeakUpPage,
  stash: StashPage,
  stickers: StickersPage,
  sections: SectionsPage,
  switches: AllSwitchesPage,
  appearance: AppearancePage,
  trends: RegionalTrends,
  txmon: TxMonitor,
  taxdesk: TaxDesk,
  uploadrights: UploadRights,
  uploads: UploadsPage,
  userapp: UserAppSettingsPage,
  users: Users,
  zones: Zones,
  websites: WebPropertiesPage,
  compare: PriceComparePage,
  mktplans: MarketingPlansPage,
};

function useAuth() {
  const [tok, setTok] = useState(getToken);
  useEffect(() => { const f = () => setTok(getToken()); addEventListener('vl-auth', f); return () => removeEventListener('vl-auth', f); }, []);
  return tok;
}
export default function App() {
  const tok = useAuth();
  return tok ? <><Console /><StepUpSheet /><AskWindow /><WhyDoor /><FormChanges /><AdminTour /></> : <Login />;
}
function Console() {
  const route = useHash(); const { slug } = route;
  const [toastMsg, setToast] = useState<string | null>(null);
  useEffect(() => { if (!toastMsg) return; const t = setTimeout(() => setToast(null), 2600); return () => clearTimeout(t); }, [toastMsg]);
  const [tq, setTq] = useState('');
  const [navOpen, setNavOpen] = useState(false);  // phone/tablet: sidebar slides in as a drawer
  useEffect(() => { setNavOpen(false); }, [slug]);
  useEffect(() => { const f = () => setNavOpen(true); addEventListener(SHOW_IN_MENU, f); return () => removeEventListener(SHOW_IN_MENU, f); }, []);      // phone: the menu slides in to show the row
  useEffect(() => { if (!navOpen) return; const k = (e: KeyboardEvent) => { if (e.key === 'Escape') setNavOpen(false); }; addEventListener('keydown', k); return () => removeEventListener('keydown', k); }, [navOpen]);
  const health = useApi<{ ok: boolean; version: string; environment?: string }>('/health');
  const ov = useApi<Overview>('/admin/overview');
  useEffect(() => { const f = () => { health.reload(); ov.reload(); }; addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, [health.reload, ov.reload]);
  const me = getUser();
  const mp = useApi<MyPerms>('/admin/me/permissions');
  const can = (k: string) => !PAGE_PERM[k] || PAGE_PERM[k]!.split('|').some(x => !!mp.data?.perms.includes(x));   // a|b: either
  // Admin Manager V2: the server switch adminLayoutV2 (config base features, OFF unless the owner turns it on). Strict: only true counts.
  const layers = useApi<LayersRes>('/admin/config/layers'); const v2 = layers.data?.layers.base?.features?.adminLayoutV2 === true;
  const [reads] = useState(() => new PageReads()); const [afresh, setAfresh] = useState(0);
  // Reads a page makes by itself can only be asked again by opening the page again. Something typed is never thrown away for that: then the line at the top says so.
  const typed = useRef(false); const [held, setHeld] = useState(false); const openAgain = useCallback(() => { typed.current = false; setHeld(false); forgetLost(); setAfresh(x => x + 1); }, []);
  useEffect(() => { typed.current = false; setHeld(false); forgetLost(); }, [slug]);
  useEffect(() => { const f = (e: Event) => { if (typed.current) { e.preventDefault(); setHeld(true); } else openAgain(); }; addEventListener('vl-read-again', f); return () => removeEventListener('vl-read-again', f); }, [openAgain]);
  useEffect(() => { const f = () => setAfresh(x => x + 1); addEventListener('vl-turned-on', f); return () => removeEventListener('vl-turned-on', f); }, []); useEffect(() => { const f = (e: Event) => setToast((e as CustomEvent<string>).detail); addEventListener('vl-said', f); return () => removeEventListener('vl-said', f); }, []);      // a part was turned on: the page loads again with it
  const hid = useHiddenPages(PAGES); const pages = PAGES.filter(([k]) => can(k) && !HIDDEN_PAGES.includes(k) && !hid.includes(k));   // hid: the pages staff switched off (AdminPages)
  useEffect(() => { countOpen(slug, localStorage); }, [slug]);
  useEffect(() => { const k = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); (document.querySelector('.topsearch input') as HTMLInputElement | null)?.focus(); } }; addEventListener('keydown', k); return () => removeEventListener('keydown', k); }, []);   // Cmd/Ctrl+K: the search box on every page
  const n20 = layers.data?.layers.base?.features?.adminNav20 !== false;   // ON by default (owner 12 Dec), like the server's own default: a server that never saved the switch shows the numbered sidebar; an admin can switch it off
  const n14 = layers.data?.layers.base?.features?.adminMenu14 === true;
  useEffect(() => { applyAdminMotion((layers.data?.layers.base as any)?.motion); wireClickMoments(); }, [layers.data]);
  useEffect(() => { wireTableCards(); wirePressFeedback(); }, []);   // phone: tables become cards   // admin-panel-web motions (all OFF by default)
  useEffect(() => { document.querySelector('.side nav a.on')?.scrollIntoView({ block: 'nearest' }); }, [slug]);
  const fest = useApi<Today>('/admin/festivals/today').data, festCss = dress(fest, slug, useFestOff());      // the festival's accent on the frame, OFF; never on money, security or danger
  const View = VIEWS[slug];
  const title = PAGES.find(p => p[0] === slug)![1];
  const badge: Partial<Record<Slug, number>> = { moderation: ov.data?.openReports, payouts: ov.data?.pendingPayouts ?? undefined, privacy: ov.data?.pendingPrivacy };
  return <RouteCtx.Provider value={route}><ToastCtx.Provider value={setToast}>
    <div className={'app' + (navOpen ? ' navopen' : '') + (health.data?.ok ? (health.data.environment === 'live' ? ' env-live' : ' env-test') : '')} data-fest={festCss ? '' : undefined} style={festStyle(festCss)}>
      <a className="skip-link" href="#main-content" onClick={e => { e.preventDefault(); document.getElementById('main-content')?.focus(); }}>Skip to content</a>
      <div className="scrim" onClick={() => setNavOpen(false)} aria-hidden="true" />
      <aside className="side" aria-label="Admin navigation">
        <div className="brand"><Logo /><div><b>LOOPVIB</b><small>Admin · {MADE_BY.maker}</small></div></div>
        <SideNav pages={pages} slug={(TAB_OF[slug] as Slug | undefined) ?? slug} badge={badge} v2={v2} n20={n20} n14={n14} />
        <div className="me"><span className="av sm">{(me?.name ?? 'A')[0]}</span><div><b>{me?.email ?? 'staff'}</b><small>{me?.handle ?? ''} · {cap((me?.role ?? 'owner').replace('_', ' '))}</small></div></div>
        <p className="madeby side-madeby">{MADE_BY.crafted}</p>
      </aside>
      {hp('person') ? <MemberDrawer id={hp('person')!} close={() => setHp('person', null)} /> : null}
      <main id="main-content" tabIndex={-1}>
        {(l => l ? <div className={'envbar ' + l.tone} role="note">{l.text}</div> : null)(envLine(health.data, !!health.error))}
        <header className="top">
          <button className="iconbtn menubtn" onClick={() => setNavOpen(o => !o)} aria-label="Open menu" aria-expanded={navOpen}><Icon name="menu" size={18} /></button>
          <div className="toptitle"><small className="crumb"><a href="#/dashboard">Admin</a> / {n20 ? sectionOf(slug) : groupOf(slug)} / {title}</small><h1>{title} {slug !== 'learn' ? <a className="small helplink" href={'#/learn/' + slug} title="How to use this page" aria-label={`Help for ${title}`}>Help</a> : null}</h1></div>
          <div className="row topactions"><form className="search topsearch" onSubmit={e => { e.preventDefault(); location.hash = '#/search?q=' + encodeURIComponent(tq.trim()); }}><Icon name="search" size={16} /><input value={tq} onChange={e => setTq(e.target.value)} placeholder="Search settings, pages, people, ads" aria-label="Search settings, pages, people and ads" /></form>
            <span className={'env ' + (health.data?.ok ? 'live' : health.error ? 'down' : '')} title={API_URL}>{health.data?.ok ? `${health.data.environment === 'live' ? 'Live server' : 'Test server'} · v${health.data.version}` : health.error ? 'API unreachable' : 'Connecting…'}</span>
            <ReportFiles /><LookPicker />
            <button className="btn sm ghost" onClick={() => setSession(null)}>Sign out</button></div>
        </header>
        <div className="content" onInput={() => { typed.current = true; }}><LostLine held={held} openAgain={openAgain} />{closedNote(slug, sectionOf(slug), mp.data?.closed) && <p className="notready" role="note"><Icon name="key" size={16} /><span>{closedNote(slug, sectionOf(slug), mp.data?.closed)}</span></p>}<div className="pagehead">{!NO_WHY.includes(slug) && HELP[slug] ? <p className="pagewhy">{HELP[slug]}{NEXT[slug] ? <span> {NEXT[slug]}</span> : null}</p> : <span />}<PageFresh reads={reads} /><div id={PAGE_ACTIONS_ID} className="row pageacts" /></div>{REPORT_PAGES.includes(slug) ? <p className="small muted reportnote">{REPORT_NOTE}</p> : null}<PermCtx.Provider value={mp.data}>{mp.error ? <ApiErr msg={mp.error} retry={mp.reload} /> : !mp.data ? <p className="loading">Loading your permissions…</p>
          : can(slug) ? <>{['announcements', 'boosts', 'promocentre', 'promos'].includes(slug) ? <ContentApprovals /> : null}<PageGuard at={`${slug} ${afresh}`}><Suspense fallback={<Card><p className="muted">Loading…</p></Card>}><ReadsCtx.Provider value={reads}><View key={afresh} /></ReadsCtx.Provider></Suspense></PageGuard><HiddenParts /></> : <Card title="No access"><p className="muted">Your role ({mp.data.role.replace(/_/g, ' ')}) doesn't include <code>{PAGE_PERM[slug]?.split('|').join(' or ')}</code>. Ask the owner to grant it in the Roles and permissions.</p></Card>}</PermCtx.Provider></div>
      </main>
      {mp.data ? <ExportTray /> : null}
      {mp.data?.perms.includes('config.read') ? <FindHelper canTeach={mp.data.perms.includes('config.write')} page={k => { const p = PAGES.find(x => x[0] === k); return p && !HIDDEN_PAGES.includes(k) && !hid.includes(k) ? { name: p[1], place: n20 ? sectionOf(k).replace(/^\d+ /, '') : groupOf(k), locked: !can(k) } : null; }} /> : null}
      {toastMsg && <div className={'toast' + (toastMsg.startsWith('Error') ? ' bad' : '')} role="status"><Icon name={toastMsg.startsWith('Error') ? 'x' : 'check'} size={16} />{toastMsg}</div>}
    </div>
  </ToastCtx.Provider></RouteCtx.Provider>;
}

/* ===================== Content & trust (v5): CMS pages, blog/news, reviews, Speak Up ===================== */
type PageItem = Record<string, string>;
type PageRow = { slug: string; module: 'glow' | 'hush' | 'both'; kind: string; title: string; summary: string; body: string; coverUrl: string | null;
  itemsKind: 'faq' | 'links' | 'contacts' | null; items: PageItem[]; published: boolean; order: number; updatedAt?: number; version?: number; updatedBy?: string; publishAt?: number | null };
type PageVersionRow = { version: number; at: number; by: string; note: string; snapshot: Omit<PageRow, 'slug'> };
const NEW_PAGE = (kind: string): PageRow => ({ slug: '', module: 'both', kind, title: '', summary: '', body: '# Title\nWrite something people actually want to read.', coverUrl: null,
  itemsKind: kind === 'faq' ? 'faq' : kind === 'links' ? 'links' : null, items: [], published: false, order: 0 });
const MODULE_LABEL: Record<string, string> = { glow: 'Glow', hush: 'Hush', both: 'Both' };
const ITEM_FIELDS: Record<string, [string, string][]> = { faq: [['q', 'Question'], ['a', 'Answer']], links: [['label', 'Label'], ['url', 'https://…'], ['platform', 'android | ios | web | other'], ['note', 'Note']],
  contacts: [['label', 'Label'], ['value', 'Value'], ['type', 'email | phone | url | ticket']] };
const ITEM_BLANK: Record<string, PageItem> = { faq: { q: '', a: '' }, links: { label: '', url: '', platform: 'web', note: '' }, contacts: { label: '', value: '', type: 'email' } };

/** The same tiny markdown the apps render: # h1, ## h2, - bullets, **bold**, [text](url). Built as elements — never innerHTML. */
function mdInline(s: string, k: string): ReactNode[] {
  const out: ReactNode[] = []; const re = /\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)/g; let last = 0; let m: RegExpExecArray | null; let i = 0;
  while ((m = re.exec(s))) {
    if (m.index > last) out.push(s.slice(last, m.index));
    out.push(m[1] !== undefined ? <b key={k + i++}>{m[1]}</b> : <a key={k + i++} className="link" href={/^(https?:\/\/|\/)/.test(m[3]) ? m[3] : '#'} target="_blank" rel="noreferrer">{m[2]}</a>);
    last = re.lastIndex;
  }
  if (last < s.length) out.push(s.slice(last));
  return out;
}
function Markdown({ text }: { text: string }) {
  const blocks: ReactNode[] = []; let list: string[] = []; let para: string[] = [];
  const flush = () => {
    if (list.length) { const l = list; blocks.push(<ul key={'u' + blocks.length}>{l.map((x, i) => <li key={i}>{mdInline(x, 'l' + i)}</li>)}</ul>); list = []; }
    if (para.length) { blocks.push(<p key={'p' + blocks.length}>{mdInline(para.join(' '), 'p' + blocks.length)}</p>); para = []; }
  };
  for (const raw of text.split('\n')) {
    const line = raw.trimEnd();
    if (!line.trim()) { flush(); continue; }
    if (line.startsWith('## ')) { flush(); blocks.push(<h3 key={'h' + blocks.length}>{mdInline(line.slice(3), 'h')}</h3>); }
    else if (line.startsWith('# ')) { flush(); blocks.push(<h2 key={'h' + blocks.length}>{mdInline(line.slice(2), 'h')}</h2>); }
    else if (/^[-*] /.test(line)) { if (para.length) { const p = para; para = []; blocks.push(<p key={'p' + blocks.length}>{mdInline(p.join(' '), 'q')}</p>); } list.push(line.slice(2)); }
    else { if (list.length) flush(); para.push(line.trim()); }
  }
  flush();
  return <div className="md">{blocks}</div>;
}
function PagePreview({ p }: { p: PageRow }) {
  return <div className={'pgprev mod-' + p.module}>
    <div className="pgprev-h"><span className="pc-label">{p.kind === 'blog' ? (p.module === 'hush' ? 'Hush Notes' : 'The Loopdown') : p.kind === 'news' ? 'Fresh Wire' : MODULE_LABEL[p.module]}</span>
      {!p.published && <Pill tone="amber">draft</Pill>}</div>
    {p.summary && <p className="muted small">{p.summary}</p>}
    <Markdown text={p.body} />
    {p.itemsKind === 'faq' && <div className="faq">{p.items.map((x, i) => <details key={i} open={i === 0}><summary>{x.q || 'Question'}</summary><p>{x.a}</p></details>)}</div>}
    {p.itemsKind === 'links' && <div className="plinks">{p.items.map((x, i) => <div key={i} className="plink"><Pill tone={x.url ? 'violet' : 'gray'}>{x.platform}</Pill><b>{x.label}</b><small>{x.url || x.note || 'no link'}</small></div>)}</div>}
    {p.itemsKind === 'contacts' && <div className="plinks">{p.items.map((x, i) => <div key={i} className="plink"><Pill tone="violet">{x.type}</Pill><b>{x.label}</b><small>{x.value}</small></div>)}</div>}
  </div>;
}
function ItemsEditor({ kind, items, set }: { kind: string; items: PageItem[]; set: (v: PageItem[]) => void }) {
  const fields = ITEM_FIELDS[kind];
  const upd = (i: number, k: string, v: string) => set(items.map((x, j) => j === i ? { ...x, [k]: v } : x));
  const move = (i: number, d: number) => { const n = [...items]; const [x] = n.splice(i, 1); n.splice(Math.max(0, Math.min(n.length, i + d)), 0, x); set(n); };
  return <div className="items">
    {items.map((x, i) => <div key={i} className={'itemrow ik-' + kind}>
      <span className="num muted">{i + 1}</span>
      <div className="itemf">{fields.map(([k, ph]) => k === 'a' ? <textarea key={k} rows={2} aria-label={ph} placeholder={ph} value={x[k] ?? ''} onChange={e => upd(i, k, e.target.value)} />
        : (k === 'platform' || k === 'type') ? <select key={k} aria-label={k} value={x[k]} onChange={e => upd(i, k, e.target.value)}>{ph.split(' | ').map(o => <option key={o} value={o}>{codeWord(o)}</option>)}</select>
        : <input key={k} aria-label={ph} placeholder={ph} className={k === 'url' ? 'mono' : ''} value={x[k] ?? ''} onChange={e => upd(i, k, e.target.value)} />)}</div>
      <div className="itemctl"><button className="btn sm ghost" title="Move up" aria-label="Move up" disabled={!i} onClick={() => move(i, -1)}><Icon name="up" size={12} /></button><button className="btn sm ghost" title="Move down" aria-label="Move down" disabled={i === items.length - 1} onClick={() => move(i, 1)}><Icon name="down" size={12} /></button>
        <button className="btn sm danger" title="Remove" aria-label="Remove" onClick={() => set(items.filter((_, j) => j !== i))}><Icon name="x" size={12} /></button></div>
    </div>)}
    <button className="btn sm ghost" onClick={() => set([...items, { ...ITEM_BLANK[kind] }])}><Icon name="t-plus" size={14} />Add {kind === 'faq' ? 'question' : kind === 'links' ? 'link' : 'contact'}</button>
  </div>;
}

/** A config-base feature switch (mirrors the Promos page pattern). */
function useFeatureSwitches() {
  const layers = useApi<LayersRes>('/admin/config/layers');
  const { run, busy } = useAct();
  const reg = useApi<RegRow[]>('/admin/features/registry');
  const base = layers.data?.layers.base ?? {};
  const on = (k: string) => featureOn(base.features?.[k], k, reg.data);     // unset = the registry default, never assumed ON (R94 J3v2)
  // Admin Manager V2: a sensitive switch asks for a reason first; the reason goes with the save (?why=) and into the audit line.
  const v2 = layers.data?.layers.base?.features?.adminLayoutV2 === true;
  const flip = async (k: string, label: string) => {
    let why = '';
    const sens = reg.data?.find(x => x.key === k)?.sensitivity;
    if (v2 && sens && sens !== 'normal') { const r = await ask(`Why change “${label}” for everyone? (kept in the audit log)`); if (!r || r.trim().length < 3) return; why = r.trim().slice(0, 300); }   // the server caps the reason at 300
    run(() => api(`/admin/config/base${why ? '?why=' + encodeURIComponent(why) : ''}`, { method: 'PUT', body: { ...base, features: { ...(base.features ?? {}), [k]: !on(k) } } }), `${label} ${on(k) ? 'switched off' : 'switched on'} for everyone`, layers.reload);
  };
  const sw = (k: string, label: string) => <span className="row fsw"><span className="small muted">{label}</span><Toggle label={label} on={on(k)} onClick={() => flip(k, label)} disabled={busy || !layers.data || !reg.data} /></span>;
  return { layers, on, sw, base };
}

function PageEditor({ kinds, reload, close, rows }: { kinds: string[]; reload: () => void; close: () => void; rows: PageRow[] }) {
  const editId = hp('edit')!;
  const isNew = editId === 'new' || editId.startsWith('new:');
  const [d, setD] = useState<PageRow | null>(null);
  const [note, setNote] = useState('');
  const [later, setLater] = useState('');
  const vs = useApi<PageVersionRow[]>(isNew ? null : `/pages/${editId}/versions`);
  const { run, busy } = useAct();
  useEffect(() => { if (isNew) setD(NEW_PAGE(editId.split(':')[1] ?? kinds[0])); else { const x = rows.find(p => p.slug === editId); setD(x ? clone2(x) : null); } setNote(''); }, [editId, rows]);
  if (!d) return <Card><p className="empty">No page “{editId}”.</p></Card>;
  const set = (p: Partial<PageRow>) => setD(x => x && { ...x, ...p });
  const orig = rows.find(p => p.slug === d.slug);
  const dirty = !orig || JSON.stringify({ ...orig, updatedAt: 0, version: 0, updatedBy: '' }) !== JSON.stringify({ ...d, updatedAt: 0, version: 0, updatedBy: '' });
  const after = () => { reload(); vs.reload(); };
  const plan = (at: number | null) => run(() => api(`/admin/pages/${d.slug}/later`, { method: 'POST', body: { at } }), at ? 'It will be published at that time' : 'No time is set any more', () => { setLater(''); after(); });
  const save = () => run(() => isNew ? api<PageRow>('/admin/pages', { method: 'POST', body: d })
    : api<PageRow>(`/admin/pages/${d.slug}`, { method: 'PATCH', body: { module: d.module, kind: d.kind, title: d.title, summary: d.summary, body: d.body, coverUrl: d.coverUrl, itemsKind: d.itemsKind, items: d.items, order: d.order, note } }),
    isNew ? 'Page created' : 'Saved as a new version', r => { after(); setNote(''); if (isNew) setHp('edit', r.slug); });
  const publish = () => run(() => api(`/admin/pages/${d.slug}/publish`, { method: 'POST', body: { published: !orig!.published } }), orig!.published ? 'Unpublished — hidden from the apps' : 'Published — live in the apps', after);
  return <>
    <div className="grid g1-2">
      <Card title={isNew ? 'New page' : `Edit · ${orig?.title}`} className="peditor pgeditor" extra={!isNew ? <div className="row"><Pill tone="gray">v{orig?.version}</Pill><span className="small muted">Published</span>
        <Toggle label="Published" on={!!orig?.published} onClick={publish} disabled={busy} /></div> : undefined}>
        <div className="fgrid">
          <label><span className="lbl">Slug</span><input className="mono" aria-label="slug" disabled={!isNew} value={d.slug} onChange={e => set({ slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '-') })} placeholder="house-rules" /></label>
          <label><span className="lbl">Module</span><select aria-label="module" value={d.module} onChange={e => set({ module: e.target.value as PageRow['module'] })}>{(['glow', 'hush', 'both'] as const).map(m => <option key={m} value={m}>{MODULE_LABEL[m]}</option>)}</select></label>
          <label><span className="lbl">Kind</span><select aria-label="kind" value={d.kind} onChange={e => set({ kind: e.target.value, itemsKind: e.target.value === 'faq' ? 'faq' : e.target.value === 'links' ? 'links' : d.itemsKind })}>{kinds.map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select></label>
          <label><span className="lbl">Order</span><input type="number" aria-label="order" value={d.order} onChange={e => set({ order: Math.trunc(+e.target.value) })} /></label>
        </div>
        <span className="lbl">Title</span><input className="wide" aria-label="title" maxLength={160} value={d.title} onChange={e => set({ title: e.target.value })} />
        <span className="lbl">Summary</span><input className="wide" aria-label="summary" maxLength={400} value={d.summary} onChange={e => set({ summary: e.target.value })} />
        <span className="lbl">Body <small className="inl">— # heading · ## subheading · - bullet · **bold** · [text](https://…)</small></span>
        <textarea className="mdsrc" rows={14} aria-label="body" value={d.body} onChange={e => set({ body: e.target.value })} />
        {!kinds.includes('blog') && <>
          <span className="lbl">Items</span>
          <div className="row"><select aria-label="items kind" value={d.itemsKind ?? ''} onChange={e => set({ itemsKind: (e.target.value || null) as PageRow['itemsKind'], items: e.target.value === d.itemsKind ? d.items : [] })}>
            <option value="">No items</option><option value="faq">FAQ (question & answer)</option><option value="links">Links (app stores, web)</option><option value="contacts">Contacts (email, phone, ticket)</option></select></div>
          {d.itemsKind && <ItemsEditor kind={d.itemsKind} items={d.items} set={items => set({ items })} />}</>}
        {!isNew && !orig?.published && <><span className="lbl">Publish at a chosen time (India time, optional)</span><div className="row">{orig?.publishAt ? <><span className="small">Public from {when(orig.publishAt)}, with the words saved by then.</span><button className="btn sm ghost" disabled={busy} onClick={() => plan(null)}>Don’t publish then</button></>
          : <><input type="datetime-local" aria-label="publish at" value={later} onChange={e => setLater(e.target.value)} /><button className="btn sm" disabled={busy || !later} onClick={() => plan(Date.parse(later + ':00+05:30'))}>Set the time</button></>}</div></>}
        {!isNew && <><span className="lbl">Change note (shows in version history)</span><input className="wide" aria-label="change note" maxLength={200} value={note} onChange={e => setNote(e.target.value)} placeholder="e.g. Updated helpline numbers" /></>}
        <div className="row end mt">{!isNew && <button className="btn sm danger" disabled={busy} onClick={async () => await sure(`Delete “${d.title}” and its history?`) && run(() => api(`/admin/pages/${d.slug}`, { method: 'DELETE' }), 'Page deleted', () => { reload(); close(); })}>Delete</button>}
          <button className="btn sm ghost" onClick={close}>Close</button>
          <button className="btn sm prism" disabled={busy || !dirty || !d.title.trim() || (isNew && d.slug.length < 3)} onClick={save}>{isNew ? 'Create page' : 'Save new version'}</button></div>
      </Card>
      <Card title="Live preview" extra={<span className="muted small">as the apps render it</span>}><PagePreview p={d} /></Card>
    </div>
    {!isNew && <Card title="Version history" className="vhist" extra={<span className="muted small">Restore creates a new version — history is never rewritten</span>}>
      {vs.error ? <ApiErr msg={vs.error} retry={vs.reload} /> : !vs.data ? <p className="loading">Loading…</p> :
        <table><thead><tr><th>Version</th><th>When</th><th>By</th><th>Note</th><th>Title</th><th /></tr></thead><tbody>
          {vs.data.map(v => <tr key={v.version}><td><b className="num">v{v.version}</b> {v.version === orig?.version && <Pill tone="mint">current</Pill>}</td><td className="muted">{when(v.at)}</td><td className="mono">{v.by}</td>
            <td>{v.note || <span className="muted">—</span>}</td><td className="small">{v.snapshot.title}</td>
            <td className="r">{v.version !== orig?.version && <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/pages/${d.slug}/restore`, { method: 'POST', body: { version: v.version } }), `Restored v${v.version} as a new version`, after)}>Restore</button>}</td></tr>)}
        </tbody></table>}
    </Card>}
  </>;
}

function PageList({ kinds, title, intro, extra }: { kinds: string[]; title: string; intro: ReactNode; extra?: ReactNode }) {
  const list = useApi<PageRow[]>('/admin/pages');
  const [mod, setMod] = useState<'all' | 'glow' | 'hush' | 'both'>((hp('module') as 'glow') ?? 'all');
  const [kind, setKind] = useState(hp('kind') ?? '');
  const edit = hp('edit');
  const open = (id: string | null) => setHp('edit', id);
  return <Gate rs={[list]}>{() => {
    const rows = list.data!.filter(p => kinds.includes(p.kind) && (mod === 'all' || p.module === mod || (mod !== 'both' && p.module === 'both')) && (!kind || p.kind === kind));
    return <>
      <Card title={title} extra={<div className="row"><Fresh r={list} />{extra}<PageActions><button className="btn sm prism" onClick={() => open('new:' + (kind || kinds[0]))}><Icon name="t-plus" size={14} />New page</button></PageActions></div>}>
        <p className="note">{intro}</p>
        <div className="row mb"><Tabs v={mod} set={setMod} opts={[['all', 'All modules'], ['glow', 'Glow'], ['hush', 'Hush'], ['both', 'Both only']]} />
          <select aria-label="kind filter" value={kind} onChange={e => setKind(e.target.value)}><option value="">All kinds</option>{kinds.map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select>
          <span className="muted small">{rows.length} of {list.data!.filter(p => kinds.includes(p.kind)).length}</span></div>
        <SavedFilterBar table={`pages-${kinds[0]}`} f={{ module: [mod, v => setMod(v as typeof mod), 'all'], kind: [kind, setKind] }} />
        <table><thead><tr><th>Page</th><th>Module</th><th>Kind</th><th className="c">Order</th><th>Version</th><th>Updated</th><th>Status</th><th /></tr></thead><tbody>
          {rows.map(p => <tr key={p.slug} className={(p.published ? '' : 'dim') + (edit === p.slug ? ' sel' : '')}>
            <td><button className="linkrow" onClick={() => open(p.slug)}><b>{p.title}</b><small className="mono">/{p.slug}</small></button></td>
            <td><Pill tone={p.module === 'both' ? 'gray' : 'violet'}>{MODULE_LABEL[p.module]}</Pill></td><td><span className="tag">{codeWord(p.kind)}{p.itemsKind && p.itemsKind !== p.kind ? ' + ' + p.itemsKind : ''}</span></td>
            <td className="c num">{p.order}</td><td className="num">v{p.version}</td><td className="muted small">{when(p.updatedAt!)}<br />{p.updatedBy}</td>
            <td>{p.published ? <Pill tone="mint">published</Pill> : <Pill tone="amber">{p.publishAt ? `from ${when(p.publishAt)}` : 'draft'}</Pill>}</td>
            <td className="r"><button className="btn sm ghost" onClick={() => open(p.slug)}>Edit</button></td></tr>)}
          {!rows.length && <tr><td colSpan={8} className="empty">Nothing here yet.</td></tr>}
        </tbody></table>
      </Card>
      {edit && <PageEditor kinds={kinds} rows={list.data!} reload={list.reload} close={() => open(null)} />}
    </>;
  }}</Gate>;
}
function PagesPage() {
  const f = useFeatureSwitches();
  return <PageList kinds={['page', 'faq', 'guide', 'links']} title="Pages" extra={f.sw('appLinks', 'Get the Apps')}
    intro={<>Help Hub, Hit Us Up, House Rules, Privacy Promise, Data Receipt, Our Story, SOS Lane, Glow/Hush Guides and Get the Apps. Only <b>published</b> pages reach the apps (<code>GET /pages?module=</code>); “Both” pages show in Glow and Hush. Every save keeps a version you can restore.</>} />;
}
function BlogPage() {
  const f = useFeatureSwitches();
  return <PageList kinds={['blog', 'news']} title="The Loopdown · Hush Notes · Fresh Wire" extra={<>{f.sw('blog', 'Blog')}{f.sw('news', 'News')}</>}
    intro={<>Blog posts are <b>The Loopdown</b> in Glow and <b>Hush Notes</b> in Hush; news is <b>Fresh Wire</b>. Switch Blog or News off and people no longer see those articles.</>} />;
}

const REVIEW_NAME = { vouch: 'Vouch', product: 'Real Talk', partner: 'Compared product' };
type ReviewRow = { id: string; type: 'vouch' | 'product' | 'partner'; targetId: string; targetLabel: string; rating: number; text: string; context: string | null; verifiedPurchase: boolean; at: number; status: 'visible' | 'hidden'; author: { handle: string; name: string } | null };
const stars = (n: number) => <span className="stars" aria-label={`${n} of 5`}>{[1, 2, 3, 4, 5].map(i => <i key={i} className={i <= n ? 'on' : ''} />)}</span>;
function ReviewsPage() {
  const [type, setType] = useState<'' | 'vouch' | 'product' | 'partner'>((hp('type') as 'vouch') ?? '');
  const [status, setStatus] = useState(hp('status') ?? '');
  const r = useApi<ReviewRow[]>(`/admin/reviews?${type ? 'type=' + type + '&' : ''}${status ? 'status=' + status : ''}`);
  const may = useMay(); const money = useApi<MoneySettings>(may('finance.read') ? '/admin/money/settings' : null);
  const f = useFeatureSwitches();
  const { run, busy } = useAct();
  const storeOn = !!(money.data?.money && money.data?.store);
  return <>
    <Card title="Feature switches" extra={<LivePill />}>
      <div className="fswgrid">
        <div><b>Reviews</b><small>The main switch for everything about reviews.</small>{f.sw('reviews', 'Reviews')}</div>
        <div><b>Vouches</b><small>Creator / collab reviews. Only people who are friends, collabed on a Drop, or bought from the creator can vouch.</small>{f.sw('vouches', 'Vouches')}</div>
        <div><b>Real Talk</b><small>Product reviews from verified buyers (paid orders) and free-product claimers. {!storeOn && <b className="red">Stash is off in Money switches, so Real Talk is off too.</b>}</small>{f.sw('productReviews', 'Real Talk')}</div>
      </div>
      <p className="note">When a switch is off, the apps hide that part and the server refuses it.</p>
    </Card>
    <Card title="Moderation queue" extra={<div className="row"><Tabs v={type} set={setType} opts={[['', 'All'], ['vouch', 'Vouches'], ['product', 'Real Talk'], ['partner', 'Compared products']]} />
      <select aria-label="status filter" value={status} onChange={e => setStatus(e.target.value)}><option value="">Any status</option><option value="visible">Visible</option><option value="hidden">Hidden</option></select></div>}>
      <SavedFilterBar table="reviews" f={{ type: [type, v => setType(v as typeof type)], status: [status, setStatus] }} />
      <Gate rs={[r]}>{() => <Many ids={r.data!.map(x => x.id)} name={id => { const x = r.data!.find(y => y.id === id); return x ? `${x.targetLabel}: ${x.text || 'no text'}`.slice(0, 90) : id; }} done={r.reload} acts={[
        ...([['hidden', 'Hide'], ['visible', 'Show']] as const).map(([status, n]) => ({ key: status, name: n, plain: true, no: (id: string) => r.data!.find(x => x.id === id)?.status === status ? 'Already so' : null, each: (id: string) => api(`/admin/reviews/${id}`, { method: 'PATCH', body: { status } }) })),
        { key: 'del', name: 'Delete', danger: true, plain: true, note: 'Deleted for good. Hide them instead if you may want them back.', each: id => api(`/admin/reviews/${id}`, { method: 'DELETE' }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Review</th><th>About</th><th>Rating</th><th>By</th><th>When</th><th>Status</th><th /></tr></thead><tbody>
        {r.data!.map(x => <tr key={x.id} className={x.status === 'hidden' ? 'dim' : ''}><PickRow p={pk} id={x.id} name={x.targetLabel} />
          <td className="rvtext"><span className="row"><Pill tone={x.type === 'vouch' ? 'violet' : 'gray'}>{REVIEW_NAME[x.type]}</Pill>{x.context && <span className="tag">{x.context}</span>}{x.verifiedPurchase && <Pill tone="mint">verified buyer</Pill>}</span><small>{x.text || <i>no text</i>}</small></td>
          <td className="small"><b>{x.targetLabel}</b><br /><span className="mono muted">{x.targetId}</span></td><td>{stars(x.rating)}</td>
          <td className="mono small">{x.author?.handle}</td><td className="muted small">{when(x.at)}</td>
          <td>{x.status === 'visible' ? <Pill tone="mint">visible</Pill> : <Pill tone="red">hidden</Pill>}</td>
          <td className="r nowrap"><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/reviews/${x.id}`, { method: 'PATCH', body: { status: x.status === 'visible' ? 'hidden' : 'visible' } }), x.status === 'visible' ? 'Review hidden' : 'Review shown', r.reload)}>{x.status === 'visible' ? 'Hide' : 'Show'}</button>
            <button className="btn sm danger" disabled={busy} onClick={async () => await sure('Delete this review for good?') && run(() => api(`/admin/reviews/${x.id}`, { method: 'DELETE' }), 'Review deleted', r.reload)}>Delete</button></td></tr>)}
        {!r.data!.length && <tr><td colSpan={7} className="empty">No reviews match.</td></tr>}
      </tbody></table>}</Many>}</Gate>
    </Card>
  </>;
}

type TicketRow = { id: string; ticket: string; category: string; targetType: string; targetId: string | null; details: string; evidence: string[]; priority: 'urgent' | 'high' | 'normal'; status: string; at: number; updatedAt: number;
  reporter: { id: string; handle: string; name: string } | null; target: { label: string; userId: string; [k: string]: unknown } | null;
  history: { at: number; by: string; status: string | null; note?: string | null; action?: string | null; result?: string | null; public?: string | null }[]; sla?: TicketSla };
type TicketList = { items: TicketRow[]; counts: Record<string, number>; urgentOpen: number; overdue?: number };
/** IT Rules 2021 grievance timers from the API (ack 24h; resolve 7d, removal 36h, intimate imagery 2h, legal orders 3h). */
type TicketSla = { ackDueAt: number; ackAt: number | null; resolveDueAt: number; resolvedAt: number | null; ackOverdue: boolean; resolveOverdue: boolean; windowHours: number };
const slaLate = (t: TicketRow) => !!t.sla && !['actioned', 'closed'].includes(t.status) && (t.sla.ackOverdue || t.sla.resolveOverdue);
const SU_CATS = ['harassment', 'violation', 'complaint', 'collab_dispute', 'scam', 'impersonation', 'self_harm', 'grievance', 'intimate_imagery', 'deepfake', 'child_safety', 'legal_order', 'account_recovery', 'other'];
const PRI_TONE: Record<string, string> = { urgent: 'red', high: 'amber', normal: 'gray' };
const SU_STATUS_TONE: Record<string, string> = { open: 'amber', reviewing: 'violet', actioned: 'mint', closed: 'gray' };
const nice = (s: string) => s.replace('_', ' ');
const SU_OTHER: Record<string, string> = { assigned: 'Given to somebody', waiting: 'Waiting for the person', internal: 'Being looked at inside', escalated: 'Passed on', reopened: 'Opened again' };      // the Vibe Desk sets these; they are open too
function SpeakUpPage() {
  const [st, setSt] = useState(hp('status') ?? ''); const [cat, setCat] = useState(hp('category') ?? ''); const [pri, setPri] = useState(hp('priority') ?? ''); const [late, setLate] = useState(hp('overdue') === '1');
  const q = useApi<TicketList>(`/admin/speakup?${st ? 'status=' + st + '&' : ''}${cat ? 'category=' + cat + '&' : ''}${late ? 'overdue=true&' : ''}${pri ? 'priority=' + pri : ''}`);
  const f = useFeatureSwitches();
  const openId = hp('open');
  return <>
    <Card title="Speak Up desk" extra={<div className="row"><Fresh r={q} />{f.sw('speakUp', 'Speak Up')}</div>}>
      <p className="note">Reports and tickets from the apps (and the Hit Us Up form). <b>Self-harm</b> or anything marked urgent lands as <b>urgent</b> and the reporter is shown SOS Lane (112 · 1930 · 181) right away. Every status change or action is kept in the history and sends the reporter a notice.</p>
      {q.data && <div className="kpis k5 su"><Kpi label="Urgent & open" value={String(q.data.urgentOpen)} tone={q.data.urgentOpen ? 'bad' : 'good'} sub={q.data.urgentOpen ? 'Handle these first' : 'All clear'} />
        {(['open', 'reviewing', 'actioned', 'closed'] as const).map(s => <Kpi key={s} label={cap(s)} value={String(q.data!.counts[s] ?? 0)} />)}<Kpi label="Other open" value={String(Object.keys(SU_OTHER).reduce((n, s) => n + (q.data!.counts[s] ?? 0), 0))} /></div>}
      <div className="row mt"><select aria-label="priority filter" value={pri} onChange={e => setPri(e.target.value)}><option value="">Any priority</option>{['urgent', 'high', 'normal'].map(x => <option key={x} value={x}>{cap(x)}</option>)}</select>
        <select aria-label="category filter" value={cat} onChange={e => setCat(e.target.value)}><option value="">Any category</option>{SU_CATS.map(x => <option key={x} value={x}>{nice(x)}</option>)}</select>
        <select aria-label="status filter" value={st} onChange={e => setSt(e.target.value)}><option value="">Any status</option>{['open', 'reviewing', ...Object.keys(SU_OTHER), 'actioned', 'closed'].map(x => <option key={x} value={x}>{SU_OTHER[x] ?? cap(x)}</option>)}</select>
        <label className="row"><input type="checkbox" checked={late} onChange={e => setLate(e.target.checked)} /> Overdue only{q.data?.overdue ? <Pill tone="red">{q.data.overdue}</Pill> : null}</label></div>
      <SavedFilterBar table="speakup" f={{ status: [st, setSt], category: [cat, setCat], priority: [pri, setPri], overdue: [late ? 'yes' : '', v => setLate(!!v)] }} />
      <LegalOrderForm onDone={q.reload} />
      <p className="note">Grievance timers (IT Rules 2021): confirm within 24 hours, solve within 7 days · content-removal requests within 36 h · intimate or morphed imagery and impersonation within 2 h · court or government orders within 3 h (2026 amendment). The first staff update counts as the acknowledgement.</p>
    </Card>
    <Gate rs={[q]}>{() => <div className="grid sugrid">
      <Card title={`Queue · ${q.data!.items.length}`} className="suq">
        <div className="mlist">{q.data!.items.map(t => <button key={t.id} className={'sures' + (openId === t.id ? ' on' : '') + ' p-' + t.priority} onClick={() => setHp('open', t.id)}>
          <span className="row"><Pill tone={PRI_TONE[t.priority]}>{t.priority}</Pill><b className="mono">{t.ticket}</b><span className="tag">{nice(t.category)}</span>{slaLate(t) && <Pill tone="red">overdue</Pill>}<span className="grow" /><Pill tone={SU_STATUS_TONE[t.status]}>{t.status}</Pill></span>
          <small>{t.details}</small><small className="muted"><Who id={t.reporter?.id}>{t.reporter?.handle}</Who> · {when(t.at)}</small></button>)}
          {!q.data!.items.length && <p className="empty">No tickets match.</p>}</div>
      </Card>
      {openId ? <TicketDetail id={openId} reload={q.reload} /> : <Card><p className="empty">Pick a ticket from the queue.</p></Card>}
    </div>}</Gate>
  </>;
}
/** Court / government takedown order → urgent ticket with a 3-hour clock (IT Rules 2021 Rule 3(1)(d), amended 2026). */
function LegalOrderForm({ onDone }: { onDone: () => void }) {
  const { run, busy } = useAct();
  const [open, setOpen] = useState(false);
  const [v, setV] = useState({ authority: '', reference: '', orderDate: '', targetType: 'post', targetId: '', details: '' });
  const set = (k: keyof typeof v) => (e: { target: { value: string } }) => setV({ ...v, [k]: e.target.value });
  if (!open) return <div className="row mt"><button className="btn sm ghost" onClick={() => setOpen(true)}>Record a legal / government order</button></div>;
  const ok = v.authority.trim().length >= 3 && v.reference.trim().length >= 2 && /^\d{4}-\d{2}-\d{2}$/.test(v.orderDate) && v.targetId.trim();
  return <div className="mt"><span className="lbl">Legal order (3-hour deadline)</span>
    <div className="row"><input aria-label="issuing authority" placeholder="Authority (court, MeitY s69A, police cyber cell…)" value={v.authority} onChange={set('authority')} />
      <input aria-label="order reference" placeholder="Reference no." value={v.reference} onChange={set('reference')} />
      <input aria-label="order date" type="date" value={v.orderDate} onChange={set('orderDate')} /></div>
    <div className="row"><select aria-label="target type" value={v.targetType} onChange={set('targetType')}>{['post', 'user', 'message', 'product', 'hood'].map(x => <option key={x} value={x}>{cap(x)}</option>)}</select>
      <input aria-label="target id" placeholder="Target id" value={v.targetId} onChange={set('targetId')} />
      <input className="grow" aria-label="order details" placeholder="What the order asks for" value={v.details} onChange={set('details')} /></div>
    <div className="row end"><button className="btn sm ghost" onClick={() => setOpen(false)}>Cancel</button>
      <button className="btn sm prism" disabled={busy || !ok} onClick={() => run(() => api('/admin/speakup/legal-order', { method: 'POST', body: v }), 'Legal order recorded', () => { setOpen(false); onDone(); })}>Record order</button></div></div>;
}
/** Account recovery (vlq #127): after verifying identity offline, set the new sign-in email. Signs out everywhere; payouts pause 72 h. */
function RecoverForm({ uid, ticketId, done }: { uid: string; ticketId: string; done: () => void }) {
  const { run, busy } = useAct(); const [email, setEmail] = useState(''); const [note, setNote] = useState('');
  return <div className="banner"><b>Account recovery.</b> Verify identity first (video call, ID, details only the owner knows). Never ask for passwords or codes.
    <div className="row mt"><input aria-label="new sign-in email" placeholder="New sign-in email" value={email} onChange={e => setEmail(e.target.value)} />
      <input className="grow" aria-label="how identity was verified" placeholder="How you verified identity (kept in the audit log)" value={note} onChange={e => setNote(e.target.value)} />
      <button className="btn sm prism" disabled={busy || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || note.trim().length < 10}
        onClick={async () => await sure('Set this as the sign-in email and sign the account out everywhere?') && run(() => api(`/admin/users/${uid}/recover`, { method: 'POST', body: { newEmail: email.trim(), ticketId, note: note.trim() } }), 'Account recovered', done)}>Recover account</button></div></div>;
}
function TicketDetail({ id, reload }: { id: string; reload: () => void }) {
  const t = useApi<TicketRow>(`/admin/speakup/${id}`);
  const { run, busy } = useAct();
  const [note, setNote] = useState(''); const [msg, setMsg] = useState('');
  useEffect(() => { setNote(''); setMsg(''); }, [id]);
  return <Gate rs={[t]}>{() => {
    const x = t.data!;
    const send = (body: Record<string, unknown>, ok: string) => run(() => api(`/admin/speakup/${x.id}`, { method: 'PATCH', body: { ...body, note, message: msg } }), ok, () => { t.reload(); reload(); setNote(''); setMsg(''); });
    const flags = x.target ? Object.entries(x.target).filter(([k, v]) => !['label', 'userId'].includes(k) && v === true).map(([k]) => k) : [];
    return <Card title={`Ticket ${x.ticket}`} className="sudetail" extra={<div className="row"><Pill tone={PRI_TONE[x.priority]}>{x.priority}</Pill><Pill tone={SU_STATUS_TONE[x.status]}>{x.status}</Pill></div>}>
      {x.priority === 'urgent' && <div className="banner bad"><b>Urgent.</b> The reporter was shown SOS Lane (call 112 if in danger · 1930 cyber crime · 181 women helpline). Reply within the hour; if someone is at immediate risk, follow the escalation runbook.</div>}
      <div className="kv"><span>Category</span><b>{nice(x.category)}</b><span>Reporter</span><b className="mono"><Who id={x.reporter?.id}>{x.reporter?.handle}</Who> <small className="muted">{x.reporter?.name}</small></b>
        <span>Target</span><b>{x.targetType === 'none' ? <span className="muted">none (support ticket)</span> : <>{x.targetType} · <span className="mono">{x.targetId}</span>{x.target && <small className="muted">{x.target.label}</small>}{flags.map(fl => <Pill key={fl} tone="red">{fl}</Pill>)}</>}</b>
        <span>Filed</span><b>{when(x.at)}</b>
        {x.sla && <><span>Acknowledge by</span><b>{when(x.sla.ackDueAt)} {x.sla.ackAt ? <Pill tone={x.sla.ackOverdue ? 'amber' : 'mint'}>{x.sla.ackOverdue ? 'acknowledged late' : 'acknowledged'}</Pill> : x.sla.ackOverdue && <Pill tone="red">overdue</Pill>}</b>
          <span>Resolve by</span><b>{when(x.sla.resolveDueAt)} <small className="muted">({x.sla.windowHours >= 48 ? x.sla.windowHours / 24 + ' days' : x.sla.windowHours + ' h'} window)</small> {x.sla.resolvedAt ? <Pill tone={x.sla.resolveOverdue ? 'amber' : 'mint'}>{x.sla.resolveOverdue ? 'resolved late' : 'resolved'}</Pill> : x.sla.resolveOverdue && <Pill tone="red">overdue</Pill>}</b></>}</div>
      <span className="lbl">What happened</span><blockquote className="sudetails">{x.details}</blockquote>
      {!!x.evidence.length && <><span className="lbl">Evidence</span><div className="chips">{x.evidence.map(e => e.startsWith('/media/') ? <CaseFile key={e} url={`/admin/case-files/ticket/${x.id}/${e.slice(7)}`} label={e.slice(7)} /> : <a key={e} className="tag" href={e} target="_blank" rel="noreferrer noopener">{e}</a>)}</div></>}
      <span className="lbl">Status</span>
      <div className="row">{['open', 'reviewing', 'actioned', 'closed'].map(s => <button key={s} className={'btn sm ' + (x.status === s ? 'prism' : 'ghost')} aria-pressed={x.status === s} disabled={busy || x.status === s} onClick={() => send({ status: s }, `Status → ${s}`)}>{cap(s)}</button>)}</div>
      <span className="lbl">Actions on the target {!x.target && <small className="inl">— none available for this ticket</small>}</span>
      <div className="row"><button className="btn sm ghost" disabled={busy || !x.target} onClick={() => send({ action: 'warn' }, 'Warning sent')}>Warn user</button>
        <button className="btn sm ghost" disabled={busy || !x.target || x.targetType === 'user'} onClick={async () => await sure('Remove the reported content?') && send({ action: 'remove_content' }, 'Content removed')}>Remove content</button>
        <button className="btn sm danger" disabled={busy || !x.target} onClick={async () => await sure('Suspend the user behind this report? They are signed out everywhere.') && send({ action: 'suspend_user' }, 'User suspended')}>Suspend user</button></div>
      {x.category === 'account_recovery' && x.targetId && x.status !== 'actioned' && <RecoverForm uid={x.targetId} ticketId={x.id} done={() => { t.reload(); reload(); }} />}
      <span className="lbl">Internal note</span><textarea className="wide" rows={2} aria-label="internal note" value={note} onChange={e => setNote(e.target.value)} placeholder="Only staff see this" />
      <span className="lbl">Message to reporter (optional)</span><input className="wide" aria-label="message to reporter" maxLength={300} value={msg} onChange={e => setMsg(e.target.value)} placeholder="Defaults to a friendly status update" />
      <div className="row end mt"><button className="btn sm prism" disabled={busy || !note.trim()} onClick={() => send({}, 'Note added')}>Add note</button></div>
      <span className="lbl">History</span>
      <ol className="suhist">{[...x.history].reverse().map((h, i) => <li key={i}><small className="muted">{when(h.at)} · <span className="mono">{h.by}</span></small>
        <span>{h.status && <Pill tone={SU_STATUS_TONE[h.status] ?? 'gray'}>{h.status}</Pill>}{h.action && <Pill tone="red">{nice(h.action)}</Pill>}{h.result && <span className="mono small"> {h.result}</span>}</span>
        {h.note && <span className="small">Note: {h.note}</span>}{h.public && <span className="small muted">To reporter: “{h.public}”</span>}</li>)}</ol>
    </Card>;
  }}</Gate>;
}

/** Global-search groups for pages, reviews and Speak Up tickets. */
function useContentSearch(t: string) {
  const on = !!t;
  const pg = useApi<PageRow[]>(on ? '/admin/pages' : null);
  const rv = useApi<ReviewRow[]>(on ? '/admin/reviews' : null);
  const su = useApi<TicketList>(on ? '/admin/speakup' : null);
  const has = (...xs: (string | number | null | undefined)[]) => xs.join(' ').toLowerCase().includes(t) || matches(t, ...xs);   // task words, synonyms, one wrong letter (adminFind)
  if (!on) return [];
  type Row = { k: string; title: ReactNode; sub: ReactNode; tag?: ReactNode; href: string };
  const g: [string, string, Row[]][] = [
    ['Pages & posts', 'pages', (pg.data ?? []).filter(p => has(p.slug, p.title, p.summary, p.body, p.kind, ...p.items.flatMap(i => Object.values(i)))).slice(0, 10).map(p => ({ k: p.slug, title: p.title, sub: `/${p.slug} · ${p.kind} · ${MODULE_LABEL[p.module]} · v${p.version}`,
      tag: p.published ? <Pill tone="mint">published</Pill> : <Pill tone="amber">draft</Pill>, href: (['blog', 'news'].includes(p.kind) ? '#/blog?edit=' : '#/pages?edit=') + p.slug }))],
    ['Reviews', 'reviews', (rv.data ?? []).filter(r => has(r.text, r.targetLabel, r.author?.handle, REVIEW_NAME[r.type])).slice(0, 8).map(r => ({ k: r.id, title: `${REVIEW_NAME[r.type]} · ${r.targetLabel} · ${r.rating}/5`, sub: `${r.author?.handle} · ${r.text.slice(0, 80)}`,
      tag: r.status === 'hidden' ? <Pill tone="red">hidden</Pill> : undefined, href: '#/reviews' + (r.type ? '?type=' + r.type : '') }))],
    ['Speak Up tickets', 'speakup', (su.data?.items ?? []).filter(x => has(x.ticket, x.category, x.details, x.reporter?.handle, x.targetId, x.priority)).slice(0, 8).map(x => ({ k: x.id, title: `${x.ticket} · ${nice(x.category)}`, sub: `${x.reporter?.handle} · ${x.details.slice(0, 80)}`,
      tag: <Pill tone={PRI_TONE[x.priority]}>{x.priority}</Pill>, href: '#/speakup?open=' + x.id }))],
  ];
  return g;
}

GUIDES.push(
  { t: 'Publish House Rules', icon: 'pages', href: '#/pages?edit=house-rules', link: 'Open House Rules', steps: [
    <>House Rules and Privacy Promise ship as <b>drafts</b> with the header “Draft — review with your lawyer before launch”. Have counsel review the text first.</>,
    <>Open Pages → <b>House Rules</b>. Edit the body (simple markdown: <code>#</code>, <code>##</code>, <code>-</code>, <code>**bold**</code>, <code>[text](url)</code>) and check the live preview on the right.</>,
    <>Remove the draft header once approved, add a change note like “Lawyer-approved v1”, then <b>Save new version</b>.</>,
    <>Flip <b>Published</b> on (it’s already live in the seed — unpublish while you revise if needed). Apps read it from <code>GET /pages/house-rules</code>.</>,
    <>Made a mistake? <b>Version history</b> → Restore any earlier version; it’s saved as a new version, so the trail stays complete.</>] },
  { t: 'Handle an urgent report', icon: 'speakup', href: '#/speakup?priority=urgent', link: 'Open urgent tickets', steps: [
    <>Urgent tickets (self-harm, or the reporter ticked “urgent”) sit at the top of the Speak Up desk in red. The reporter already saw SOS Lane: <b>112</b> emergency, <b>1930</b> cyber crime, <b>181</b> women helpline.</>,
    <>Open the ticket, set status <b>Reviewing</b> — the reporter gets a “a real human is looking” notice.</>,
    <>Act on the target: <b>Warn user</b> (sends them a House Rules notice), <b>Remove content</b> (hides the Drop / message / product / Hood) or <b>Suspend user</b> (signs them out everywhere).</>,
    <>Add an internal note describing what you did and, if useful, a short message to the reporter. Set <b>Actioned</b> or <b>Closed</b>.</>,
    <>If someone may be in immediate danger, follow your escalation runbook and contact emergency services — the app can’t do that for you. Every step is in the Audit log.</>] },
);

/** Shared editor kit for pages in ./pages (read at render time, so the circular import is safe). */
export const KIT = { CaseFile, useLayerEditor, LayerBar, Gate, ApiErr, Card, Kpi, Bar, Pill, Toggle, Search, cfgMerge, useSettings, FEATURE_KEYS, FEATURE_DESC, SCREEN_KEYS, SCREEN_DESC };
