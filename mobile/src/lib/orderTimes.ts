// Times of a lift, a parcel or a shop order, one shape for all (server lift_times.py and the shop's orders; liftTimes and shopTimesShown, OFF). `about` is an estimate and always said so; `at` is when it happened; `late` is in minutes.
export type Step = { about: number | null; at: number | null; late: number };
export type Times = Record<string, Step> | null | undefined;
type Tr = (k: string, en: string) => string;
/** Only the steps that have a name; a step nobody knows anything about says so. */
export function timeRows(times: Times, names: Record<string, string>, when: (at: number) => string, t: Tr): { key: string; name: string; text: string; late: string; done: boolean }[] {
  if (!times) return [];
  return Object.keys(names).filter(k => times[k]).map(k => { const s = times[k];
    return { key: k, name: names[k], done: s.at !== null, text: s.at !== null ? when(s.at) : s.about !== null ? t('app.times.about', 'About {t}').replace('{t}', when(s.about)) : t('app.times.unknown', 'Not known yet'), late: s.late > 0 ? t('app.times.late', '{n} min late').replace('{n}', String(s.late)) : '' }; });
}
