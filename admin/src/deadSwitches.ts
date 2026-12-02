// R114 / Question 61: features no server, app or web code reads (a parent of a read key counts as read). Kept true both ways by backend/tests/test_dead_switches.py.
export const DEAD_FEATURES: string[] = ["chatBubble", "draftBridge", "focusSwitch", "oneTapDeals", "oneTapFlights", "oneTapGifts", "oneTapGrocery", "oneTapHotels", "oneTapParcel", "swipeWorlds", "worthitBest"];
