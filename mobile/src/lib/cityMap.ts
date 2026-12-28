// City view (maps, owner 13 Dec 2026; off). The map is drawn from the background pictures the admin chose (settings / mapTiles) with plain
// images: no map package, no key. Only places from the imported public list are pinned; never a person, never the phone's own position.
import type { TravelItem } from './travel';

/** The page of ours that names the makers of the free map data (their licence asks for it): one tap from the map's credit. */
export const MAP_LICENCE = 'https://loopvib.com/licences';
export type MapInfo = { tiles: { url: string; credit: string } | null; /** 27 Dec: "tiles" = the admin's background, "drawn" = the phone draws its own ground (features.mapGround), null = nothing */ ground?: 'tiles' | 'drawn' | null; cities: { area: string; places: number; lat: number; lng: number }[]; layers: string[]; sendPlace: boolean; googleLink: boolean; googleMap: boolean; route?: boolean; stops?: boolean; lines?: boolean; cost?: boolean; go?: boolean; roadNotes?: boolean; local?: boolean; offline?: boolean; reviews?: boolean; tilt?: boolean; drive?: boolean; villages?: boolean; suggest?: SuggestKind[]; history?: boolean; picks?: boolean; near?: { key: string; name: string }[] ; more?: { key: string; name: string }[]; filter?: { wheels: number[]; fuel: string[]; plugs: string[] } | null; emergency?: boolean; home?: boolean; mapName?: string; streets?: boolean; forYou?: boolean; ask?: boolean; /** cities in 3D (travelCity3d); null = not for this person */ city3d?: import('./city3d').City3dInfo | null };
export type At = { lat: number; lng: number };
export type Tile = { z: number; x: number; y: number; left: number; top: number };
export const TILE = 256, Z_MIN = 4, Z_MAX = 18;
export const INDIA: At = { lat: 22.5, lng: 79 };
export const LAYER_NAMES: Record<string, string> = { places: 'Places', travelMetro: 'Metro and rail', travelBus: 'Buses', travelFlights: 'Airports' };

const clampLat = (lat: number) => Math.max(-85, Math.min(85, lat));
/** World position in pixels at a zoom level (Web Mercator). */
export const world = (p: At, z: number) => { const n = TILE * 2 ** z, s = Math.sin(clampLat(p.lat) * Math.PI / 180);
  return { x: (p.lng + 180) / 360 * n, y: (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n }; };
export const unworld = (x: number, y: number, z: number): At => { const n = TILE * 2 ** z;
  return { lat: clampLat(Math.atan(Math.sinh(Math.PI * (1 - 2 * y / n))) * 180 / Math.PI), lng: ((x / n * 360 - 180 + 540) % 360) - 180 }; };
/** Where a place falls on a view of w x h whose middle is `mid`. */
export const pinAt = (p: At, mid: At, z: number, w: number, h: number) => { const a = world(p, z), c = world(mid, z); return { left: w / 2 + a.x - c.x, top: h / 2 + a.y - c.y }; };
/** The middle after dragging the map by dx, dy pixels. */
export const pan = (mid: At, z: number, dx: number, dy: number): At => { const c = world(mid, z); return unworld(c.x - dx, c.y - dy, z); };
export const zoomBy = (z: number, d: number) => Math.max(Z_MIN, Math.min(Z_MAX, Math.round(z + d)));
/** The pictures that cover the view. More than `max` (a huge screen) draws none, so a mistake can never flood the provider. */
export function tilesFor(mid: At, z: number, w: number, h: number, max = 48): Tile[] {
  const c = world(mid, z), n = 2 ** z; const out: Tile[] = [];
  for (let y = Math.floor((c.y - h / 2) / TILE); y <= Math.floor((c.y + h / 2) / TILE); y++) for (let x = Math.floor((c.x - w / 2) / TILE); x <= Math.floor((c.x + w / 2) / TILE); x++) {
    if (y < 0 || y >= n) continue; out.push({ z, x: ((x % n) + n) % n, y, left: w / 2 + x * TILE - c.x, top: h / 2 + y * TILE - c.y }); }
  return out.length > max ? [] : out;
}
/** The drawn ground (features.mapGround, 27 Dec): the grid lines of the view, one at every tile edge, so they follow the zoom and move with the map; none for an absurd view. */
export function groundLines(mid: At, z: number, w: number, h: number): { xs: number[]; ys: number[] } {
  const t = tilesFor(mid, z, w, h, 400); const r1 = (n: number) => Math.round(n * 10) / 10;
  return { xs: [...new Set(t.map(x => r1(x.left)))].filter(x => x > 0 && x < w).sort((a, b) => a - b), ys: [...new Set(t.map(x => r1(x.top)))].filter(y => y > 0 && y < h).sort((a, b) => a - b) };
}
export const tileUrl = (tpl: string, t: Tile) => tpl.trim().replace('{z}', String(t.z)).replace('{x}', String(t.x)).replace('{y}', String(t.y)).replace('{s}', 'a');
/** Pins inside the view, nearest the middle first, at most `n`: a crowded map stays readable and light. */
export const pinsIn = (items: TravelItem[], mid: At, z: number, w: number, h: number, n = 40) =>
  items.map(i => ({ i, ...pinAt(i, mid, z, w, h) })).filter(p => p.left >= 0 && p.left <= w && p.top >= 0 && p.top <= h)
    .sort((a, b) => Math.hypot(a.left - w / 2, a.top - h / 2) - Math.hypot(b.left - w / 2, b.top - h / 2)).slice(0, n);

// VibeMap offline (owner 13 Dec 2026; off): one city's background pictures and public places kept on the phone.
export type ZoomRange = { z: number; x0: number; x1: number; y0: number; y1: number; n?: number };
export type Pack = { area: string; tiles: { url: string; credit: string }; mid: At; radiusKm: number; count: number; zooms: ZoomRange[]; places: TravelItem[] };
export type SavedMap = { area: string; at: number; count: number; mid: At; credit: string; zooms: ZoomRange[]; places: TravelItem[] };
/** Every picture of a pack. More than `max` gives none: the server's limit is checked again on the phone. */
export function packTiles(zooms: ZoomRange[], max = 3000): { z: number; x: number; y: number }[] {
  const out: { z: number; x: number; y: number }[] = [];
  for (const q of zooms) { if (!(q.x1 >= q.x0 && q.y1 >= q.y0)) return [];
    for (let x = q.x0; x <= q.x1; x++) for (let y = q.y0; y <= q.y1; y++) { out.push({ z: q.z, x, y }); if (out.length > max) return []; } }
  return out;
}
export const tileName = (t: { z: number; x: number; y: number }) => `${t.z}_${t.x}_${t.y}`;
/** A folder name from a city name: letters and digits only, so a name can never leave the map folder. A name in another script gets a number made from its letters: two such cities never share (and delete) one folder. */
export const areaDir = (area: string) => { const a = area.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);
  return /[^\x00-\x7f]/.test(area) ? `${a || 'city'}-${[...area].reduce((h, c) => (h * 31 + c.codePointAt(0)!) >>> 0, 7).toString(36)}` : a || 'city'; };
/** The saved city that holds this picture, if any. */
export const holderOf = (saved: SavedMap[], t: { z: number; x: number; y: number }) =>
  saved.find(s => s.zooms.some(q => q.z === t.z && t.x >= q.x0 && t.x <= q.x1 && t.y >= q.y0 && t.y <= q.y1)) ?? null;
/** A rough size before saving (about 20 KB a picture), in MB, at least 1. An estimate, shown as "about". */
export const packMb = (count: number) => Math.max(1, Math.round(count * 20 / 1024));
/** Saved places near the middle of the view, for a map opened with no network. */
export const savedPlacesNear = (saved: SavedMap[], mid: At, km = 30) => saved.filter(s => Math.hypot((s.mid.lat - mid.lat) * 111, (s.mid.lng - mid.lng) * 111 * Math.cos(mid.lat * Math.PI / 180)) <= km).flatMap(s => s.places);
/** Too many pictures failed (more than 1 in 20): the save is not kept, so a half map is never shown as saved. */
export const saveFailed = (failed: number, total: number) => total <= 0 || failed * 20 > total;

/** Ads: the zoom level at which a circle of `km` fits a box `px` wide with a little room, and the circle's size on it. */
export function fitCircle(at: At, km: number, px: number): { z: number; r: number } {
  const perPx = (z: number) => 40075 * Math.cos(clampLat(at.lat) * Math.PI / 180) / (TILE * 2 ** z);       // km shown by one point at this latitude
  let z = Z_MAX; while (z > Z_MIN && (km * 2) / perPx(z) > px * 0.8) z--;
  return { z, r: km / perPx(z) };
}

/** Near me: the layer name the server knows for a group, and the zoom that shows about 5 km around a point. */
export const nearLayer = (key: string) => `near:${key}`;
export const NEAR_ZOOM = 14;
export const NEAR_ICON: Record<string, string> = { food: 'gift', shops: 'shop', fuel: 'bolt', money: 'cash', health: 'shield', views: 'compass', road: 'flag' };
// Customer reviews of a place (travelReviews): only LoopVib people's own, so "No reviews yet" is the usual start.
export type PlaceReview = { id: string; rating: number; text: string; author: { id: string; name: string } | null };
export type PlaceReviewList = { avg: number | null; count: number; items: PlaceReview[]; mine: PlaceReview | null };
export const starLine = (avg: number | null, count: number) => !count || avg == null ? 'No reviews yet. Be the first.' : `${avg.toFixed(1)} of 5 · ${count} ${count === 1 ? 'review' : 'reviews'} by LoopVib people`;

// Find a town or village (server switch travelVillages, OFF): India Post's open list. The point only moves the map; it is never shown as numbers.
export type Village = { name: string; district: string; state: string; pin: string; lat: number; lng: number };
export const VILLAGE_ZOOM = 13;
export const findable = (q: string) => { const n = q.trim().length; return n >= 2 && n <= 60; };
export const villageLine = (v: Village) => [v.district, v.state, v.pin].filter(Boolean).join(' · ');

// Add a place / report a mistake (server switch travelSuggest, OFF). The kinds come from the server; these only say when Send may be pressed.
export type SuggestKind = { kind: string; name: string };
export const addReady = (name: string, kind: string) => name.trim().length >= 2 && !!kind;
export const fixReady = (note: string) => note.trim().length >= 5;

// Places looked at before (server switch travelHistory, OFF). Kept on this phone only, never sent; public places, not where the person was.
export type Seen = { id: string; name: string; kind: string; lat: number; lng: number; at: number };
export const SEEN_MAX = 30;
export const withSeen = (list: Seen[], p: { id: string; name: string; kind: string; lat: number; lng: number }, now: number): Seen[] =>
  [{ id: p.id, name: p.name, kind: p.kind, lat: p.lat, lng: p.lng, at: now }, ...list.filter(x => x.id !== p.id)].slice(0, SEEN_MAX);
export const seenFrom = (raw: string | null): Seen[] => { try { const a = JSON.parse(raw ?? '[]'); return Array.isArray(a) ? a.filter(x => x && typeof x.id === 'string' && typeof x.name === 'string' && Number.isFinite(x.lat) && Number.isFinite(x.lng)).slice(0, SEEN_MAX) : []; } catch { return []; } };

// Owner 14 Dec 2026 (TRAVEL_14DEC 2-7): rental, chargers, night and public groups, one filter, the map's own name.
export type PlaceMore = { wheels?: number[]; fuel?: string[]; plugs?: string[]; rent?: string; fee?: string; spaces?: number };
export type FilterInfo = { wheels: number[]; fuel: string[]; plugs: string[] };
export type MapFilter = { km?: number; open?: boolean; h24?: boolean; wheels?: number; fuel?: string; plug?: string; rent?: boolean };
export const MAP_NAME = 'VibeMap';
export const mapName = (i: { mapName?: string } | null | undefined) => (i?.mapName ?? '').trim() || MAP_NAME;
export const MORE_ICON: Record<string, string> = { rental: 'motion', charge: 'bolt', night: 'star', public: 'globe', fit: 'motion', parking: 'pin' };
export const PLUG_NAMES: Record<string, string> = { ccs2: 'CCS2', type2: 'Type 2', socket: 'Plain socket', swap: 'Battery swap', chademo: 'CHAdeMO' };
export const FUEL_NAMES: Record<string, string> = { petrol: 'Petrol', diesel: 'Diesel', electric: 'Electric', cng: 'CNG' };
export const wheelName = (n: number) => `${n} wheeler`;
export const KM_STEPS = [2, 5, 10, 25];
const RENTAL = new Set(['car_rental', 'motorcycle_rental', 'scooter_rental', 'bicycle_rental', 'auto_rental']);
export const filterOn = (f: MapFilter) => !!(f.km || f.open || f.h24 || f.wheels || f.fuel || f.plug || f.rent);
/** The filter as the server reads it. Empty when nothing is chosen. */
export const filterQuery = (f: MapFilter) => [f.km ? `km=${f.km}` : '', f.open ? 'open=true' : '', f.h24 ? 'h24=true' : '', f.wheels ? `wheels=${f.wheels}` : '', f.fuel ? `fuel=${f.fuel}` : '', f.plug ? `plug=${f.plug}` : '', f.rent ? 'rent=true' : '']
  .filter(Boolean).map(x => `&${x}`).join('');
/** Which choices make sense for a group: plugs only for chargers, rent only for rental. */
export const filterParts = (layer: string) => { const g = layer.startsWith('near:') ? layer.slice(5) : ''; const ok = !!g && g !== 'road';
  return { ok, vehicle: g === 'rental' || g === 'charge', fuel: g === 'rental', plug: g === 'charge', rent: g === 'rental' }; };
/** A filter choice that doesn't belong to the new group is dropped when the group changes. */
export const filterFor = (f: MapFilter, layer: string): MapFilter => { const p = filterParts(layer); if (!p.ok) return {};
  return { km: f.km, open: f.open, h24: f.h24, wheels: p.vehicle ? f.wheels : undefined, fuel: p.fuel ? f.fuel : undefined, plug: p.plug ? f.plug : undefined, rent: p.rent ? f.rent : undefined }; };
/** Pins (features.mapClusters, 28 Dec): pins closer than px on the screen become one round pin with a count. Greedy from the middle out, so the
 * nearest pin keeps its own place; a group sits at the mean of its pins. A tap on a group zooms in on it (see screenAt). */
export type PinSpot<T> = { i: T; left: number; top: number };
export type PinGroup<T> = { key: string; left: number; top: number; n: number; of: PinSpot<T>[] };
export function clusterPins<T>(pins: PinSpot<T>[], px: number): { single: PinSpot<T>[]; groups: PinGroup<T>[] } {
  const taken = new Set<number>(); const single: PinSpot<T>[] = []; const groups: PinGroup<T>[] = [];
  pins.forEach((p, a) => { if (taken.has(a)) return; taken.add(a);
    const of = [p]; pins.forEach((q, b) => { if (!taken.has(b) && Math.hypot(q.left - p.left, q.top - p.top) < px) { taken.add(b); of.push(q); } });
    if (of.length < 2) { single.push(p); return; }
    const left = of.reduce((t, q) => t + q.left, 0) / of.length, top = of.reduce((t, q) => t + q.top, 0) / of.length;
    groups.push({ key: `g:${Math.round(left)}:${Math.round(top)}:${of.length}`, left, top, n: of.length, of }); });
  return { single, groups };
}
/** The place under a point of the map's picture. */
export const screenAt = (mid: At, z: number, w: number, h: number, left: number, top: number): At => pan(mid, z, w / 2 - left, h / 2 - top);
/** How many pins must fit before pins are grouped: with a few, every pin shows on its own. */
export const CLUSTER_FROM = 8;

/** Saved filters (features.mapSavedFilters, 28 Dec): a filter choice kept on this phone under a short name, for one group of places. Nothing is sent. */
export type SavedFilter = { name: string; layer: string; flt: MapFilter; at: number };
export const MAX_SAVED_FILTERS = 6;
/** The filter's own words, as a name: "5 km · Open now · Petrol". */
export const filterName = (f: MapFilter) => [f.km ? `${f.km} km` : '', f.open ? 'Open now' : '', f.h24 ? '24 hours' : '', f.wheels ? wheelName(f.wheels) : '', f.fuel ? FUEL_NAMES[f.fuel] ?? f.fuel : '', f.plug ? PLUG_NAMES[f.plug] ?? f.plug : '', f.rent ? 'Rent given' : '']
  .filter(Boolean).join(' · ').slice(0, 60);
export const sameFilter = (a: MapFilter, b: MapFilter) => filterQuery(a) === filterQuery(b);
/** The list with one more saved filter: a repeat of the same choice for the group is not kept twice; the oldest goes when the list is full. */
export const withSaved = (all: SavedFilter[], layer: string, flt: MapFilter, at: number): SavedFilter[] => {
  if (!filterOn(flt) || all.some(s => s.layer === layer && sameFilter(s.flt, flt))) return all;
  return [...all, { name: filterName(flt), layer, flt: filterFor(flt, layer), at }].slice(-MAX_SAVED_FILTERS); };
export const withoutSaved = (all: SavedFilter[], layer: string, flt: MapFilter) => all.filter(s => !(s.layer === layer && sameFilter(s.flt, flt)));
export const savedFor = (all: SavedFilter[], layer: string) => all.filter(s => s.layer === layer);
export const savedFrom = (raw: string | null): SavedFilter[] => { try { const a = JSON.parse(raw ?? '[]'); return Array.isArray(a) ? a.filter(x => x && typeof x.name === 'string' && typeof x.layer === 'string' && x.flt && typeof x.flt === 'object').slice(0, MAX_SAVED_FILTERS) : []; } catch { return []; } };

/** What the open data says about a rental place or a charger. A missing detail reads "not known": never a guess. */
export function moreLines(kind: string, more?: PlaceMore | null): string[] {
  if (kind === 'parking') return [`Fee: ${more?.fee === 'yes' ? 'you pay' : more?.fee === 'no' ? 'free of charge' : 'not known'}`, ...(more?.spaces ? [`Spaces: ${more.spaces}`] : []), 'We can\'t tell if a place is free right now.'];
  const rental = RENTAL.has(kind), charger = kind === 'charging_station'; if (!rental && !charger) return [];
  const m = more ?? {}; const list = (a: unknown[] | undefined, name: (x: any) => string) => a?.length ? a.map(name).join(', ') : 'not known';
  const out = [`Vehicles: ${list(m.wheels, wheelName)}`];
  if (rental) { out.push(`Fuel: ${list(m.fuel, x => FUEL_NAMES[x] ?? x)}`); out.push(m.rent ? `Rent: ${m.rent} · pay at the shop` : 'Rent: not known. Ask the shop.'); }
  if (charger) { out.push(`Plugs: ${list(m.plugs, x => PLUG_NAMES[x] ?? x)}`); out.push('We can\'t tell if a charger is free right now.'); }
  return out;
}
/** The map's credit shows for a moment when the map opens, then waits behind the small "i". It can't be switched off. */
export const CREDIT_MS = 5000;

// Travel home (owner 14 Dec 2026, TRAVEL_14DEC 1): big buttons, and All India > state > district > town. Never asks for the person's place.
export type HomeInfo = { mapName: string; buttons: { key: string; name: string }[]; search: boolean; streets?: boolean; forYou?: boolean; ask?: boolean; cities: { area: string; places: number }[] };
export const HOME_ICON: Record<string, string> = { map: 'layers', fuel: 'bolt', health: 'heart', food: 'gift', views: 'compass', rental: 'motion', charge: 'bolt', public: 'globe', fit: 'motion', night: 'star',
  travelBus: 'layers', travelMetro: 'layers', emergency: 'shield', list: 'bookmark', trips: 'calendar', cost: 'cash', go: 'compass', local: 'book', drive: 'bolt', parking: 'pin', listings: 'calendar', requests: 'check' };
/** Where a home button goes: its own page, or the map opened on that group. */
export function homeTarget(key: string, side: string): { route: string; params: Record<string, unknown> } {
  if (key === 'emergency') return { route: 'Emergency', params: { side } };
  if (key === 'drive') return { route: 'DriveAlerts', params: { side } };
  if (key === 'list') return { route: 'TravelList', params: { side } };
  if (key === 'trips') return { route: 'Trips', params: { side } };
  if (key === 'local') return { route: 'LocalGuide', params: { side } };
  if (key === 'cost') return { route: 'TripCost', params: { side } };
  if (key === 'go') return { route: 'WaysToGo', params: { side } };
  if (key === 'listings') return { route: 'StayFind', params: {} };
  if (key === 'requests') return { route: 'TravelRequests', params: {} };
  if (key === 'map') return { route: 'CityMap', params: { side } };
  return { route: 'CityMap', params: { side, layer: key.startsWith('travel') ? key : nearLayer(key) } };
}
/** A layer named in the link is used only if this person's map really has it. */
export const startLayer = (want: unknown, i: { layers: string[]; near?: { key: string }[]; more?: { key: string }[] }) => {
  if (typeof want !== 'string') return null;
  const has = i.layers.includes(want) || [...(i.near ?? []), ...(i.more ?? [])].some(g => nearLayer(g.key) === want);
  return has ? want : null;
};
export type Crumb = { state?: { code: string; name: string }; district?: { id: string; name: string } };
export const browseUrl = (side: string, c: Crumb) => `/travel/browse?side=${side}${c.district ? `&district=${encodeURIComponent(c.district.id)}` : c.state ? `&state=${c.state.code}` : ''}`;
export const crumbLine = (c: Crumb) => ['All India', c.state?.name, c.district?.name].filter(Boolean).join(' › ');
/** The chosen group first, the rest in the server's order. */
export const activeFirst = <G extends { key: string }>(groups: G[], layer: string): G[] => [...groups.filter(g => nearLayer(g.key) === layer), ...groups.filter(g => nearLayer(g.key) !== layer)];

// 3D look (server switch travelMap3d, OFF): the same flat map pictures on a tilted plane. The plane is drawn bigger than the window so its far edge
// and sides never show empty; pins are turned back so they stand upright. No new data and no new package.
export const TILT = { deg: 50, perspective: 900, grow: 1.7, lift: 0.14 };
/** The size and place of the drawing plane inside a w x h window: the window itself when flat. */
export function plane(w: number, h: number, tilted: boolean) {
  if (!tilted) return { w, h, left: 0, top: 0 };
  const pw = Math.round(w * TILT.grow), ph = Math.round(h * TILT.grow);
  return { w: pw, h: ph, left: Math.round((w - pw) / 2), top: Math.round((h - ph) / 2 - h * TILT.lift) };
}

/** 29 Dec: what the empty map says. The server sends noKinds when every kind of place is switched off for this person: then "no places here" would be untrue. */
export const emptyKey = (noKinds: boolean): 'no_kinds' | 'none_here' => (noKinds ? 'no_kinds' : 'none_here');

/** Owner 29 Dec, the photoreal style on the 3D look (features.photorealStyle): a sky that darkens upward, a glow at the horizon, haze over the far ground and a soft shadow under each pin, all flat bands the phone draws in a moment. top/height as a share of the tilted plane's height. */
export type SkyBand = { top: number; height: number; colour: string; alpha: number };
export function skyLayers(dark: boolean): SkyBand[] {
  const sky = dark ? '#0B1630' : '#2E6FB5', glow = dark ? '#F2B35C' : '#FFE9B8', haze = dark ? '#1C2B4A' : '#DCE9F6'; const out: SkyBand[] = [];
  for (let j = 0; j < 6; j++) out.push({ top: j * 0.05, height: 0.051, colour: sky, alpha: Math.round((0.5 - j * 0.08) * 100) / 100 });      // the sky: strongest at the top, gone by a third down
  out.push({ top: 0.27, height: 0.06, colour: glow, alpha: 0.14 }, { top: 0.25, height: 0.1, colour: glow, alpha: 0.08 }, { top: 0.22, height: 0.16, colour: glow, alpha: 0.04 });      // the horizon bloom
  for (let j = 0; j < 4; j++) out.push({ top: 0.33 + j * 0.06, height: 0.061, colour: haze, alpha: Math.round((0.16 - j * 0.04) * 100) / 100 });      // haze over the far ground
  return out;
}
export const pinShadow = (size: number) => ({ width: Math.round(size * 1.4), height: Math.round(size * 0.42), radius: Math.round(size * 0.21), alpha: 0.28 });
