/** The first store release holds some parts closed on the server itself (first_release.py); no admin switch can open them. The server names them in
 *  GET /admin/me/permissions ("closed"), and the pages that set them say so on top, so a saved switch that changes nothing in the app is explained. */
const ADS = new Set(['adsdesk', 'promocentre', 'campaigns', 'sparkboost', 'boosts', 'adspricing', 'enterprise']);
const MONEY = new Set(['paymethods', 'money', 'plans', 'subsdesk', 'payouts', 'refunds', 'earn', 'stash', 'promos']);
export function closedNote(page: string, section: string, closed: readonly string[] | undefined): string {
  if (!closed?.length) return '';
  if (closed.includes('ads') && (ADS.has(page) || (section.includes('Ads Manager') || section.includes('Advertising')))) return 'Ads are closed on this server until launch. What you save here is kept, but no ad is shown in the app yet.';
  if (closed.includes('payments') && MONEY.has(page)) return 'Payments are closed on this server until launch. What you save here is kept, but nobody can pay or be paid yet.';
  return '';
}
