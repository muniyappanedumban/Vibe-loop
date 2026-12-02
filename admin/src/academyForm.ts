// Admin Academy lesson form helpers (pure; test/academyForm.test.ts).
export type Q = { q: string; options: string[]; answer?: number };

/** Remove option j and keep the RIGHT answer pointing at the same text: one before it shifts down; removing the right one itself clears the pick (-1). */
export function removeOption(q: Q, j: number): Q {
  const a = q.answer ?? 0;
  return { ...q, options: q.options.filter((_, k) => k !== j), answer: j < a ? a - 1 : j === a ? -1 : a };
}

/** What stops a save, or null. */
export function lessonProblem(title: string, body: string, qs: Q[]): string | null {
  if (title.trim().length < 3) return 'Title: at least 3 characters';
  if (body.trim().length < 10) return 'Text: at least 10 characters';
  if (qs.some(q => q.q.trim().length < 3 || q.options.length < 2 || q.options.length > 6 || q.options.some(o => !o.trim()))) return 'Each question needs its text and 2–6 filled options';
  if (qs.some(q => q.answer == null || q.answer < 0 || q.answer >= q.options.length)) return 'Pick the right option for every question';
  return null;
}

/** Role boxes: the server's staff roles, plus any role a lesson still names (so it can be seen and unticked). */
export const roleBoxes = (staff: string[], chosen: string[]) => [...staff, ...chosen.filter(r => !staff.includes(r))];
