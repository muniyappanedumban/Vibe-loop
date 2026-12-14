// Time Zone Board: people type the time difference the way clocks show it ("+5:30"), the server keeps minutes (−12:00 to +14:00).
export const offsetText = (m: number) => `${m < 0 ? '-' : '+'}${Math.floor(Math.abs(m) / 60)}:${String(Math.abs(m) % 60).padStart(2, '0')}`;
/** "+5:30", "5:30", "-4", "UTC+05:30" → minutes; null when it is not a real time difference. */
export function offsetMinutes(s: string): number | null {
  const m = /^(?:UTC|GMT)?\s*([+\-−]?)\s*(\d{1,2})(?:[:.](\d{2}))?$/i.exec(s.trim()); if (!m) return null;
  const min = +(m[3] ?? 0); if (min > 59) return null;
  const v = (+m[2] * 60 + min) * (m[1] && m[1] !== '+' ? -1 : 1);
  return v < -720 || v > 840 ? null : v || 0;
}
