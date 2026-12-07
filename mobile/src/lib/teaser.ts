// L1384 teaser (features.autoTeaser, OFF): the highlights' clip picks (video_ops kind "story") joined into one short
// video by the existing cutroom job (POST /cutroom/jobs: 2–10 pieces of your own upload, each with start/end, up to
// 600 s in). Pure: which picks go in. Nothing is posted here: the person opens it as a new Drop and decides.
export type Pick = { at: number; until: number; energy?: number };
export const TEASER_MOST_SEC = 45;      // a teaser, not a second copy of the video
const CUTROOM_MAX_SEC = 600;            // cutroom ClipIn: start and end at most 600 s

/** The picks in time order, inside cutroom's limits, cut down so the whole stays within TEASER_MOST_SEC.
 *  Fewer than two usable picks → null (cutroom joins at least two, and one clip is no teaser). */
export function teaserClips(picks: Pick[], mediaUrl: string, most = TEASER_MOST_SEC): { mediaUrl: string; start: number; end: number }[] | null {
  if (!/^\/media\/[\w.-]+$/.test(mediaUrl)) return null;
  const ok = picks.filter(p => Number.isFinite(p.at) && Number.isFinite(p.until) && p.at >= 0 && p.until > p.at + 0.5 && p.until <= CUTROOM_MAX_SEC)
    .sort((a, b) => (b.energy ?? 0) - (a.energy ?? 0) || a.at - b.at).slice(0, 3).sort((a, b) => a.at - b.at);   // the liveliest three, then in time order
  if (ok.length < 2) return null;
  const share = most / ok.length;
  return ok.map(p => ({ mediaUrl, start: Math.round(p.at * 100) / 100, end: Math.round(Math.min(p.until, p.at + share) * 100) / 100 }));
}
