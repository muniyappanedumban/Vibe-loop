// Metro and bus lines on the map (server switch travelLines, OFF; owner 16 Dec: for looking only, no booking). Pure words and addresses for components/TransitLines.tsx.
export type NearLine = { set: string; id: string; mode: string; ref: string; name: string; company: string; colour: string; stops: number; near: { name: string; km: number } };
export type LineStop = { name: string; lat: number; lng: number; live: string | null };
export type OneLine = { set: string; id: string; mode: string; ref: string; name: string; company: string; stops: LineStop[]; credit: string; date: string; live: boolean; says: string };
export type StopTimes = { live: boolean; times: number[]; says: string; credit?: string };
export const TRANSIT_LAYERS = ['travelMetro', 'travelBus', 'travelFlights'];
export const hasLines = (layer: string) => layer === 'travelMetro' || layer === 'travelBus';
export const linesUrl = (side: string, layer: string, at: { lat: number; lng: number }) => `/travel/lines?side=${side}&layer=${layer}&lat=${at.lat.toFixed(3)}&lng=${at.lng.toFixed(3)}`;
export const lineUrl = (side: string, l: { set: string; id: string }) => `/travel/lines/${encodeURIComponent(l.set)}/${encodeURIComponent(l.id)}?side=${side}`;
export const timesUrl = (side: string, l: { set: string; id: string }, stop: string) => `/travel/lines/${encodeURIComponent(l.set)}/${encodeURIComponent(l.id)}/times?side=${side}&stop=${encodeURIComponent(stop)}`;
export const lineTitle = (l: { ref: string; name: string }) => (l.ref && !l.name.toLowerCase().includes(l.ref.toLowerCase()) ? `${l.ref} · ${l.name}` : l.name);
/** "Now, 4 min, 12 min": only what the feed said. */
export const timesLine = (xs: number[], now: string) => xs.map(m => (m < 1 ? now : `${m} min`)).join(', ');
