// #98 (owner: "the admin panel looks empty"): pages that are often empty on a fresh or quiet platform say what they are for and
// what fills them, instead of a bare table. No fake data: only the page's purpose (nav.ts HELP) and the real next step.
// Measured list: VIBELOOP-DOCUMENTATION/11-ADMIN-DOCUMENTATION/ADMIN_COMPLETENESS_a59c4485.md (pages under 400 characters).
export const NEXT: Record<string, string> = {
  incidents: 'Nothing open is good news. Open an incident here when an outage or a safety event starts; it stays until someone closes it with a note.',
  countries: 'Prices are set per country. India (INR) is the only market in the first release; add a price only when the owner approves a new country.',
  presets: 'Add a filter preset to offer it in the app’s camera and editor. Until one is added, the app shows its built-in looks only.',
  obart: 'Upload artwork for the onboarding screens. Without any, new people see the default illustrations.',
  emoji: 'Add a VibeMoji set to make it available in reactions. Sets appear here once uploaded.',
  stickers: 'Sticker reports from people land here. An empty list means nobody has reported a sticker.',
  sounds: 'Add licensed sounds (with their licence) to the library. Only sounds listed here can be used on posts.',
  render: 'Server video edits create render jobs here. Empty means no edit is running; server editing may also be switched off.',
  creators: 'Creator applications appear here when someone applies. Review them from this desk.',
  hooddesk: 'Reports from Hoods (communities) appear here for moderators. Empty means the queue is clear.',
  adsdesk: 'Ads submitted by businesses wait here for review. Nothing arrives while the Ads Manager (adsManager) is switched off.',
  bizapi: 'Where staff set the rules and prices of the Business API, review message templates, and stop a business. It does nothing while bizApi is switched off.',
  campaigns: 'Marketing and notification campaigns are drafted here and run only after approval (test mode until then).',
  paymethods: 'Choose which payment methods checkout offers. Payments are off in the first release; keys are entered in Integrations by staff.',
  approvals: 'Money changes that need a second person wait here. Empty means nothing is waiting for you.',
  refunds: 'Refund requests appear here once payments are on. Each one is settled once, by hand or when the payment provider itself confirms it.',
  recon: 'This page compares our own records with the payment provider\'s. It has nothing to compare until payments are on.',
  announcements: 'Write an in-app banner here. Nothing is shown in the apps until you publish one.',
  supportdesk: 'Support tickets from people appear here. Empty means none are open.',
  appeals: 'Appeals against moderation decisions appear here for a second look. Empty means none are waiting.',
  uploads: 'Files people upload are listed here. A new platform has few or none.',
  scan: 'Media held for a safety scan waits here. Empty means nothing is held.',
  abuse: 'Spam and abuse controls and what they caught. Empty means nothing has tripped them yet.',
  copyright: 'Copyright notices and counter-notices are handled here. Empty means none received.',
  uploadrights: 'Upload rights checks that need a person appear here. Empty means none are waiting.',
  gifs: 'GIFs people offer to the shared pack wait here. Nothing appears for others until approved.',
  statusnotices: 'Post a notice to the public status page during an incident. Live checks are automatic.',
  workpricing: 'Every price in one book. Change a price here as a draft; people pay the new price only after the book is published.',
};
export const showsIntro = (slug: string) => slug in NEXT;
