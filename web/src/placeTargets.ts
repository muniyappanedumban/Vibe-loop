// Ads location (owner #53): a place found by name becomes the state and/or PIN the server targets (the server targets the
// viewer's self-declared state / PIN, never GPS; no radius). Pure, tested in web/test/placeTargets.test.ts.
export type StateRef = { code: string; name: string };
/** The 6-digit PIN and the state named in a place's address, if any (both may be missing). */
export function placeTargets(address: string, states: StateRef[]): { pin: string | null; state: StateRef | null } {
  const a = ` ${address} `;
  const pin = (a.match(/(?:^|\D)([1-9]\d{5})(?!\d)/) ?? [])[1] ?? null;
  const low = a.toLowerCase();
  const state = [...states].sort((x, y) => y.name.length - x.name.length).find(s => new RegExp(`[^a-z]${s.name.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}[^a-z]`).test(low)) ?? null;
  return { pin, state };
}

/** Radius and map-area targeting appear only while VibeLoop has switched them on (owner yes 1 Dec, R46; OFF by default; the server refuses too). */
export const radiusOn = (r?: { enabled?: unknown } | null) => r?.enabled === true;
/** A radius kept inside the admin's km limits (a place picked before any slider move must still be valid). */
export const clampKm = (km: number, min: number, max: number) => Math.min(max, Math.max(min, km));
/** The server's India box for radius centres and map corners (routes_advertisers.check_radius / check_polygon). */
export const inIndia = (lat: number, lng: number) => lat >= 6 && lat <= 37.5 && lng >= 68 && lng <= 97.5;
