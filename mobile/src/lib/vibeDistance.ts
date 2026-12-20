// VibeMap distances and directions (owner 20 Dec: 310 m in the list but 1.8 km in the map app). Pure, so tests can load it.
/** Straight-line distance in km between two points (haversine): what the lists show, never a road distance. */
export const kmBetween = (a: { lat: number; lng: number }, b: { lat: number; lng: number }) => { const r = Math.PI / 180, dLat = (b.lat - a.lat) * r, dLng = (b.lng - a.lng) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLng / 2) ** 2; return 12742 * Math.asin(Math.min(1, Math.sqrt(h))); };
/** Directions to this exact point with its name, in the map app the person chose (Android geo: link); elsewhere a directions link to the same point.
 *  The map app then gives the real walking or driving distance and time. */
export const dirLink = (lat: number, lng: number, name: string | undefined, android: boolean) => android
  ? `geo:${lat},${lng}?q=${lat},${lng}(${encodeURIComponent((name ?? '').replace(/[()]/g, ' ').trim() || 'Place')})`
  : `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
