// Admin > Screen switches > Buttons: which single buttons are off. app-config `buttons` = { [screen or '*']: { [English words]: false } }.
// The server never sends a must-have one as off (backend/app/button_rules.py). Hiding a button only takes away the way in; the feature
// switch closes the server's side. Pure logic, tested in test/buttons.test.ts.
export type ButtonCfg = Record<string, Record<string, boolean>>;
/** Words on the screen in another language or with the plain names -> the English words the admin sees. Filled by lib/config.ts. */
const english = new Map<string, string>();
export const rememberWords = (shown: string, en: string) => { if (shown !== en && en.length <= 80 && english.size < 8000) english.set(shown, en); };

const off = new WeakMap<object, Map<string, Set<string>>>();
const table = (cfg: ButtonCfg) => { let m = off.get(cfg); if (!m) { m = new Map(Object.entries(cfg).map(([s, v]) => [s, new Set(Object.keys(v ?? {}).filter(k => v[k] === false))])); off.set(cfg, m); } return m; };
/** A list line's label is "title, note" and a bell's is "Alerts, 3 new": the words before the first comma count too. */
const names = (label: string) => { const l = label.trim(); const cut = l.indexOf(', '); const a = cut > 0 ? [l, l.slice(0, cut)] : [l]; return [...a, ...a.map(x => english.get(x)).filter((x): x is string => !!x)]; };
export function buttonOff(cfg: ButtonCfg | undefined, screen: string | undefined, label: string | undefined): boolean {
  if (!cfg || !label) return false; const m = table(cfg); if (!m.size) return false;
  const here = screen ? m.get(screen) : undefined, all = m.get('*'); return (!!here || !!all) && names(label).some(n => here?.has(n) || all?.has(n));
}
