// Ways to go (features.travelGo, OFF; owner 16 Dec: shown without any key, booking is optional). Pure words for screens/WaysToGo.tsx.
export type Site = { name: string; url: string };
export type End = { name: string; km: number } | null;
export type GoWay = { by: string; name: string; km: number; minutes: [number, number]; start?: End; end?: End; fare: { low: number; high: number; at: number } | null; sites: Site[] };
export type GoInfo = { ways: GoWay[]; stays: Site[]; live: boolean; credit: string };
/** Rounded, because it is only about: 10 minutes under two hours, half an hour above. */
export function aboutTime([a, b]: [number, number]): string {
  const one = (m: number) => { const r = m < 120 ? Math.max(10, Math.round(m / 10) * 10) : Math.round(m / 30) * 30; return r < 60 ? `${r} min` : `${r / 60 % 1 === 0.5 ? `${Math.floor(r / 60)}½` : r % 60 ? `${Math.floor(r / 60)} h ${r % 60} min` : r / 60}${r % 60 && r % 60 !== 30 ? '' : ' h'}`; };
  const x = one(a), y = one(b); return x === y ? x : `${x} – ${y}`;
}
export const goUrl = (side: string, a: { lat: number; lng: number }, b: { lat: number; lng: number }) => `/travel/go?side=${side}&flat=${a.lat.toFixed(4)}&flng=${a.lng.toFixed(4)}&tlat=${b.lat.toFixed(4)}&tlng=${b.lng.toFixed(4)}`;
