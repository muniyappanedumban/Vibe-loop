// R90 ad formats on the web (server routes_ad_creatives.py, vibeloop5 f4adf4a9b): event, group invite and banner. Pure; test/adFormats.test.ts.
export const NEW_FORMATS = ['event', 'group_invite', 'banner_ad', 'job_ad', 'product_ad', 'service_ad', 'collection_ad'] as const;   // job_ad: gap L331
export const OFF_UNTIL_ON: readonly string[] = NEW_FORMATS;      // promo_settings.OFF_UNTIL_ON: OFF until LoopVib turns each on
const LABEL: Record<string, string> = { flick: 'Short video', blink: 'Story', click_to_chat: 'Click to chat', lead_form: 'Lead form', event: 'Event', group_invite: 'Group invite', banner_ad: 'Banner', job_ad: 'Job', product_ad: 'Sponsored product', service_ad: 'Sponsored service', collection_ad: 'Collection' };
export const formatLabel = (f: string) => LABEL[f] ?? f.charAt(0).toUpperCase() + f.slice(1).replace(/_/g, ' ');

/** Is the format switched on for delivery? /app-config promotions.formats; an unset new format is OFF, an unset older one ON (server format_on). */
export const formatOn = (formats: Record<string, unknown> | null | undefined, f: string) => {
  const v = formats?.[f]; return typeof v === 'boolean' ? v : !OFF_UNTIL_ON.includes(f);
};

/** The button a format uses: click-to-chat always "Message us", a group invite always "Join group"; "Join group" never on other formats. */
export function ctaFor(format: string, cta: string): string {
  if (format === 'click_to_chat') return 'Message us';
  if (format === 'group_invite') return 'Join group';
  if (format === 'job_ad') return 'See the job';
  return cta === 'Join group' || cta === 'Message us' || cta === 'See the job' ? 'Learn more' : cta;
}

export type EventIn = { name: string; place: string; startAt: number | null };
/** Same rules as the server's event_of: a name 3–80, a place 2–120 (a venue or "Online", never a home address), a start in the next 12 months. */
export function eventProblem(e: EventIn, now = Date.now()): string | null {
  if (e.name.trim().length < 3 || e.name.trim().length > 80) return "Give the event's name (3–80 characters).";
  if (e.place.trim().length < 2 || e.place.trim().length > 120) return 'Say where it happens: a venue or "Online".';
  if (e.startAt == null || !(e.startAt > now) || e.startAt > now + 365 * 86_400_000) return 'The event must start in the next 12 months.';
  return null;
}
/** Banner ads: a line of 2–40 characters and at most 90 more. */
export function bannerProblem(title: string, body: string): string | null {
  if (title.trim().length < 2 || title.length > 40) return 'A banner needs a line of 2–40 characters.';
  if (body.length > 90) return 'Keep the extra text to 90 characters.';
  return null;
}
