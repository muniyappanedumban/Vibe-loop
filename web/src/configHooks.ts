// R67 part 1 (web hook coverage): every admin switch the Ads Manager web obeys, in one place. Keys come from /app-config features
// (feature_registry). The web only hides; the server refuses too. Pure, tested in test/configHooks.test.ts.
/** Ads Manager master (vibeloop5's server key). Off only when the server says so explicitly; a server without the key keeps today's behaviour. */
export const ADS_MANAGER_FLAG = 'adsManager';
export const adsManagerOff = (features: Record<string, unknown> | null | undefined) => features?.[ADS_MANAGER_FLAG] === false;
/** A 403 that means "switched off" (flags_enforce: "This feature is switched off"; or the Ads Manager's own text), not any other refusal. */
export const offAnswer = (e: unknown) => !!e && (e as { status?: number }).status === 403 && /switched off|turned off/i.test(String((e as Error).message ?? ''));
/** The web's switch table (for the admin directory and R67_GAP): key → what it controls. */
export const WEB_HOOKS: [string, string][] = [
  ['adsManager', 'the whole Ads Manager (off page)'], ['adworks.learn', 'Learn tab'], ['adworks.ai', 'AI insights section (R71)'], ['adworks.looks', 'Look picker in Settings + top-bar mark (R114, off by default)'], ['adworks.trustcheck', 'Trustcheck page + slabs (R132, off by default)'], ['adworks.advertiserType', 'Who is advertising chooser (R132, off by default)'], ['adworks.studioCreatives', 'Studio creatives in Creatives (R132, off by default)'], ['adworks.trustedSeal', 'Trusted Business seal next to the business name (R132, off by default)'], ['adworks.measure', 'Website tracking page (off by default)'], ['adworks.adLibrary', 'Ad Library page (off by default)'], ['adworks.autosave', 'campaign drafts kept on this device (off by default)'], ['adsDelivery', 'why your ad did or did not show (R114, off by default)'], ['adsOutcomeBilling', 'pay per lead / install / download bids, billed outcomes + disputes (R135 §8, off by default)'], ['short_id', 'Advertiser ID in the top bar + Business profile (R138, off by default)'], ['policy.radius.enabled', 'radius and map-area targeting'],
  ['policy.placements', 'which placements can be chosen'], ['policy.placements (hush_*)', 'Hush placements listed'], ['speakUp (server 403)', 'support tickets'],
];
