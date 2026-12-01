// R61 (owner, 2 Dec): in the Ads Manager only legally needed fields are required: advertiser identity, GST where it applies,
// the creative, budget and dates (and the consent text and purpose a lead form must show by law). Names are optional; the
// server still wants one, so an empty name gets a plain default here. Pure, tested in test/optional.test.ts.
const OBJ: Record<string, string> = { reach: 'Reach', traffic: 'Traffic', engagement: 'Engagement', leads: 'Leads', app_installs: 'App installs', video_views: 'Video views' };
/** "Reach · 6 Dec" from the objective and the start (an IST datetime-local value); today when no start yet. */
export function defaultName(objective: string, start: string): string {
  const d = /^\d{4}-\d{2}-\d{2}/.test(start) ? new Date(start.slice(0, 10) + 'T00:00:00+05:30') : new Date();
  const day = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' }).format(d);
  return `${OBJ[objective] ?? 'Campaign'} · ${day}`;
}
/** A lead form named after what it asks for, cut to the 80-character limit; "Lead form" when that's empty too. */
export const formName = (purpose: string) => (purpose.trim() || 'Lead form').slice(0, 80).padEnd(2, '.');
