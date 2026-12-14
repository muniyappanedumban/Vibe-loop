// L1648 My moods over time: pure shaping of GET /me/moods/timeline for the card (no React).
export type MoodWeek = { week: string; moods: Record<string, number> };
export type MoodTimeline = { weeks: MoodWeek[]; totals: Record<string, number> };

/** The moods to show, most used first (ties by name), at most `n`. */
export const topMoods = (d: MoodTimeline, n = 4): string[] =>
  Object.entries(d.totals || {}).filter(([, c]) => c > 0).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, n).map(([m]) => m);

/** One row per week, newest first, weeks with no tagged Drops left out: the week's start, its top mood and the bar share (0..1) of each shown mood. */
export const weekRows = (d: MoodTimeline, shown: string[]) => {
  const max = Math.max(1, ...(d.weeks || []).map(w => Object.values(w.moods || {}).reduce((a, b) => a + b, 0)));
  return [...(d.weeks || [])].reverse().filter(w => Object.keys(w.moods || {}).length > 0).map(w => ({
    week: w.week,
    top: Object.entries(w.moods).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0][0],
    parts: shown.map(m => ({ mood: m, share: (w.moods[m] || 0) / max })),
  }));
};
