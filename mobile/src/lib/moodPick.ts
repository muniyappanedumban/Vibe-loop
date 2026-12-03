// M16 "Pick for me" (features.moodPick, strict OFF): a lens from the post's mood, the time of day and, if the person taps it, the weather.
// There is no free source of real weather, so the app never guesses it. Only lenses the admin allows are picked. Pure.
export type Sky = 'sun' | 'cloud' | 'rain' | null;
export const SKIES: { key: Exclude<Sky, null>; label: string }[] = [{ key: 'sun', label: 'Sunny' }, { key: 'cloud', label: 'Cloudy' }, { key: 'rain', label: 'Rainy' }];
type Part = 'morning' | 'day' | 'evening' | 'night';
export const partOf = (hour: number): Part => (hour >= 5 && hour < 10 ? 'morning' : hour >= 10 && hour < 16 ? 'day' : hour >= 16 && hour < 20 ? 'evening' : 'night');
const BY_SKY: Record<Exclude<Sky, null>, string[]> = { sun: ['sunburst', 'warm', 'citrus'], cloud: ['slate', 'lilac', 'natural'], rain: ['cool', 'ocean', 'arctic'] };
const BY_MOOD: Record<string, string[]> = { Happy: ['citrus', 'peach', 'sunburst'], Funny: ['volt', 'holi', 'citrus'], Inspiring: ['cinematic', 'aurora', 'lightleak'], Relaxing: ['mint', 'matcha', 'lilac'], Emotional: ['blush', 'rosegold', 'vintage'] };
const BY_PART: Record<Part, string[]> = { morning: ['natural', 'peach', 'warm'], day: ['natural', 'citrus', 'portrait'], evening: ['warm', 'dusk', 'ember'], night: ['midnight', 'velvet', 'neon'] };
/** Points: a lens the mood, the weather and the hour agree on wins; earlier in a list counts more. `shown` = the ones already shown, so every tap gives a new lens until all have been seen. */
export function pickLens(mood: string, hour: number, sky: Sky, allowed: string[], shown: string[] = []): string | null {
  const score = new Map<string, number>();
  const add = (l: string[] | undefined, w: number) => (l ?? []).forEach((k, i) => score.set(k, (score.get(k) ?? 0) + w * (3 - i)));
  add(BY_MOOD[mood], 1.2); add(sky ? BY_SKY[sky] : undefined, 1.5); add(BY_PART[partOf(hour)], 1);
  const list = [...score].filter(([k]) => allowed.includes(k)).sort((a, b) => b[1] - a[1]).map(([k]) => k);
  return list.find(k => !shown.includes(k)) ?? list.find(k => k !== shown[shown.length - 1]) ?? list[0] ?? null;
}
export const LENSES_USED = [...new Set([...Object.values(BY_SKY), ...Object.values(BY_MOOD), ...Object.values(BY_PART)].flat())];
