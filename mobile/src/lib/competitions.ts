// R78 competitions, prizes and internships: words and small rules for the screens. Pure (tested). Servers: competitions.py, r78_rewards.py, internships.py.
export type Match = { id: string; round: number; slot: number; a: string | null; b: string | null; winner: string | null; state: string; sessionId: string | null };
export type Comp = { id: string; game: string; title: string; kind: 'solo' | 'team'; teamMin: number; teamMax: number; entryMax: number; status: 'draft' | 'open' | 'running' | 'done' | 'cancelled'; startsAt: number | null; entries: number };
export type CompFull = Comp & { in: boolean; myName: string | null; teams: { id: string; name: string; members: number; mine: boolean }[]; matches: Match[] };
export const COMP_STATUS: Record<string, string> = { open: 'Entries open', running: 'Being played', done: 'Finished', cancelled: 'Cancelled' };
export const GAME: Record<string, string> = { chess: 'Chess', ludo: 'Ludo', carrom: 'Carrom', badminton: 'Badminton', volleyball: 'Volleyball', footballmatch: 'Football match' };
/** The screen a competition's match opens in, with { gameId, other }. */
export const GAME_SCREEN: Record<string, string> = { chess: 'GameChess', ludo: 'GameLudo', carrom: 'GameCarrom', badminton: 'GameBadminton', volleyball: 'GameVolleyball', footballmatch: 'GameFootballMatch' };
/** The last round is the final; before that semi-finals and quarter-finals. */
export const roundName = (r: number, rounds: number) => (['Final', 'Semi-finals', 'Quarter-finals'] as const)[rounds - r] ?? `Round ${r}`;
export const byRound = (ms: Match[]) => { const out = new Map<number, Match[]>(); for (const m of ms) out.set(m.round, [...(out.get(m.round) ?? []), m]); return [...out].sort((a, b) => a[0] - b[0]); };
export const matchWords = (m: Match) => (m.state === 'empty' ? 'Nobody reached this match' : m.winner ? (m.a && m.b ? `${m.winner} won` : `${m.winner} goes through`) : m.state === 'playing' ? 'Being played' : m.state === 'needs_staff' ? 'LoopVib staff decide this one' : 'Waiting for players');
/** My match to play now, and who is on the other side. */
export const myMatch = (c: CompFull) => { const m = c.status === 'running' ? c.matches.find(x => x.sessionId && !x.winner) : undefined; return m ? { id: m.sessionId!, other: (m.a === c.myName ? m.b : m.a) ?? 'Opponent' } : null; };
const BADGE: Record<string, string> = { comp_winner: 'Competition winner', comp_player: 'Played a competition', creator_level: 'Creator level', creator_milestone: 'Creator milestone', creator_campaign: 'Creator season' };
export const badgeName = (code: string) => { const w = BADGE[code] ?? code.replace(/_/g, ' '); return w[0].toUpperCase() + w.slice(1); };
export const APPLY_STATUS: Record<string, string> = { applied: 'Applied', screening: 'Being read', interview: 'Interview', selected: 'Selected', completed: 'Completed', declined: 'Not selected', withdrawn: 'Withdrawn' };
export const canWithdraw = (s: string) => ['applied', 'screening', 'interview'].includes(s);
export const rewardLine = (r: { type: string; amount?: number | null; status: string }) => [r.type[0].toUpperCase() + r.type.slice(1), r.amount ? `₹${r.amount / 100}` : '', r.status === 'pending_payout' ? 'Waiting to be paid' : 'Given'].filter(Boolean).join(' · ');
export type Details = { name: string; location: string; skills: string; profession: string; address: string; phone: string; email: string };
export const NO_DETAILS: Details = { name: '', location: '', skills: '', profession: '', address: '', phone: '', email: '' };
export const fromSaved = (d: any): Details => ({ ...NO_DETAILS, ...Object.fromEntries(Object.keys(NO_DETAILS).filter(k => typeof d?.[k] === 'string').map(k => [k, d[k]])), skills: Array.isArray(d?.skills) ? d.skills.join(', ') : '' });
export const toSend = (d: Details) => ({ ...d, name: d.name.trim(), skills: d.skills.split(',').map(s => s.trim()).filter(Boolean).slice(0, 20), consent: true as const });
