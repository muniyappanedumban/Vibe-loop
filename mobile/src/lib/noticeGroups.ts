// The filters above the notifications list. The server names about 45 kinds of notification (push.CATEGORY and more); a person needs a few plain words.
// Only filters that have something are offered, so no tap ends in an empty list. A kind nobody listed goes to "LoopVib": nothing is ever lost.
export type NoticeGroup = 'people' | 'money' | 'work' | 'account' | 'loopvib';
const WORDS: Record<NoticeGroup, string> = {
  people: 'reaction like comment mention follow follow_request follow_accepted friend social post blink live loop channel collection digest screenshot message ping dm town status event group call call_invite group_call',
  money: 'payment earning subscription tip gift refund payout',
  work: 'business orders order biz_order store_order driver_job biz_update biz_reply onetap_request campaign hiring jobs internship meeting site_form coaching',
  account: 'security safety account approval copyright orbit test',
  loopvib: 'system rji raji learn reminder addon festival',
};
const OF = new Map((Object.keys(WORDS) as NoticeGroup[]).flatMap(g => WORDS[g].split(' ').map(k => [k, g] as const)));
export const knownKind = (kind: string): boolean => OF.has(kind);
export const groupOf = (kind: string): NoticeGroup => OF.get(kind) ?? 'loopvib';
export const groupsIn = (list: readonly { kind: string }[]): NoticeGroup[] => { const has = new Set(list.map(n => groupOf(n.kind))); return (Object.keys(WORDS) as NoticeGroup[]).filter(g => has.has(g)); };
export const inFilter = (f: string, n: { kind: string; read: boolean }): boolean => (f === 'all' ? true : f === 'unread' ? !n.read : groupOf(n.kind) === f);
/** Older ones are added once, however often the button was pressed. */
export const addOlder = <N extends { id: string }>(have: readonly N[], got: readonly N[]): N[] => { const ids = new Set(have.map(n => n.id)); return [...have, ...got.filter(n => !ids.has(n.id) && !!ids.add(n.id))]; };
/** The next older page. The id goes along: several notices can share one millisecond, and by time alone the rest of them was skipped. */
export const olderPath = (last: { id: string; at: number }) => `/notices?before=${last.at}&beforeId=${encodeURIComponent(last.id)}&limit=30`;
