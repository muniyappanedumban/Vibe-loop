/** R164 friend map (tab vibeloop6): the people sharing with me in Orbit, drawn around me by direction and distance. No map service
 *  (a combined map would need a paid key), nothing stored, only who already shares with me and only as precisely as they share. Pure: test/friendRadar.test.ts. */
export type At = { lat: number; lng: number };
const R = 6371;   // km
/** Distance in km and bearing in degrees (0 = north, 90 = east). */
export function where(me: At, them: At): { km: number; deg: number } {
  const r = Math.PI / 180, dLat = (them.lat - me.lat) * r, dLng = (them.lng - me.lng) * r;
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(me.lat * r) * Math.cos(them.lat * r) * Math.sin(dLng / 2) ** 2;
  const km = 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
  const y = Math.sin(dLng) * Math.cos(them.lat * r), x = Math.cos(me.lat * r) * Math.sin(them.lat * r) - Math.sin(me.lat * r) * Math.cos(them.lat * r) * Math.cos(dLng);
  return { km, deg: ((Math.atan2(y, x) / r) + 360) % 360 };
}
/** A place on a round chart of `radius` px: nearer is nearer the middle, on a log scale from 0.1 km to 1000 km. */
export function dot(me: At, them: At, radius: number): { x: number; y: number; km: number } {
  const { km, deg } = where(me, them);
  const f = Math.max(0, Math.min(1, (Math.log10(Math.max(km, 0.1)) + 1) / 4));   // 0.1 km → 0, 1000 km → 1
  const a = (deg * Math.PI) / 180, d = 12 + f * (radius - 24);
  return { x: radius + d * Math.sin(a), y: radius - d * Math.cos(a), km };
}
/** "about 3 km" with no more precision than the sharing gives (approx is ~1 km). */
export const distanceWords = (km: number, precise: boolean) => (km < 1 ? (precise ? `${Math.round(km * 1000)} m` : 'under 1 km') : km < 10 ? `about ${km.toFixed(precise ? 1 : 0)} km` : `about ${Math.round(km)} km`);
