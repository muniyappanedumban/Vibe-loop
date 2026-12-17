// The rule "a parent approves before someone under 18 posts or writes" (safety.parentalConsent, OFF), for everyone and for one region or city, as ordinary
// config layers: the same ones the User App Settings write. Pure; test/parentSwitch.test.ts.
export type SafeLayer = { safety?: Record<string, unknown> } & Record<string, unknown>;
export type Pick3 = 'same' | 'on' | 'off';
export const KEY = 'parentalConsent';
export const pickOf = (l: SafeLayer | undefined): Pick3 => { const v = l?.safety?.[KEY]; return v === true ? 'on' : v === false ? 'off' : 'same'; };
/** Only this one rule changes in the layer; null: nothing is left, so the layer can go. */
export function withPick(l: SafeLayer | undefined, c: Pick3): SafeLayer | null {
  const { [KEY]: _, ...safety } = l?.safety ?? {}; if (c !== 'same') safety[KEY] = c === 'on';
  const { safety: _s, ...rest } = l ?? {}; const out: SafeLayer = Object.keys(safety).length ? { ...rest, safety } : rest; return Object.keys(out).length ? out : null;
}
/** A city as the layer key the server makes of a person's city: small letters, a dash for a space. null: not a city's name. */
export const cityKey = (t: string): string | null => { const x = t.trim().toLowerCase(); return /^[\p{L}\p{M}][\p{L}\p{M} .'-]{1,39}$/u.test(x) ? `city:${x.replace(/ /g, '-')}` : null; };
