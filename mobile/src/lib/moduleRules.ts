// Rules, names, icons and open hours of modules and sections (owner 20 Dec; server module_rules.py, moduleRules OFF). Pure helpers + one hook.

export type L = { en?: string; ta?: string; hi?: string };
export type Hours = { days: number[]; from: string; to: string };
export type RuleItem = { name?: L; icon?: string; rules?: L; mustRead?: boolean; mandatory?: boolean; hours?: Hours[]; prices?: { code: string; lines: string[] }[]; v?: number };
export type RulesCfg = { items: Record<string, RuleItem>; read: Record<string, number>; off: string[] };

/** India time, Monday = 0. */
export const istNow = (d: Date = new Date()) => { const m = (d.getUTCHours() * 60 + d.getUTCMinutes() + 330) % 1440; const dayShift = d.getUTCHours() * 60 + d.getUTCMinutes() + 330 >= 1440 ? 1 : 0; return { day: (d.getUTCDay() + 6 + dayShift) % 7, min: m }; };
const mins = (s: string) => { const [h, m] = s.split(':').map(Number); return h * 60 + m; };
/** No hours = always open. A window past midnight (21:00-02:00) is open on both sides of it. */
export function openNow(hours: Hours[] | undefined, d: Date = new Date()): boolean {
  if (!hours?.length) return true; const { day, min } = istNow(d);
  return hours.some(h => { const a = mins(h.from), b = mins(h.to); const days = h.days?.length ? h.days : [0, 1, 2, 3, 4, 5, 6];
    return a <= b ? days.includes(day) && min >= a && min < b : (days.includes(day) && min >= a) || (days.includes((day + 6) % 7) && min < b); });
}
export const nextOpen = (hours: Hours[] | undefined): string | null => (hours?.length ? hours.map(h => `${h.from}–${h.to}`).join(', ') : null);
export const inLang = (x: L | undefined, lang: string): string => (x?.[lang as keyof L] || x?.en || '').trim();
export const mustAsk = (cfg: RulesCfg | undefined, key: string) => { const it = cfg?.items?.[key]; return !!it?.mustRead && !!inLang(it.rules, 'en') && (cfg?.read?.[key] ?? -1) !== (it.v ?? 0); };

