// All of LoopVib (features.allPages, OFF): which part of life each page belongs to. No second list of pages: the pages are the rows of the Me page and the
// settings search, so what staff switch off, hide or rename there is so here too. Pure (tested).
export type Row = { route: string; label: string; sub?: string; icon?: string };
export type AreaKey = 'day' | 'shop' | 'go' | 'play' | 'work' | 'make' | 'earn' | 'money' | 'biz' | 'safe';
export const AREAS: { key: AreaKey; icon: string; tint: string; first: string[]; has: RegExp }[] = [
  { key: 'day', icon: 'sun', tint: '#B4530A', first: ['MyDay'], has: /^(MyDay|CalmSounds|PoseCoach|LiveWall|StarMap|HandWrite|KnowIt|MathSteps|StudyDecks|SwaraTutor|Learn$)/ },
  { key: 'shop', icon: 'shop', tint: '#C2264A', first: ['ShopHome'], has: /^(Shop|HomeServices|Catering|WorthIt|CartHere|VibeMarket|OneTap)/ },
  { key: 'go', icon: 'compass', tint: '#2F6BFF', first: ['TravelHome', 'LiftGo', 'CityMap'], has: /^(Travel(?!Settings)|Lift|CityMap|MistMap|Trip|NearNow|TownAsk|AreaCuts|StreetIssues|TownWall|GlowNearby)/ },
  { key: 'play', icon: 'trophy', tint: '#7A3FE0', first: ['GamesHub', 'GameMaker'], has: /^(Game|KolamMaker|BeatMaker|StoryBook|CapsulePair|MoodDrop|BubbleMoji|Sticker|LoveTrail)/ },
  { key: 'work', icon: 'archive', tint: '#0B6FA8', first: ['Jobs', 'MyWork'], has: /^(Jobs|MyWork|Institutions|SkillPairs|ScriptTogether|CreatorTeam|CrossPost|PostTimes|Scheduled)/ },
  { key: 'make', icon: 'wand', tint: '#B52E68', first: ['Create', 'StudioExtras', 'LiveCamera'], has: /^(Create$|Studio|LiveCamera|DropSeries|RjiAi)/ },
  { key: 'earn', icon: 'star', tint: '#8A5A00', first: ['CreatorHub'], has: /^(CreatorHub|Growth|CreditAsks)/ },
  { key: 'money', icon: 'wallet', tint: '#1F5FBF', first: ['MyMoney', 'CashFlow'], has: /^(MyMoney|MyBills|Transactions|CashFlow)/ },
  { key: 'biz', icon: 'chart', tint: '#5B3FE0', first: ['BusinessHub', 'Business'], has: /^(Business|GlowBusiness|HushBusiness|Biz|WaButton|OwnApp)/ },
  { key: 'safe', icon: 'shield', tint: '#B83A1B', first: ['Trust'], has: /^(Trust|FollowRequests|TravelSettings|ChatSecurity|FamilyPeople|BloodHelp|ElderCare|SpeakUp|SoundAlert|PrivateLink)/ },
];
export type Area = { key: AreaKey; icon: string; tint: string; home: Row; rows: Row[] };
/** The parts that have at least one open page, each page once. home = what a tap on the middle opens. */
export function areasOf(rows: Row[]): { areas: Area[]; rest: Row[] } {
  const seen = new Set<string>(), once = rows.filter(r => !seen.has(r.route) && seen.add(r.route)), used = new Set<string>();
  const areas = AREAS.flatMap(a => { const mine = once.filter(r => a.has.test(r.route)); mine.forEach(r => used.add(r.route)); if (!mine.length) return [];
    const home = a.first.map(f => mine.find(r => r.route === f)).find(Boolean) ?? mine[0]!; return [{ key: a.key, icon: a.icon, tint: a.tint, home, rows: mine }]; });
  return { areas, rest: once.filter(r => !used.has(r.route)) };
}
/** Where a part stands on the ring: the first one at the top, then clockwise. Percent of the box. */
export const ringSpot = (i: number, n: number, r = 41): { x: number; y: number } => { const a = (i / Math.max(1, n)) * 2 * Math.PI; return { x: 50 + r * Math.sin(a), y: 50 - r * Math.cos(a) }; };
