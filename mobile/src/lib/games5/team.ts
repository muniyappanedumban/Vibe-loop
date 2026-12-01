// Team games, turn-based so they work on any phone: Mini Kabaddi, Kho Kho Chase, Lagori. Each round both sides make a
// hidden choice (pass the phone); the rule compares them. Simple, fair, and the same on every device.
export type Side = 0 | 1;
/** Kabaddi raid: the raider picks how many defenders to try to tag (1–3); defenders pick how many to hold back for the tackle (0–3). */
export function kabaddiRaid(tagTry: number, holdBack: number): { raider: number; defence: number } {
  const t = Math.max(1, Math.min(3, tagTry)), h = Math.max(0, Math.min(3, holdBack)); return h >= t ? { raider: 0, defence: 1 } : { raider: t - h, defence: 0 };
}
/** Kho Kho: the chaser picks a lane 0–3; the runner picks a lane; the same lane is a tag. "Kho" lets the chaser swap once per round. */
export const khoTag = (chaserLane: number, runnerLane: number) => chaserLane === runnerLane;
/** Lagori: the thrower's accuracy (0–1) knocks stones (0–7); rebuild time left (s) vs. tagger shots decides the point. */
export const lagoriKnock = (acc: number) => Math.min(7, Math.round(Math.max(0, Math.min(1, acc)) * 7));
export const lagoriRebuilt = (stonesDown: number, secondsLeft: number) => secondsLeft >= stonesDown * 2;
export type TeamScore = [number, number];
export const addScore = (s: TeamScore, side: Side, n: number): TeamScore => (side === 0 ? [s[0] + n, s[1]] : [s[0], s[1] + n]);
