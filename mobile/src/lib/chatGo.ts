// What can be begun from a chat (chatGo, OFF): a lift, a visit or table, food near by, a parcel. The page opens with what the chat already says; nothing is booked and nothing is sent by itself.
export type Go = { key: 'lift' | 'visit' | 'food' | 'parcel'; to: string; params: object };
type Spot = { lat: number; lng: number; name?: string };
const seats = (n: number, most: number) => Math.min(most, Math.max(1, Math.floor(n) || 1));
/** people: everybody in the chat with me; one: the name of the other person when there is only one. */
export function goes(on: { lift: boolean; shop: boolean; visit: boolean; food: boolean; parcel: boolean }, people: number, one: string | null): Go[] {
  return [...(on.lift ? [{ key: 'lift', to: 'LiftFind', params: { seats: seats(people, 6) } } as const] : []), ...(on.shop && on.visit ? [{ key: 'visit', to: 'ShopBook', params: { people: seats(people, 20) } } as const] : []),
    ...(on.shop && on.food ? [{ key: 'food', to: 'ShopNear', params: { food: true } } as const] : []), ...(on.shop && on.parcel && one ? [{ key: 'parcel', to: 'ShopParcelNew', params: { toName: one.slice(0, 60) } } as const] : [])];
}
/** A place or a way somebody sent, as the start and end of a lift. A place without a good point gives nothing. */
export function liftTo(to: Spot, from?: Spot | null): { to: { lat: number; lng: number; name: string }; from?: { lat: number; lng: number; name: string } } | null {
  const ok = (p?: Spot | null) => !!p && Number.isFinite(p.lat) && Number.isFinite(p.lng) && Math.abs(p.lat) <= 90 && Math.abs(p.lng) <= 180 && !(p.lat === 0 && p.lng === 0); const clean = (p: Spot) => ({ lat: p.lat, lng: p.lng, name: (p.name ?? '').trim().slice(0, 80) });
  return ok(to) ? { to: clean(to), ...(ok(from) ? { from: clean(from!) } : {}) } : null;
}
