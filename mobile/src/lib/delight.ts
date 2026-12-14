// M87 (L1771, features.delight, OFF): the greeting changes with the time of day and the day, so the home line isn't the same every visit.
// Pure: the same hour and date always give the same line (no flicker on re-render). Off = today's three lines.
export const PLAIN = (hr: number) => (hr < 12 ? 'Good morning' : hr < 18 ? 'Good afternoon' : 'Good evening');
const LINES: Record<'morning' | 'afternoon' | 'evening' | 'night', [string, string][]> = {
  morning: [['delight.m1', 'Good morning'], ['delight.m2', 'Namaste, a fresh start'], ['delight.m3', 'Chai time? Good morning'], ['delight.m4', 'Rise and glow']],
  afternoon: [['delight.a1', 'Good afternoon'], ['delight.a2', 'Hope lunch was good'], ['delight.a3', 'Halfway through the day']],
  evening: [['delight.e1', 'Good evening'], ['delight.e2', 'Evening glow'], ['delight.e3', 'Time to unwind']],
  night: [['delight.n1', 'Still up?'], ['delight.n2', 'Late-night scroll'], ['delight.n3', 'Good night soon']],
};
export function greeting(hr: number, day: number, on: boolean): [string, string] {
  if (!on) return ['home.greet', PLAIN(hr)];
  const part = hr >= 5 && hr < 12 ? 'morning' : hr >= 12 && hr < 17 ? 'afternoon' : hr >= 17 && hr < 22 ? 'evening' : 'night';
  const l = LINES[part]; return l[((day % l.length) + l.length) % l.length];
}
