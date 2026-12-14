/** Where the phone is now, with an end to the waiting (APK 219: "Share Place" did nothing at all: the phone never answered, and nobody was told).
 *  A fresh position for up to `waitMs`, else the phone's last one if it is recent; null = say so. The place's name is extra: without an answer it stays empty. */
type Pos = { coords: { latitude: number; longitude: number } };
type Api = { getCurrentPositionAsync: (o: object) => Promise<Pos>; getLastKnownPositionAsync: (o: object) => Promise<Pos | null>;
  reverseGeocodeAsync: (p: { latitude: number; longitude: number }) => Promise<{ district?: string | null; name?: string | null; city?: string | null }[]> };
const within = <T>(p: Promise<T>, ms: number): Promise<T | null> => { let t: ReturnType<typeof setTimeout>; return Promise.race([p.catch(() => null), new Promise<null>(r => { t = setTimeout(() => r(null), ms); })]).finally(() => clearTimeout(t)); };
export const RECENT = 10 * 60_000;
export async function placeNow(api: Api, waitMs = 10_000, nameMs = 4000): Promise<{ lat: number; lng: number; name: string } | null> {
  const pos = await within(api.getCurrentPositionAsync({}), waitMs) ?? await within(api.getLastKnownPositionAsync({ maxAge: RECENT }), 2000); if (!pos) return null;
  const { latitude, longitude } = pos.coords; const g = (await within(api.reverseGeocodeAsync({ latitude, longitude }), nameMs))?.[0];
  return { lat: latitude, lng: longitude, name: [g?.district || g?.name, g?.city].filter(Boolean).join(', ') };
}
