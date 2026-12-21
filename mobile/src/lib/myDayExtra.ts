// Rules for the My Day ideas (screens/MyDayExtra.tsx). Pure, tested in test/myDayExtra.test.ts.
export type Subject = { name: string; topics: number; done: number; exam: string };
export type Spend = { day: string; amount: number };
const dayN = (d: string) => Math.round(Date.parse(d + 'T00:00:00Z') / 86_400_000);

/** Topics left spread over the days to the exam (exam day not counted); finished or past subjects are left out. */
export function studyPlan(subs: Subject[], today: string): { name: string; today: number; daysLeft: number }[] {
  return subs.map(s => ({ s, d: dayN(s.exam) - dayN(today) })).filter(({ s, d }) => d > 0 && s.done < s.topics)
    .sort((a, b) => a.d - b.d).map(({ s, d }) => ({ name: s.name, today: Math.ceil((s.topics - s.done) / d), daysLeft: d }));
}

/** Money left for the month spread over the days left (today included); today's limit minus today's spends. */
export function spendLeft(month: number, spends: Spend[], today: string): { perDay: number; today: number; spentToday: number } {
  const ym = today.slice(0, 7); const [y, m] = ym.split('-').map(Number); const days = new Date(Date.UTC(y, m, 0)).getUTCDate(); const d = +today.slice(8, 10);
  const before = spends.filter(s => s.day.slice(0, 7) === ym && s.day < today).reduce((a, s) => a + s.amount, 0);
  const spentToday = spends.filter(s => s.day === today).reduce((a, s) => a + s.amount, 0);
  const perDay = Math.floor(Math.max(0, month - before) / (days - d + 1));
  return { perDay, today: perDay - spentToday, spentToday };
}

/** "HH:MM" minus trip and extra minutes, on a 24-hour clock. Null when the input can't be read. */
export function leaveBy(arrive: string, minutes: number, buffer: number): string | null {
  const m = /^(\d{1,2}):(\d{2})$/.exec(arrive || ''); if (!m || !(minutes > 0)) return null;
  const h = +m[1], mi = +m[2]; if (h > 23 || mi > 59) return null;
  const t = ((h * 60 + mi - minutes - buffer) % 1440 + 1440) % 1440;
  return `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`;
}
