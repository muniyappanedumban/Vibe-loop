// L1567 friend badges (features.flameBadges, OFF; Chat Flame must be on too): a small flame and the day count beside a friend
// with a Flame of FLAME_MIN days or more. Read from the existing Chat Flame list; nothing new is stored.
export const FLAME_MIN = 3;
export const flameOf = (rows: { convId: string; current: number }[] | null | undefined, cid: string): number => {
  const n = rows?.find(r => r.convId === cid)?.current ?? 0; return n >= FLAME_MIN ? n : 0;
};
