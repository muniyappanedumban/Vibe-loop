// Buttons on/off (Screen switches): pure parts, tested in test/buttonList.test.ts. Saved in the config layer as
// `buttons` = { [screen or "*"]: { [English words]: false } }; the server refuses a must-have button (backend/app/button_rules.py).
export type Listed = { screen: string; part: string; essential: boolean; buttons: { words: string; must: boolean }[] };
export type Saved = Record<string, Record<string, boolean>>;
export const plainPart = (p: string) => (p === 'AdsWebsite' ? 'Ads Manager website' : p.replace(/([a-z0-9])([A-Z])/g, '$1 $2'));
/** Off in this layer, or off above it and not put back on here. */
export const isOff = (mine: Saved | undefined, above: Saved | undefined, screen: string, words: string) => (mine?.[screen]?.[words] ?? above?.[screen]?.[words]) === false;
export function setButton(mine: Saved | undefined, above: Saved | undefined, screen: string, words: string, on: boolean): Saved | undefined {
  const { [words]: _, ...rest } = mine?.[screen] ?? {}; const aboveOff = above?.[screen]?.[words] === false;
  const next = on ? (aboveOff ? { ...rest, [words]: true } : rest) : { ...rest, [words]: false };
  const { [screen]: _s, ...others } = mine ?? {}; const out = Object.keys(next).length ? { ...others, [screen]: next } : others;
  return Object.keys(out).length ? out : undefined;
}
/** The parts to show: by words or by page, or only what is off. */
export function pick(list: Listed[], q: string, off: (screen: string, words: string) => boolean, onlyOff: boolean): Listed[] {
  const t = q.trim().toLowerCase();
  return list.map(p => ({ ...p, buttons: p.buttons.filter(b => (!onlyOff || off(p.screen, b.words)) && (!t || (plainPart(p.part) + ' ' + p.part + ' ' + b.words).toLowerCase().includes(t))) }))
    .filter(p => p.buttons.length).sort((a, b) => plainPart(a.part).localeCompare(plainPart(b.part)));
}
