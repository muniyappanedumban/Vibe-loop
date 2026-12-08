// R114 / Question 61: features no server, app or web code reads (a parent of a read key counts as read). Kept true both ways by backend/tests/test_dead_switches.py.
export const DEAD_FEATURES: string[] = ["draftBridge", "flicksDownloads", "focusSwitch", "langDrafts", "learnRoute", "learnRouteAds", "learnRouteAdsMobile", "learnRouteAdsWeb", "learnRouteFeatured", "learnRouteFree", "learnRouteGlow", "learnRouteHush", "learnRouteLanding", "learnRouteMap", "learnRouteMobile", "learnRouteNavigate", "learnRouteNotify", "learnRouteOnline", "learnRoutePaid", "learnRoutePhysical", "learnRoutePlanner", "learnRouteSaved", "learnRouteSearch", "learnRouteWeb", "oneTapDeals", "oneTapFlights", "oneTapGifts", "oneTapGrocery", "oneTapHotels", "oneTapParcel", "storiesDownloads", "swipeWorlds"];

/** L1792 (vibeloop5 bg, 5 Dec): admin switch names the server doesn't know yet. Shown NOT CONNECTED with what each is for and who owns it;
 *  none is deleted. When a lane connects one, it adds the key to the server registry (BASE + META) and takes it out of here. */
export const PLANNED_SWITCHES: Record<string, string> = {
  autoEdit: 'automatic edit of a video (Studio; tab vibeloop6)',
  fileDrop: 'files in chats are always on today; a switch for them (tab vibeloop2)',
  hopShare: 'sharing a Hop to another chat (tab vibeloop2)',
  lenses: 'camera lenses in chats; Glow lenses use defaults.glow.lenses (tab vibeloop7)',
  loveTrail: 'the Love Trail screen; switch it per screen in Screens until then (tab vibeloop4)',
  miniVote: 'quick votes in chats; polls use the chat poll today (tab vibeloop2)',
  moodDrop: 'the Mood Drop screen; switch it per screen in Screens until then (tab vibeloop4)',
  partyChat: 'Party Chat is built as temporary groups (wrap-up and close); a switch of its own (tab vibeloop2)',
  pin3: 'pinning up to three chats (tab vibeloop2)',
  readAloud: 'reading messages aloud: the server part is features.speechOutput (bg vibeloop2)',
  saveStack: 'the Save Stack screen; switch it per screen in Screens until then (tab vibeloop4)',
};
