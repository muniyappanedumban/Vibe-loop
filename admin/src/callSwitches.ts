// R132 screen 54: calls per app, account type and plan, as ordinary config layers (vibeloop2 69ae7ad1c). Pure; test/callSwitches.test.ts.
export type Layer = { features?: Record<string, boolean> } & Record<string, unknown>;
export const CALLS: [string, string][] = [['calls', 'Voice and video calls'], ['groupCalls', 'Group calls'], ['callHold', 'Hold'], ['callDirectChat', 'Messages in calls'], ['callEmoji', 'Emoji in calls'], ['callSayName', 'Say who is calling'], ['callEffects', 'Call effects']];
export type CallEmoji = { friends: string[]; work: string[]; class: string[] };
export const FEELS: [keyof CallEmoji, string][] = [['friends', 'Friends'], ['work', 'Work'], ['class', 'Class']];
/** What was typed, as separate emoji: split on spaces or commas. */
export const emojiOf = (t: string): string[] => [...new Set(t.split(/[\s,]+/).filter(Boolean))].slice(0, 8);
export const SCOPES: [string, string][] = [['mode:hush', 'Hush'], ['mode:glow', 'Glow'], ['acct:general', 'Account type: general'], ['acct:professional', 'Account type: professional'], ['acct:organisation', 'Account type: organisation']];
export type Choice = 'same' | 'on' | 'off';
export const choiceOf = (l: Layer | undefined, key: string): Choice => { const v = l?.features?.[key]; return v === true ? 'on' : v === false ? 'off' : 'same'; };
/** Only this one switch changes in the layer; "same" removes it. null: nothing is left, so the layer can go. */
export function withChoice(l: Layer | undefined, key: string, c: Choice): Layer | null {
  const { [key]: _, ...features } = l?.features ?? {}; if (c !== 'same') features[key] = c === 'on';
  const { features: _f, ...rest } = l ?? {}; const out: Layer = Object.keys(features).length ? { ...rest, features } : rest;
  return Object.keys(out).length ? out : null;
}
