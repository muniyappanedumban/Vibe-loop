export type StaffRow = { id: string; name: string; handle: string; role: string; suspended: boolean; twoFactor: boolean; last: number | null; failed30: number; hidden: boolean; canEnd: boolean; devices: { id: string; device: string; ip: string; createdAt: number; lastSeen: number }[] };
export const roleWord = (r: string) => { const w = r.replace(/_/g, ' '); return w.charAt(0).toUpperCase() + w.slice(1); };
/** Who needs a look comes first: no second step, then the most failed tries. */
export const staffFirst = (rows: StaffRow[], only: boolean) => rows.filter(p => !only || !p.twoFactor || p.failed30 > 0)
  .sort((a, b) => Number(a.twoFactor) - Number(b.twoFactor) || b.failed30 - a.failed30 || a.name.localeCompare(b.name));
