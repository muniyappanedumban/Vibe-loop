// R180: the Ads Manager section inside the main app. The entry shows to every signed-in person while the admin switch
// adsManagerApp is exactly true, also while payments are closed (sectionSwitches). A person who is not an
// advertiser yet lands on the existing business sign-up (Business), then its dashboard; an advertiser goes to the More pages.
// The server keeps every business permission (adults only, region, role, person) on each call.
import { useRef } from 'react';
import { useConfig } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches';
import { loadAccount } from './api';

/** Where the Ads Manager entry opens: the sign-up for a new person, the Ads pages for an advertiser. */
export const adsEntryRoute = (advertiser: boolean) => (advertiser ? 'AdsMore' : 'Business');

/** `open` asks whether this person has a business when the entry is pressed, not each time a page that shows it is drawn. */
export function useAdsEntry(): { show: boolean; open: (navigation: { navigate: (route: string) => void }) => void } {
  const f = useConfig(s => s.cfg.features as any); const asking = useRef(false);
  const on = f?.adsManagerApp === true && sectionOn('Business', f);
  const open = (navigation: { navigate: (route: string) => void }) => {
    if (asking.current) return; asking.current = true;      // a second press while the answer is on its way opens nothing twice
    loadAccount().then(() => true, () => false).then(has => navigation.navigate(adsEntryRoute(has))).finally(() => { asking.current = false; });
  };
  return { show: on, open };
}

/** Kept for older callers: true while the entry shows. */
export function useAdsSection(): boolean { return useAdsEntry().show; }
