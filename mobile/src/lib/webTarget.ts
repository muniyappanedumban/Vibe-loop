// What a web address (/app/?s=<Screen>&…) may open. Anyone can send someone such a link, so this is an allow-list with checked params,
// and it includes the outside-link list in incoming.ts. Never calls, camera, Zaps, payouts, account or security screens, and never a
// param that carries a url, a person or an object. Pure, so it can be tested.
import { OUTSIDE } from './incoming';
type Rules = Record<string, RegExp>;
const ID = /^[A-Za-z0-9_-]{1,64}$/, SIDE = /^(glow|hush)$/;
export const WEB_TABS: readonly string[] = ['Home', 'Explore', 'Create', 'Motion', 'Profile', 'Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe',
  'Today', 'Spaces', 'Me', 'Inbox', 'Rooms', 'Work', 'VaultTab', 'HushMe'];   // these: features.navV2 (#350)
const FIRST: readonly string[] = ['Onboarding', 'SignIn'];
const PLAIN: readonly string[] = ['BizSources', 'BizContentPlan', 'SpecialAccounts', 'FamilyPeople', 'ShopHome', 'ShopKinds', 'ShopNear', 'ShopOffers', 'ShopBrandList', 'LiftGo', 'LiftFind', 'LiftMine', 'LiftChoice', 'OwnApp', 'OwnTogether', 'OwnFamily', 'OwnNotes', 'OwnLost', 'MyBills', 'MyBookings', 'Transactions', 'MyMoney', 'AllBusiness', 'Spotlight', 'Constellation', 'VibeTrace', 'VibeArchive', 'VibeFlow', 'VibeSphere', 'VibeCircle', 'VibeBridge', 'VibeStage', 'TrialVideos', 'GameLudo', 'GameCarrom', 'GameChess', 'GameCricket', 'GameFootball', 'GameFootballMatch', 'GameRoad', 'GameRail', 'GameAkhada', 'GameBadminton', 'GameVolleyball', 'PublicGroups', 'CreateTown', 'ChatGamesList', 'GameWordChain', 'Channels', 'MyLibrary', 'Notifications', 'Settings', 'Search', 'Payments',
  'GamesHub', 'GameDots', 'GameSnakes', 'GameReaction', 'GameColours', 'GameMaze', 'GamePallanguzhi', 'GameThisOrThat', 'GameEmoji', 'GameRiddles', 'GameDuel', 'GameLattu', 'GamePlane', 'GameFiveStones', 'GameNondi', 'GameKancha', 'GameCarromTarget', 'GamePocketCarrom', 'GameBoat', 'GameAshta', 'GameChowka', 'GameKhoKho', 'GameLagori', 'GameAntakshari', 'GameDraw', 'GameConsole', 'GameGrid', 'GameGuess', 'GameMemory', 'GameQuiz', 'Saathi', 'GlowMessages'];   // R44: no params, each behind its own OFF switch
const NEEDS: Record<string, Rules> = { ...OUTSIDE, EchoChain: { id: ID }, PostDetail: { id: ID }, CreatorProfile: { id: ID }, ProductView: { id: ID }, ShopProduct: { id: ID }, ShopBrand: { id: ID }, PageView: { slug: ID }, HushGroupRoles: { convId: ID }, GroupAnniversary: { convId: ID } };   // every param is required
const MAY: Record<string, Rules> = { VibeId: { id: ID }, VibeCapsules: { postId: ID }, Blog: { module: SIDE }, ContentHub: { module: SIDE } };   // a wrong value is dropped
const own = <T,>(o: Record<string, T>, k: string): T | null => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : null);

/** The name to open, or null to carry on as if there was no ?s=. Call it on the raw value (before any tab alias). */
export function allowedWebTarget(raw: string | null | undefined): string | null {
  if (!raw) return null;
  return WEB_TABS.includes(raw) || FIRST.includes(raw) || PLAIN.includes(raw) || own(NEEDS, raw) || own(MAY, raw) ? raw : null;
}
/** A tab alias comes from config: it may only lead to another tab. */
export const allowedWebTab = (name: string | null | undefined): string | null => (name && WEB_TABS.includes(name) ? name : null);
/** Checked params for an allowed stack screen, or null when a required one is missing or wrong. Unknown params are dropped. */
export function webParams(target: string, get: (k: string) => string | null): Record<string, string> | null {
  const need = own(NEEDS, target), may = own(MAY, target); const out: Record<string, string> = {};
  if (need) for (const k of Object.keys(need)) { const v = get(k); if (!v || !need[k].test(v)) return null; out[k] = v; }
  if (may) for (const k of Object.keys(may)) { const v = get(k); if (v && may[k].test(v)) out[k] = v; }
  return out;
}
/** First screen. Signed out, everything except SignIn goes to onboarding. */
/** `keyGone`: a browser keeps the sign-in only while its tab is open. Opened again later the app still knew the account but not its key: Home came up, and every page said "Sign in
 *  required" with a Try again that could not help. It opens on the sign-in page now. */
export const startScreen = (target: string | null, mode: string, root: string, keyGone = false): string => (target === 'SignIn' || target === 'Onboarding' ? target : mode === 'none' ? 'Onboarding' : keyGone ? 'SignIn' : root);
