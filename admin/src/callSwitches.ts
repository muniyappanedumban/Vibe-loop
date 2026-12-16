// R132 screen 54: calls per app, account type and plan, as ordinary config layers (vibeloop2 69ae7ad1c). Pure; test/callSwitches.test.ts.
export type Layer = { features?: Record<string, boolean> } & Record<string, unknown>;
export const CALLS: [string, string][] = [['calls', 'Voice and video calls'], ['groupCalls', 'Group calls'], ['callHold', 'Hold'], ['callDirectChat', 'Messages in calls'], ['callEmoji', 'Emoji in calls'], ['callSayName', 'Say who is calling'], ['callEffects', 'Call effects'],
  ['callRinging', 'Ringing on a locked phone'], ['callQuickReply', 'Answer with a message'], ['callWaiting', 'A second person calls'], ['callMini', 'Small call window'], ['callAddPeople', 'Add people to a call'], ['callNoAnswer', 'After no answer'],
  ['callScreenShare', 'Screen share'], ['callSummaryShare', 'Share call summaries']];
export type SumRules = { ways: string[]; keepDays: number; linkDays: number };
export const WAYS: [string, string][] = [['chat', 'Send to a chat'], ['pdf', 'PDF'], ['docx', 'Word'], ['png', 'Photo'], ['link', 'Link']];
/** null: these rules can be saved. */
export const sumProblem = (r: SumRules): string | null => !Number.isInteger(r.keepDays) || r.keepDays < 1 || r.keepDays > 365 ? 'Keep summaries for 1 to 365 days' : !Number.isInteger(r.linkDays) || r.linkDays < 1 || r.linkDays > 30 ? 'A link can live for 1 to 30 days' : null;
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
