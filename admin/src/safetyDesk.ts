// R132 screens 61-63 (safety_rules.py): alerts, actions on an account, and rules that can only get stricter. Pure; test/r132Desks.test.ts.
export type Alert = { id: string; at: number; app: string; type: string; uid: string; status: string; urgent: boolean };
export type Rules = { rules: Record<string, Record<string, string>>; warningsBeforeSuspend: number; newAccountDays?: number; locked: Record<string, string>; actions: string[]; apps: string[]; honestLimit: string; suspendDays?: number[]; anyDays?: boolean; quiet?: boolean; deviceBlock?: boolean };
export const ACTION_TEXT: Record<string, string> = { block: 'Block', block_alert: 'Block + alert', block_urgent: 'Block + urgent alert', block_suspend: 'Block + suspend' };
export const TYPE_TEXT: Record<string, string> = { adult_sexual: 'Adult content', csam: 'Child safety', terrorism: 'Violent extremism', illegal_goods: 'Illegal goods', gambling: 'Gambling', hate_threats: 'Hate and threats' };

/** A locked rule offers only its own action or a stricter one (the server refuses the rest). */
export const allowed = (r: Pick<Rules, 'locked' | 'actions'>, cat: string) => r.actions.slice(Math.max(0, r.actions.indexOf(r.locked[cat])));
export const lengthProblem = (text: string, min: number) => { const n = text.trim().length; return n < min ? `Write at least ${min} characters` : n > 300 ? 'Up to 300 characters' : null; };
