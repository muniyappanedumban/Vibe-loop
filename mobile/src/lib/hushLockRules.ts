/** Lock Hush (the person's own setting): which screens ask for the phone's unlock first. Pure (test/hushLock.test.ts). */
import { CHAT_SCREENS, texts } from './vaultRules';
/** Screens with messages, chat names, or a way to switch the lock off. test/hushLock.test.ts goes red for a new Hush screen that is in neither list. */
const ASKS: ReadonlySet<string> = new Set(['CallPlanNew', 'FileTransfer', ...CHAT_SCREENS, 'ChatSearch', 'Starred', 'ChatDecisions', 'NewChat', 'ShareToChat', 'DataUse', 'ChatSecurity', 'ChatBackup', 'MoveChats', 'CallLog', 'CallSummary', 'CallLinks', 'GlowMessages',
  'Friends', 'Vibes', 'TownRoom', 'HoodEvents', 'Channel', 'Channels', 'StatusView', 'MoodSettings', 'OldMoods', 'AllFiles', 'GroupInvites', 'Pacts', 'PrivacyCheckup', 'ChatGamesList', 'SharedBoard', 'ChatGameRoom', 'BizChatTools', 'BizApiPeople', 'BizInbox', 'BizInboxChat', 'HushBusiness', 'BizBroadcasts', 'BizShop', 'BizCatalogue', 'BizOrders', 'OrderProof', 'BizBook', 'GroupThread', 'SafetyNumber',
  // add-ons that list the person's chats or show what was written in one
  'RemindThem', 'MeetingNotes', 'MemoryJar', 'KindnessStreak', 'QuietReply', 'ConfessionBox', 'TimeZoneBoard', 'ReadLaterShelf', 'StudySprint', 'SharedBudget', 'VoteToPin', 'RecipeSwap', 'WorkoutPair',
  'PackingKits', 'MoodWeather', 'NightQuestion', 'LostFoundBoard', 'SharedNotesPad', 'GroupAnniversary', 'PollOfPlans', 'ExpenseCards', 'HouseRules', 'PlaceNoteDrop', 'CountdownTogether', 'WakeUpBuddy',
  'GratitudeRound', 'ChoreRotation', 'WatchQueue', 'SecretSanta', 'LendLog', 'HabitBuddies', 'TripPlanner', 'CheckInCircle', 'PlanBoard', 'BirthdayBuddy', 'RideRota', 'DecisionDice', 'GiftPool']);
/** Hush screens that open without the lock: nothing from a chat is on them, or somebody may need help fast (EmergencyCard, SilentCheck). */
export const OPEN_SCREENS: ReadonlySet<string> = new Set(['HushAbout', 'ElderMode', 'EmergencyCard', 'SilentCheck', 'FollowRequests', 'MyCode', 'StatusCompose', 'CreateTown', 'ChangeHandle', 'LanguageRegion', 'BubbleMojiGallery',
  'Accounts', 'LiveCamera', 'JoinCode', 'QrJoin', 'CallLinkOpen', 'RegionalHoods', 'PublicGroups']);
/** A call must be answerable from the lock screen. */
export const CALLS: ReadonlySet<string> = new Set(['Call', 'GroupCall']);
/** Named in ASKS, or any Hush… screen that isn't in the open list. */
export const asksByName = (screen: string): boolean => ASKS.has(screen) || (/^Hush/.test(screen) && !OPEN_SCREENS.has(screen));
/** Never asks, also when opened for a chat. */
const HELP: ReadonlySet<string> = new Set(['EmergencyCard', 'SilentCheck']);
export const lockCovers = (screen: string, params: unknown): boolean => !CALLS.has(screen) && !HELP.has(screen) && (asksByName(screen) || texts(params).some(t => /^cv_/.test(t)));
/** set: the setting as the server says it, null while it isn't loaded. saved: as this phone remembers it, undefined while that is being read, null: never known.
 *  Not known is never "off": it waits for the server, and asks if that fails. */
export function lockState(o: { set: boolean | null; saved: boolean | null | undefined; tried: boolean; unlocked: boolean }): 'open' | 'wait' | 'ask' {
  if (o.unlocked) return 'open';
  const on = o.set ?? (o.saved === undefined ? null : o.saved);
  return on === false ? 'open' : on === true ? 'ask' : o.saved === undefined || !o.tried ? 'wait' : 'ask';
}
/** Opened because the server says the lock is off: it stays open, so switching it on doesn't lock the person out of the screen they are on.
 *  Opened only by what this phone remembers: the server's answer still decides. */
export const staysOpen = (set: boolean | null): boolean => set === false;
