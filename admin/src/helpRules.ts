// Who sees a help article (HelpRules page): the form and the server's rules. Pure; test/staffDesks.test.ts. Server: support_help.py Rules.
import { istToMs, msToIst, parseList } from './schedules';
export type Rules = { platforms?: string[]; modes?: string[]; langs?: string[]; states?: string[]; districts?: string[]; minAppVersion?: string; maxAppVersion?: string; startAt?: number; endAt?: number; fallback?: string };
export type Form = { platforms: string[]; modes: string[]; langs: string; states: string; districts: string; min: string; max: string; from: string; until: string; fallback: string };
export const toForm = (r: Rules): Form => ({ platforms: r.platforms ?? [], modes: r.modes ?? [], langs: (r.langs ?? []).join(', '), states: (r.states ?? []).join(', '), districts: (r.districts ?? []).join(', '),
  min: r.minAppVersion ?? '', max: r.maxAppVersion ?? '', from: msToIst(r.startAt), until: msToIst(r.endAt), fallback: r.fallback ?? '' });
export const toRules = (f: Form) => ({ platforms: f.platforms, modes: f.modes, langs: parseList(f.langs), states: parseList(f.states), districts: parseList(f.districts),
  minAppVersion: f.min.trim() || null, maxAppVersion: f.max.trim() || null, startAt: istToMs(f.from), endAt: istToMs(f.until), fallback: f.fallback || null });
