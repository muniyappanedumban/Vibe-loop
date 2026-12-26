/** Glow finds (audit B/59): which of them are on. Strict: only `true` counts, so an older server shows nothing. Pure (test/glowFinds.test.ts). */
export type Find = { key: string; route: string; params?: object; icon: 'live' | 'clock' | 'chart' | 'book' | 'compass' | 'bulb' | 'undo' | 'library'; label: string };
export const FINDS: Find[] = [
  { key: 'communityPremiere', route: 'Premieres', icon: 'live', label: 'Premieres' },
  { key: 'dailyDigest', route: 'DailyDigest', icon: 'library', label: 'Today’s picks' },
  { key: 'loopPulse', route: 'LoopPulse', icon: 'chart', label: 'Pulse' },
  { key: 'loopTrails', route: 'Trails', params: { kind: 'trail' }, icon: 'compass', label: 'Trails' },
  { key: 'skillJourney', route: 'Trails', params: { kind: 'skill' }, icon: 'book', label: 'Skills' },
  { key: 'communityQuestions', route: 'Asks', params: { kind: 'question' }, icon: 'bulb', label: 'Questions' },
  { key: 'timeBox', route: 'TimeBox', icon: 'clock', label: 'TimeBox' },
  { key: 'discoveryReset', route: 'DiscoveryReset', icon: 'undo', label: 'Start fresh' },
];
/** These three read /discovery/…, which the server also closes with the main switch `discovery`: offered while that one is off, they open to "switched off". */
const UNDER_DISCOVERY = ['loopPulse', 'timeBox', 'discoveryReset'];
export const findsOn = (f: any): Find[] => FINDS.filter(x => f?.[x.key] === true && !(f.discovery === false && UNDER_DISCOVERY.includes(x.key)));
/** Where a premiere's video should be now, from the server's clock; null = close enough, don't jump. */
export const jumpTo = (now: number, wanted: number): number | null => (Math.abs(now - wanted) > 1.5 ? wanted : null);
/** Tapping again takes it out; the order of taps is the order of the trail. */
export const toggle = (xs: string[], id: string): string[] => (xs.includes(id) ? xs.filter(x => x !== id) : [...xs, id]);
/** Only the creator who was asked may answer; a question to everybody may be answered by anyone but its author. */
export const mayAnswer = (a: { mine: boolean; answerPostId: string | null; creator: { id: string } | null }, me: string | null): boolean =>
  !a.mine && !a.answerPostId && (!a.creator || a.creator.id === me);
/** Requests without a named creator are the ones sent to me: the public list is by votes, so a new one could be missing from it. */
export const askPath = (kind: 'question' | 'request', creatorId: string | undefined, me: string | null): string => {
  const who = creatorId ?? (kind === 'request' ? me : null); return `/asks?kind=${kind}${who ? `&creatorId=${encodeURIComponent(who)}${creatorId ? '' : '&sort=new'}` : ''}`; };
export const hour = (h: number) => `${h % 12 || 12} ${h < 12 ? 'am' : 'pm'}`;
