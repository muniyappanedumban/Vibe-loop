// R90 Ads Manager goals (server backend/app/ads_goals.py, vibeloop5 0be298ee6). Pure, so node --test covers it (test/goals.test.ts).
export const GOALS = [
  ['reach', 'Reach', 'Show your ad to as many people as possible.'],
  ['engagement', 'Engagement', 'Get taps on your ad.'],
  ['profile_visits', 'Profile visits', 'Bring people to your Glow profile.'],
  ['clicks', 'Clicks', 'Send people to your link.'],
  ['video_views', 'Video views', 'Get your video watched.'],
  ['leads', 'Leads', 'Collect contact details with a lead form.'],
  ['followers', 'Followers', 'Grow your own account. Counts people who followed after seeing the ad.'],
  ['app_installs', 'App installs', 'Needs your measurement key, so installs can be counted.'],
  ['events', 'Event sign-ups', "LoopVib can't count event sign-ups for ads yet. The campaign still runs; results show as not measured."],
  ['discovery', 'Product discovery', 'Get people to look at your store items. Counts taps that open them.'],
  ['enquiries', 'Business enquiries', 'Get people to message you or send a lead form. Counts chats opened from the ad and forms sent.'],
  ['creator_promo', 'Creator promotion', 'Grow your creator account. Counts people who followed after seeing the ad.'],
  ['subscriptions', 'Subscriptions', 'Needs your measurement key, so subscriptions can be counted.'],
  // R191 (server ads_goals NEW_GOALS): each is hidden until the admin offers it (goals_off → goalsOffered)
  ['sales', 'Sales', 'Needs your measurement key, so purchases can be counted.'],
  ['conversions', 'Conversions', 'Needs your measurement key. Counts the actions your site or app reports after the ad.'],
  ['products', 'Product views', 'Get people to look at your items. Counts taps that open them.'],
  ['app_engagement', 'App engagement', 'Needs your measurement key, so app opens can be counted.'],
  ['store_visits', 'Store visits', "LoopVib can't count store visits yet. The campaign still runs; results show as not measured."],
  ['local', 'Local reach', 'Reach people near your business. Counts people reached in the places you choose.'],
  ['word_link', 'Comment a word', 'People comment your word and get your link by message. Counts messages sent and links opened after the ad.'],      // the server offers it only with commentLinkAds
] as const;
export type Goal = typeof GOALS[number][0];
export const goalLabel = (g: string) => GOALS.find(x => x[0] === g)?.[1] ?? String(g ?? '').replace(/_/g, ' ');
/** A /results answer we can show; anything else (an older or stubbed server) shows nothing rather than breaking the page. */
export const isGoalResults = (r: unknown): r is GoalResults => !!r && typeof r === 'object' && !Array.isArray(r) && typeof (r as GoalResults).objective === 'string' && typeof (r as GoalResults).label === 'string' && typeof (r as GoalResults).measured === 'boolean';
export const goalHint = (g: string) => GOALS.find(x => x[0] === g)?.[2] ?? '';

export type GoalResults = { objective: string; label: string; measured: boolean; count: number | null; costPer: number | null; note: string | null; valuePaise?: number | null; returnOnSpend?: number | null };
/** What the Results card says. A goal the server can't measure never shows a number (not even 0). */
export function resultView(r: GoalResults, rupees: (paise: number) => string): { title: string; value: string; note: string } {
  if (r.measured && r.count == null) return { title: r.label, value: 'Hidden', note: r.note ?? 'Too few people to show a number.' };
  if (!r.measured || r.count == null) return { title: r.label, value: 'Not measured', note: r.note ?? "LoopVib can't count this result for ads yet." };
  return { title: r.label, value: r.count.toLocaleString('en-IN'), note: r.costPer == null ? 'No cost per result yet.' : `${rupees(r.costPer)} per result` };
}

/** What came back for each rupee spent: only from values the business reported itself. Nothing reported shows nothing. */
export const returnView = (r: GoalResults, rupees: (paise: number) => string): { value: string; note: string } | null =>
  r.valuePaise && r.returnOnSpend != null ? { value: `${r.returnOnSpend.toLocaleString('en-IN')}×`, note: `${rupees(r.valuePaise)} in results you reported, for what was spent.` } : null;

/** Finished, cancelled or rejected campaigns can be archived (kept for reports and invoices); archived ones can be brought back. */
export const ARCHIVABLE = ['completed', 'cancelled', 'rejected'];
export const canArchive = (status: string) => ARCHIVABLE.includes(status);

export type Pkg = { id: string; name: string; price: number; days: number; objective: string; impressions?: number };
export function pkgSummary(p: Pkg, rupees: (paise: number) => string) {
  return `${rupees(p.price)} · ${p.days} ${p.days === 1 ? 'day' : 'days'} · ${goalLabel(p.objective)}${p.impressions ? ` · about ${p.impressions.toLocaleString('en-IN')} impressions` : ''}`;
}
/** The goals to pick from: those the admin left on, and the one already chosen, marked, so that nothing changes unseen. */
export const goalsOffered = (off: string[] | undefined, now: string): [string, string][] =>
  GOALS.filter(([g]) => g === now || !off?.includes(g)).map(([g, label]) => [g, off?.includes(g) ? `${label} (not offered now)` : label]);
