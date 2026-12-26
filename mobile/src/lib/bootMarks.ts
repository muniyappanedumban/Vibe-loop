// Boot timing marks (vl7, measure only). Silent unless the build sets EXPO_PUBLIC_BOOT_MARKS=1; then each first mark is logged once as
// "[boot] name +ms" from the moment this file ran (the start of JS). No effect on how the app works.
const ON = process.env.EXPO_PUBLIC_BOOT_MARKS === '1';
const T0 = Date.now();
const seen = new Set<string>();
export function bootMark(name: string) {
  if (!ON || seen.has(name)) return;
  seen.add(name); console.warn(`[boot] ${name} +${Date.now() - T0}ms`);
}
