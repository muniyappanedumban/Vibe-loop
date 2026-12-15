// Is there room and charge for RAJI's own file on this phone? Pure rules, asked before the download starts (rjiLocal.download).
/** The reason not to start, in plain words, or null. A value the phone does not tell (null) never blocks. */
export function whyNot(sizeMb: number, freeBytes: number | null, level: number | null, charging: boolean): string | null {
  const need = Math.ceil(sizeMb * 1.1) + 500;      // the file, a little more, and half a GB left for the phone itself
  if (freeBytes != null && freeBytes > 0 && freeBytes / 1_048_576 < need) return `Not enough space on this phone. Please free about ${Math.ceil((need - freeBytes / 1_048_576) / 100) * 100} MB first.`;
  if (level != null && level >= 0 && level < 0.2 && !charging) return 'Your battery is low. Please charge your phone first.';
  return null;
}
