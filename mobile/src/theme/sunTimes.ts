// owner 21 Dec ideas: auto look by sunset (vibeloop7). Pure, no imports.
/** Sunrise and sunset as 'HH:MM' phone time, for the middle of India (22 N, 79 E) by the day of the year; good to about 20 minutes anywhere in India. */
export function sunTimes(d = new Date(), lat = 22, lon = 79): { rise: string; set: string } {
  const doy = Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - Date.UTC(d.getFullYear(), 0, 0)) / 86_400_000);
  const decl = -23.44 * Math.cos((2 * Math.PI / 365) * (doy + 10)) * Math.PI / 180, la = lat * Math.PI / 180;
  const ha = Math.acos(Math.max(-1, Math.min(1, (Math.sin(-0.833 * Math.PI / 180) - Math.sin(la) * Math.sin(decl)) / (Math.cos(la) * Math.cos(decl))))) * 180 / Math.PI;
  const noonUtc = 720 - 4 * lon, off = -d.getTimezoneOffset();
  const hm = (m: number) => { const x = ((Math.round(m) % 1440) + 1440) % 1440; return `${String(Math.floor(x / 60)).padStart(2, '0')}:${String(x % 60).padStart(2, '0')}`; };
  return { rise: hm(noonUtc - 4 * ha + off), set: hm(noonUtc + 4 * ha + off) };
}
