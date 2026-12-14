// R114 / Question 61: features no server, app or web code reads (a parent of a read key counts as read). Kept true both ways by backend/tests/test_dead_switches.py.
export const DEAD_FEATURES: string[] = ["draftBridge", "entSso", "focusSwitch", "learnRouteAds", "learnRouteAdsMobile", "learnRouteAdsWeb", "learnRouteGlow", "learnRouteHush", "learnRouteNotify", "oneTapDeals", "oneTapFlights", "oneTapGifts", "oneTapGrocery", "oneTapHotels", "oneTapParcel", "swipeWorlds"];

/** Registered switches whose part is not built yet (audit 13 Dec): the admin says so instead of leaving a switch that looks ready. */
export const NOT_BUILT: Record<string, string> = {
  learnRouteAds: 'Learn Route ads (a campaign that promotes a verified listing) are not built yet',
  learnRouteAdsWeb: 'Learn Route ads on the Ads website are not built yet',
  learnRouteAdsMobile: 'Learn Route ads in the app\'s Ads Manager are not built yet',
  learnRouteHush: 'sharing a Learn Route listing into a Hush chat is not built yet',
  learnRouteGlow: 'a Learn Route entry inside Glow is not built yet; the app opens Learn Route from its own screen',
  callSimpleBar: 'the simpler call buttons are not in the app yet; the phone part comes next',
  entSso: 'company sign-in (SSO) is not built yet',
  soundWatch: 'the equaliser and louder sound while watching need a phone part that comes after launch',
  headsetDetect: 'noticing a connected headset needs a phone part that comes after launch',
  strongClean: 'the strongest voice clean-up needs a phone part that comes after launch',
  learnRouteNotify: 'notices about saved Learn Route listings are not built yet',
  oneTapDeals: 'One Tap deals is not built yet; One Tap has food, rides and your orders today',
  oneTapFlights: 'One Tap flights is not built yet; One Tap has food, rides and your orders today',
  oneTapGifts: 'One Tap gifts is not built yet; One Tap has food, rides and your orders today',
  oneTapGrocery: 'One Tap grocery is not built yet; One Tap has food, rides and your orders today',
  oneTapHotels: 'One Tap hotels is not built yet; One Tap has food, rides and your orders today',
  oneTapParcel: 'One Tap parcel is not built yet; One Tap has food, rides and your orders today',
};
/** L1792 (vibeloop5 bg, 5 Dec): admin switch names the server doesn't know yet. Shown NOT CONNECTED with what each is for and who owns it;
 *  none is deleted. vibeloop3, 12 Dec: 'no feature' — hidden from the admin lists (featureKeys and the Feature switches card); the other six of L1792 are read today. When a lane connects one, it adds the key to the server registry (BASE + META) and takes it out of here. */
export const PLANNED_SWITCHES: Record<string, string> = {
  autoEdit: 'Not built — automatic edit of a video (Studio; tab vibeloop6)',
  fileDrop: 'Not built — files in chats are always on today; a switch for them (tab vibeloop2)',
  hopShare: 'Not built — sharing a Hop to another chat (tab vibeloop2)',
  lenses: 'Not built — camera lenses in chats; Glow lenses use defaults.glow.lenses (tab vibeloop7)',
  miniVote: 'Not built — quick votes in chats; polls use the chat poll today (tab vibeloop2)',
  partyChat: 'Party Chat is built as temporary groups (wrap-up and close); a switch of its own (tab vibeloop2)',
  pin3: 'pinning up to three chats (tab vibeloop2)',
  readAloud: 'reading messages aloud: the server part is features.speechOutput (bg vibeloop2)',
};
