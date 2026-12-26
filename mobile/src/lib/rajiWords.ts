// What the person's own RAJI switches, rules and lists are called on RAJI's pages (screens/RjiAi.tsx), in the words of what they do. No page, no server call.
type T = (key: string, en: string) => string;
const K = 'app.lib.rajiWords.';

/** One line of "What RAJI may do". `keys`: the switches behind it (backend rji_ai.USER_SWITCHES). The first is its own; the others must be on too or it can't work, so switching the line on
 *  switches them on as well, and the line only shows "on" when it really works. */
export type May = { keys: string[]; label: string };
export type MayGroup = { id: string; title: string; rows: May[] };
export const isOn = (m: May, sw: Record<string, boolean | undefined>): boolean => m.keys.every(k => sw[k] !== false);
export const change = (m: May, v: boolean): Record<string, boolean> => Object.fromEntries((v ? m.keys : m.keys.slice(0, 1)).map(k => [k, v]));

/** Only the parts that are open for this person: a switch for something that isn't there would do nothing. */
export function mayGroups($t: T, part: (feature: string) => boolean, o: { ads: boolean; calls: boolean }): MayGroup[] {
  const all: [string, string, [string | false, string[], string][]][] = [
    ['talk', $t(K + 'g_talk', 'Talk and help'), [
      ['rjiChat', ['chat'], $t(K + 'chat', 'Chat with me')],
      ['rjiVoice', ['voice', 'microphone'], $t(K + 'voice', 'Talk with me by voice')],
      ['rjiVoice', ['microphone'], $t(K + 'microphone', 'Use my microphone')],
      ['rjiVoice', ['voiceReplies'], $t(K + 'voice_replies', 'Say its answers aloud')],
      ['rjiSupport', ['support'], $t(K + 'support', 'Help me with LoopVib')],
      ['rjiSupport', ['accountChecks'], $t(K + 'account_checks', 'Look up my plan, payments and tickets when I ask')],
      ['rjiVision', ['pictures'], $t(K + 'pictures', 'Describe the pictures I show it')],
      ['rjiMemory', ['memory'], $t(K + 'memory', 'Remember what I tell it to')],
      ['rjiShield', ['shield'], $t(K + 'shield', 'Warn me about scams and fakes')]]],
    ['do', $t(K + 'g_do', 'Do things for me'), [
      ['rjiScheduling', ['scheduling'], $t(K + 'scheduling', 'Remind me and plan things for later')],
      ['rjiScheduling', ['notifications', 'scheduling'], $t(K + 'notifications', 'Sum up my notifications')],
      ['rjiAutomation', ['background'], $t(K + 'background', 'Follow my rules by itself')],
      ['rjiMessaging', ['autoReply', 'messaging'], $t(K + 'auto_reply', 'Write replies to messages')],
      ['rjiSocial', ['autoComments', 'social'], $t(K + 'auto_comments', 'Write replies to comments')],
      ['rjiSocial', ['autoPost', 'social'], $t(K + 'auto_post', 'Post for me')],
      [o.ads && 'rjiAds', ['ads'], $t(K + 'ads', 'Help with my ads')]]],
    ['phone', $t(K + 'g_phone', 'On this phone'), [
      ['rjiPhone', ['phone'], $t(K + 'phone', 'Set alarms and start calls')],
      ['rjiPhone', ['externalApps', 'phone'], $t(K + 'external_apps', 'Open other apps')],
      ['rjiPhone', ['sms', 'phone'], $t(K + 'sms', 'Write text messages (SMS)')],
      [o.calls && 'rjiPhone', ['calls', 'autoAnswer'], $t(K + 'calls', 'Answer for me when I miss a call')]]],
    ['make', $t(K + 'g_make', 'Videos and voice'), [
      ['rjiVideo', ['video'], $t(K + 'video', 'Help with my videos')],
      ['rjiStudio', ['avatarVideo'], $t(K + 'avatar_video', 'Make clips from my photo')],
      ['rjiStudio', ['voiceClone'], $t(K + 'voice_clone', 'Speak in a copy of my voice')]]],
  ];
  return all.map(([id, title, rows]) => ({ id, title, rows: rows.filter(([f]) => f && part(f)).map(([, keys, label]) => ({ keys, label })) })).filter(g => g.rows.length);
}
/** Switches that aren't on that page, and why. */
export const ELSEWHERE: Record<string, string> = { web: 'its own line under Main', sites: 'the Help with websites page', email: 'RAJI has no e-mail part yet: a switch would do nothing' };

export type Approval = 'suggest' | 'approve' | 'chat' | 'auto';
/** How far RAJI may go without asking (rji_auto.may_self_send): the name and what it means. */
export const approvals = ($t: T): { id: Approval; name: string; line: string }[] => [
  { id: 'suggest', name: $t(K + 'ap_suggest', 'Only suggest'), line: $t(K + 'ap_suggest_line', 'RAJI writes a draft. You copy it or send it yourself.') },
  { id: 'approve', name: $t(K + 'ap_approve', 'Ask me first'), line: $t(K + 'ap_approve_line', 'RAJI gets it ready and waits for your yes.') },
  { id: 'chat', name: $t(K + 'ap_chat', 'Only chats I pick'), line: $t(K + 'ap_chat_line', 'In the chats you pick, RAJI answers by itself where your rules say so. Everywhere else it asks you.') },
  { id: 'auto', name: $t(K + 'ap_auto', 'By itself'), line: $t(K + 'ap_auto_line', 'RAJI answers by itself where one of your rules says so.') },
];

export type RuleLook = { mode?: string; when?: string; then?: string; keywords?: string[]; inMin?: number };
export const modeName = ($t: T, m: string): string => approvals($t).find(x => x.id === m)?.name ?? m;
export const whenName = ($t: T, w: string): string => (w === 'always' ? $t(K + 'w_always', 'Always') : w === 'away' ? $t(K + 'w_away', 'When I am away') : w === 'keywords' ? $t(K + 'w_keywords', 'When it has these words') : w);
/** "In 3 hours": the wait before a reminder. */
export const waitName = ($t: T, min: number): string => (min < 60 ? $t(K + 'in_min', 'In {n} min') : $t(K + 'in_hours', 'In {n} h')).replace('{n}', String(min < 60 ? min : Math.round(min / 60)));
/** A rule in one line under its name. */
export const ruleWords = ($t: T, r: RuleLook): string => [
  r.when === 'keywords' && r.keywords?.length ? $t(K + 'w_has', 'When it has: {words}').replace('{words}', () => r.keywords!.join(', ')) : whenName($t, r.when ?? 'always'),
  (r.then ?? 'reply') === 'reply' ? modeName($t, r.mode ?? 'approve') : r.then === 'remind' ? waitName($t, r.inMin ?? 60) : ''].filter(Boolean).join(' · ');

export const levelName = ($t: T, l: string): string => (l === 'none' ? $t(K + 'l_none', 'No scam signs found') : l === 'caution' ? $t(K + 'l_caution', 'Be careful') : l === 'warning' ? $t(K + 'l_warning', 'This looks like a scam') : l === 'danger' ? $t(K + 'l_danger', 'Danger: don’t pay or answer') : l);
export const foundIn = ($t: T, kind: string): string => (kind === 'dm' ? $t(K + 'in_message', 'in a message') : kind === 'comment' ? $t(K + 'in_comment', 'in a comment') : kind === 'call' ? $t(K + 'in_call', 'on a call') : kind);
export const clipState = ($t: T, s: string): string => (s === 'done' ? $t(K + 'c_done', 'Ready') : s === 'failed' ? $t(K + 'c_failed', 'It didn’t work') : s === 'engine_waiting' ? $t(K + 'c_waiting', 'Waits: clips aren’t open yet') : $t(K + 'c_making', 'Being made'));

const pick = <V extends string>(rows: [V, string][]): [V, string][] => rows;
export const tabs = ($t: T) => pick([['main', $t(K + 'tab_main', 'Main')], ['voice', $t(K + 'tab_voice', 'Voice')], ['language', $t(K + 'tab_language', 'Language')], ['approvals', $t(K + 'tab_may', 'What RAJI may do')]]);
export const checkKinds = ($t: T) => pick([['message', $t(K + 'k_message', 'Message')], ['payment', $t(K + 'k_payment', 'Payment')], ['document', $t(K + 'k_document', 'Document')], ['link', $t(K + 'k_link', 'Link')], ['contact', $t(K + 'k_contact', 'Contact')]]);
export const adGoals = ($t: T) => pick([['reach', $t(K + 'goal_reach', 'More people see it')], ['sales', $t(K + 'goal_sales', 'Sales')], ['leads', $t(K + 'goal_leads', 'People who leave their number')], ['followers', $t(K + 'goal_followers', 'Followers')], ['visits', $t(K + 'goal_visits', 'Profile visits')],
  ['video', $t(K + 'goal_video', 'Video views')], ['enquiries', $t(K + 'goal_enquiries', 'Questions from buyers')]]);
export const campState = ($t: T, s: string): string => ({ draft: $t(K + 'ad_draft', 'Draft'), pending: $t(K + 'ad_pending', 'Being checked'), changes: $t(K + 'ad_changes', 'Needs a change'), rejected: $t(K + 'ad_rejected', 'Not accepted'), approved: $t(K + 'ad_approved', 'Accepted'),
  active: $t(K + 'ad_active', 'Running'), paused: $t(K + 'ad_paused', 'Paused'), completed: $t(K + 'ad_completed', 'Ended'), cancelled: $t(K + 'ad_cancelled', 'Cancelled') } as Record<string, string>)[s] ?? s;
export const assistKinds = ($t: T) => pick([['summary', $t(K + 'as_summary', 'Make it short')], ['reply', $t(K + 'as_reply', 'Suggest a reply')], ['polish', $t(K + 'as_polish', 'Make it better')], ['tone', $t(K + 'as_tone', 'Change the tone')],
  ['reminders', $t(K + 'as_reminders', 'Find reminders')], ['actions', $t(K + 'as_actions', 'What to do next')], ['draft', $t(K + 'as_draft', 'Write from my points')]]);
export const xlateKinds = ($t: T) => pick([['translate', $t(K + 'as_translate', 'Translate')], ['script', $t(K + 'as_script', 'Hinglish in its own letters')]]);
export const toneNames = ($t: T) => pick([['friendly', $t(K + 'tn_friendly', 'Friendly')], ['formal', $t(K + 'tn_formal', 'Formal')], ['short', $t(K + 'tn_short', 'Short')], ['polite', $t(K + 'tn_polite', 'Polite')], ['confident', $t(K + 'tn_confident', 'Confident')]]);
export const docNames = ($t: T) => pick([['email', $t(K + 'd_email', 'E-mail')], ['letter', $t(K + 'd_letter', 'Letter')], ['coverLetter', $t(K + 'd_cover', 'Cover letter')], ['proposal', $t(K + 'd_proposal', 'Business proposal')], ['script', $t(K + 'd_script', 'Video script')], ['caption', $t(K + 'd_caption', 'Post caption')], ['week', $t(K + 'd_week', 'Plan of the week')]]);
/** One reminder's line: when it rings, how often, or that it is over. A note without a time says so, so nobody waits for it. */
export type Due = { dueAt?: number | null; trigger?: string; when?: string | null; done?: boolean | number | null; held?: boolean };
export const dueWords = ($t: T, r: Due, shown: (ms: number) => string): string => r.done ? $t(K + 'due_done', 'Done') : !r.dueAt ? r.when || $t(K + 'due_none', 'No time set, it doesn’t ring')
  : [shown(r.dueAt), r.trigger === 'daily' ? $t(K + 'due_daily', 'every day') : r.trigger === 'weekly' ? $t(K + 'due_weekly', 'every week') : '', r.held ? $t(K + 'due_held', 'Paused') : ''].filter(Boolean).join(' · ');
/** What a new user can say to RAJI on its first page. */
export const starters = ($t: T): string[] => [$t(K + 'st_show', 'Show my reminders'), $t(K + 'st_remind', 'Remind me to call the customer at 5 pm'), $t(K + 'st_remember', 'Remember my shop closes on Sunday'), $t(K + 'st_payout', 'How do I get my payout?')];
/** Times to tap instead of typing, by Indian time like the server. `say`: what the server reads (rji_auto.parse_when). */
export const times = ($t: T, now = new Date()): { say: string; name: string }[] => {
  const h = new Date(now.getTime() + 5.5 * 3_600_000).getUTCHours(); const out = [{ say: 'in 1 hour', name: $t(K + 't_hour', 'In 1 hour') }];
  if (h < 17) out.push({ say: 'at 6 pm', name: $t(K + 't_evening', 'Today at 6 pm') });
  if (h < 20) out.push({ say: 'at 9 pm', name: $t(K + 't_night', 'Today at 9 pm') });
  return [...out, { say: 'tomorrow at 9 am', name: $t(K + 't_tomorrow', 'Tomorrow at 9 am') }];
};
