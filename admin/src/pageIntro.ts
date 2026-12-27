// #98 (owner: "the admin panel looks empty"): pages that are often empty on a fresh or quiet platform say what they are for and
// what fills them, instead of a bare table. No fake data: only the page's purpose (nav.ts HELP) and the real next step.
// Measured list: VIBELOOP-DOCUMENTATION/11-ADMIN-DOCUMENTATION/ADMIN_COMPLETENESS_a59c4485.md (pages under 400 characters).
export const NEXT: Record<string, string> = {
  incidents: 'Nothing open is good news. Open an incident here when an outage or a safety event starts; it stays until someone closes it with a note.',
  countries: 'Prices are set per country. India (INR) is the only market in the first release; add a price only when the owner approves a new country.',
  presets: 'Add a filter preset to offer it in the app’s camera and editor. Until you add one, people see the built-in looks.',
  obart: 'Upload artwork for the onboarding screens. Without any, new people see the default illustrations.',
  emoji: 'Add a VibeMoji set to make it available in reactions. Sets appear here once uploaded.',
  stickers: 'Sticker reports from people land here. An empty list means nobody has reported a sticker.',
  sounds: 'Add licensed sounds (with their licence) to the library. Only sounds listed here can be used on posts.',
  render: 'Empty means no video is being prepared right now.',
  creators: 'Creator applications appear here when someone applies. Review them from this desk.',
  creatordeals: 'Campaigns that brands offer to creators wait here for a look when the rule says so. Below them: who looks after whose account as an agency.',
  hooddesk: 'Reports from Hoods (communities) appear here for moderators. Empty means the queue is clear.',
  adsdesk: 'Ads submitted by businesses wait here for review. Nothing arrives while the Ads Manager is switched off.',
  bizapi: 'Nothing happens here while the Business API is switched off.',
  campaigns: 'A campaign is sent only after somebody else approved it.',
  paymethods: 'Each switch saves by itself. New payments use it at once; payments already made stay as they were.',
  approvals: 'Money changes that need a second person wait here. Empty means nothing is waiting for you.',
  refunds: 'Refund requests appear here once payments are on. Each one is settled once, by hand or when the payment provider itself confirms it.',
  recon: 'This page compares our own records with the payment provider\'s. It has nothing to compare until payments are on.',
  announcements: 'Write an in-app banner here. Nothing is shown in the apps until you publish one.',
  supportdesk: 'Support tickets from people appear here. Empty means none are open.',
  appeals: 'Appeals against moderation decisions appear here for a second look. Empty means none are waiting.',
  uploads: 'Files people upload are listed here. A new platform has few or none.',
  scan: 'Empty means nothing is waiting.',
  abuse: 'Spam and abuse controls and what they caught. Empty means nothing has tripped them yet.',
  copyright: 'Copyright notices and counter-notices are handled here. Empty means none received.',
  uploadrights: 'Upload rights checks that need a person appear here. Empty means none are waiting.',
  gifs: 'GIFs people offer to the shared pack wait here. Nothing appears for others until approved.',
  statusnotices: 'The page checks by itself whether everything works. Write a notice only to explain a problem.',
  workpricing: 'First change the price, then publish. Until you publish, people pay the old price.',
};
export const showsIntro = (slug: string) => slug in NEXT;
/** Owner 24 Dec: every page says on top what it is for. Not on these: the page itself is that explanation, or its own first line says it. */
export const NO_WHY: readonly string[] = ['learn', 'wayfinder', 'search'];
/** UX 57: report pages say which clock and money they use. */
export const REPORT_PAGES: readonly string[] = ['analytics', 'revenue', 'finance', 'reach', 'pulse', 'bi', 'txmon', 'creatorincome', 'brandbooks', 'earn', 'taxdesk', 'recon', 'realtime', 'costs', 'burnrate', 'subsdesk', 'cashflow', 'retention', 'dashboard', 'geo', 'trends', 'monetization', 'stash'];
export const REPORT_NOTE = 'Times are India time (IST). Money is in Indian rupees (₹). Test payments are left out unless a page says so.';
