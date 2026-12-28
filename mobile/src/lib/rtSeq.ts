// Realtime replay after a reconnect (ONE LIST 138; server: vibeloop2 feat/realtime-replay). Pure, tested.
// Lasting frames carry a per-person `seq`. The app keeps the highest seq seen for the signed-in account and reconnects
// with `since=<last>`; the server replays what was missed (hello.replay=true) or says resync (full reload, as before).
// R1: frames can arrive out of order (two workers stamp 5 and 6, deliver 6 then 5). Keep the recent seqs SEEN and drop
// only true repeats; `last` is the highest seen (for since=). R2: `epoch` is the server life the seqs belong to.
export type SeqState = { account: string | null; last: number | null; seen?: number[]; epoch?: string | null; floor?: number | null; at?: number | null };
// R3 (several servers, 27 Dec): lasting frames also carry `seqAt`, the server's moment. since=<epoch>:<seq>:<at> lets ANOTHER server replay by time.
export const SEEN_MAX = 1000;
const MOMENT = new Set(['hello', 'resync']);
/** Query suffix for the socket URL: only for the same account, only when a seq was seen. */
export const sinceParam = (st: SeqState, account: string | null) => (account && st.account === account && st.last != null ? `&since=${st.epoch ? `${encodeURIComponent(st.epoch)}:` : ''}${st.last}${st.epoch && st.at != null ? `:${st.at}` : ''}` : '');
/** Apply one frame: returns the new state and whether to drop it (an old replayed duplicate). */
export function seqFrame(st: SeqState, account: string | null, ev: any): { st: SeqState; drop: boolean } {
  const s: SeqState = st.account === account ? st : { account, last: null, seen: [], epoch: null };
  if (ev?.type === 'hello') {  // a new server life: seqs restart, forget what we saw
    const ep = typeof ev.epoch === 'string' ? ev.epoch : null;
    return { st: ep && ep !== s.epoch ? { account, last: ev.replay === true ? s.last : null, seen: ev.replay === true ? s.seen : [], epoch: ep, at: ev.replay === true ? s.at : null } : s, drop: false };
  }
  // L1: after a resync everything up to its seq is in the full reload: a frame <= floor still in flight is a duplicate
  if (ev?.type === 'resync' && typeof ev.seq === 'number') return { st: { account, last: ev.seq, seen: [], epoch: s.epoch ?? null, floor: ev.seq }, drop: false };
  if (typeof ev?.seq !== 'number' || MOMENT.has(ev.type)) return { st: s, drop: false };
  const seen = s.seen ?? [];
  if (seen.includes(ev.seq) || (s.floor != null && ev.seq <= s.floor)) return { st: s, drop: true };
  const next = [...seen, ev.seq]; if (next.length > SEEN_MAX) next.splice(0, next.length - SEEN_MAX);
  const at = typeof ev.seqAt === 'number' ? Math.max(s.at ?? 0, ev.seqAt) : s.at;
  return { st: { ...s, last: s.last == null ? ev.seq : Math.max(s.last, ev.seq), seen: next, at }, drop: false };
}
/** After a reconnect: a full reload is needed unless we asked with since and the server replayed. */
export const needFullResync = (askedSince: boolean, hello: any) => !(askedSince && hello?.type === 'hello' && hello.replay === true);
/** Does a resync frame of its own follow this hello? Only when we asked with since and the server couldn't replay. Any other resync means something was lost: it is read anew. */
export const ownResync = (askedSince: boolean, hello: any) => askedSince && hello?.replay === false;
