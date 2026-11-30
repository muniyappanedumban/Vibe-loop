// Topic Follow (ONE LIST 1149): same rule as the server (routes_topics.norm_tag) so the app refuses what the server would.
export const normTopic = (raw: string) => { const t = (raw ?? '').trim().replace(/^#+/, '').trim().toLowerCase().normalize('NFC'); return /^[\p{L}\p{N}][\p{L}\p{N}\p{M}_]{0,29}$/u.test(t) ? t : null; };
/** Followed topics after a follow/unfollow, newest first, no duplicates. */
export const withTopic = (list: string[], t: string, on: boolean) => (on ? [t, ...list.filter(x => x !== t)] : list.filter(x => x !== t));
