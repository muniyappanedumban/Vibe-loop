// All of LoopVib, the search: pages that no menu row names, by their own name (features.allPages, OFF). Written from the owner's page list (26 Dec, 811 names).
// A page is found only while its switch is on: lib/settingsSearch asks lib/sectionSwitches and lib/meGate; `needs` is asked here for pages that carry their switch inside.
// Pages that need a post, a chat or an order to open are not here: they open from it. Pure (tested: every route is real, none stands twice, every page has a switch or is a core page).
export type Page = { route: string; t: string; d: string; needs?: string[] };
const P = (s: string): Page[] => s.trim().split('\n').map(l => { const [route, t, d, needs] = l.split(' | '); return { route: route!, t: t!, d: d!, needs: needs?.split(' ') }; });
export const PAGES: Page[] = P(`
AddPhone | Add phone | Add your mobile number and confirm it with a code
ChangeEmail | Sign-in e-mail | Change your e-mail, with a code to both addresses
ChangePassword | Password | Change your password | passwordChange
DeviceApprovals | Approve sign-in | Say yes or no to a new device
DeviceCode | Sign in another device | A short code for your new device
Passkeys | Passkeys | Sign in with your fingerprint, face or phone lock | passkeys
SecurityCenter | Security centre | Your sign-ins, devices and alerts
SafetyCentre | Safety centre | All safety tools on one page
EmergencyInfo | Emergency info | Contacts and facts for a real emergency | emergency_info
PrivacyCheckup | Privacy check-up | Quick questions about your privacy
PrivateChatSettings | Private chats | Lock chats with a PIN
ScreenProtection | Screenshot protection | Block screenshots in private places
WhoFindsMe | Who can find me | Who may find you, message you and add you to groups
KnownAboutMe | What LoopVib knows about me | What we keep about you, and why | knownAboutMe
RetentionView | How long we keep things | How long each kind of data is kept
Consents | Consents | What you agreed to and when | consentHistory
Nominee | Nominee | A person who may act on your data if you can’t
Copyright | Copyright | Copyright notices you sent or received
DeactivateAccount | Take a break | Hide your account for a while; nothing is deleted
ServiceStatus | Service status | Whether every part of LoopVib works now
VibeSafe | Vibe Safe | Scam warning signs and how to report | vibeSafe
FamilyAlert | Scam Shield | A message from your family that somebody needs help
AccountMode | Account mode | Use Hush, Glow or both
MyCode | My code | Your own QR code for new friends
FocusModes | Focus modes | Hold back notices while you work, study or sleep
Calendar | Calendar | Plans, birthdays and countdowns with a reminder
Timers | Timers | Focus, study and break timers
Tasks | Tasks | Who does what, and by when
Downloads | Downloads | What you saved on this phone
MediaLibrary | Media library | The photos and videos you made
AllFiles | All files | Files, photos and links of your chats in one list
LinksOpened | Links I opened | The links of the last 30 days, kept on this phone
DeletedPosts | Recently deleted | Put a deleted post back
PostArchive | Archived posts | Posts you took off your page
BlinkArchive | Story archive | Every story you posted; only you see it
OldMoods | Old moods | Your ended moods, if you chose to keep them
PostAlerts | Post alerts | Whose posts, videos and stories you want to hear of
WhatsNew | What’s new | New things in LoopVib
PastAnnouncements | Messages from LoopVib | Earlier news from the team
Purchases | My purchases | Files you bought or claimed in the shop
MyReceipts | My receipts | Receipts of what you paid
Orbit | Friends on a map | Share your place with chosen friends for a set time
Spotlight | Stage | The most watched short videos of the last days | spotlight
Constellation | Constellation | People who share your interests | vibeConstellation
Reads | Reads | Long stories, with reading time | reads readsPage
VibeArchive | Archive | Chats out of sight, not deleted | vibeArchive
VibeCapsules | Capsules | Write now, opens on a later day | vibeCapsule
VibeCircle | My Circle | Your close friends in one list | vibeCircle
VibePulse | My week | This week beside the last one | vibePulse
VibeSphere | Sphere | Friends and activity around you, only counts | vibeSphere
VibeBridge | Bridge | Jobs, work shifts and skill sessions together | vibeBridge
VibeTrace | Trace | A private timeline of your own posts | vibeTrace
VibeStage | VibeStage | Plan the running order of a live show | vibeStage
Personas | Personas | One account with a public, an inner-circle and a work face | personas
DuetSettings | Side by Side: my choice | Whether others may put a video next to yours | duets
MakerLink | Make from a link | Start a design or story from a page’s words
AdPictures | Ad pictures | One sentence becomes ad pictures
StudyCards | Study cards | Question and answer cards for learning | flashcards
LearnRouteHome | Learn Route | Schools, courses and training by subject | learnRoute learnRouteMobile
Assessments | Assessment Centre | Short tests for work, with a result you may show
CollabRequests | Together requests | Your name stands on a shared post only after you say yes
CreatorBooks | Costs and profit | Write down your costs and see your supporters
CreatorLearn | What works | What your own posts teach you
CreatorPlanner | Planner | Dates for posts to come
CreatorSales | Shop links and sessions | Your shop links, sessions and shared sales
CreatorMemory | What worked for me | Your private notes on ideas | creatorTools creatorMemory
ResearchNotes | Research notes | Claims with a source and a date | creatorTools
AffiliateLinks | Affiliate links | Recommend a seller’s product with your own link | money creatorAffiliate
Companies | Companies | Checked businesses, by name or state | businessPages
OrgUpdates | Business updates | News, offers and events of businesses
AllBusiness | All businesses | Every checked business in one list
BusinessPlaces | Branches | Branches, stores and offices in one list
BusinessSuppliers | Suppliers | Who you buy from; only the owner sees it
BusinessWeek | Business week | Posts, ads and messages of one week
MessagePlans | Message plans | One message for customers who agreed
WinBack | Win back customers | Offers for people who stayed away
ShopVisits | Visits by code | Which advert brought people to the counter; only counts
CompanyPanel | Company panel | Your company’s teams and rules
OneTapShop | One Tap requests | Which requests your shop takes
ShopNear | Shops near me | Shops near you, on a list and on the map
ShopCook | What will you cook | A checked dish for so many people, into the cart
ShopOffers | Offers near you | Offer codes of stores
ShopGifts | Gift cards | Give, get and use a gift card
ShopPoints | Shop points | Points from your orders
ShopCompare | Compare products | Two or three products side by side
ShopMine | My shops | Shops you ordered from or follow
ShopSettings | What I want to see in the shop | A simple shop, or one with more parts
ShopBrandList | Brands | Brands with their own page
ShopBrandChoice | Brands: my choice | Choose whether you want to see brands
ShopStores | My store | Open and run your own store | shop
LiftTrips | Lift: my trips as a driver | Trips you offered | lift
LiftVehicles | Lift: my vehicles | The vehicles you drive with | lift
LiftWork | Lift: today’s work | Open rides, one after the other | lift
LiftChoice | Lift: my choices | Who may ride with you
PartyJoin | Join a party | Type a party code or open a link
PhoneVideos | Videos on this phone | Play a film from your phone
RjiInbox | RAJI Inbox | Replies RAJI wrote that wait for your yes | rji rjiAutomation
RjiTasks | RAJI Tasks | Reminders and regular jobs in your own words | rji
RjiShield | RAJI Shield | Warnings about scams and payment links | rji rjiShield
RjiIntegrations | Connected apps | Your own accounts, read-only, and a spending limit for one task | rji
RajiPictures | Series posts by RAJI | Ask for a series like 7 days, 7 juices: RAJI plans and draws the cards, you post them | rji rjiStudio rajiPictures rajiSeries
RjiWrite | Writing help | Summary, reply ideas, tone and translation | rji rjiAssist
RjiLearn | Learn RAJI | Twelve short lessons | rji rjiLearning
RjiPhone | Phone actions | Alarms, calls and apps, each with your tap | rji rjiPhone
RjiTools | RAJI tools | Summaries and answers from your notes | rji rjiTools
RjiSites | Help with websites | RAJI reads a page; you sign in, send and pay | rji rjiSites
RjiVision | Photo and video tools | What RAJI can do with your own photos and videos | rji rjiVision
NewParts | New parts | Switch the new parts on and off for yourself
SendFeedback | Tell the team | Say what is good or wrong
`);
/** Other words that should find a page of the menu: the parts inside it have no row of their own. */
export const ALSO: Record<string, string> = {
  MyDay: 'sleep yoga food water meals steps move workout habits routine study budget commute gratitude weekend calendar panchang energy plan',
  GamesHub: 'chess carrom ludo cricket football badminton volleyball kabaddi pallanguzhi antakshari quiz riddles word chain maze lagori kho gilli draw guess',
  BusinessHub: 'leads team billing invoices customers reviews stamps catalogue broadcast numbers cases', Jobs: 'interview application hiring internship company salary',
  ShopHome: 'orders parcel return cart basket gift offers store', Trust: 'block mute restrict report privacy', TravelHome: 'trip ticket hotel stay train bus packing', LiftGo: 'ride taxi auto cab driver parcel',
};
/** The pages this person may find now. Strict: a switch that is missing counts as off. */
export const openPages = (f: Record<string, unknown> | undefined, known: ReadonlySet<string>, screens?: Record<string, unknown>): Page[] => PAGES.filter(p => !known.has(p.route) && screens?.[p.route] !== false && (p.needs ?? []).every(k => f?.[k] === true));
