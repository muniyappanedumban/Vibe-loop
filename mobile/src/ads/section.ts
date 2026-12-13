// R180: the Ads Manager section inside the main app. The entry shows to every signed-in person while the admin switch
// adsManagerApp is exactly true and the Business screen is open (money and ads, sectionSwitches). A person who is not an
// advertiser yet lands on the existing business sign-up (Business), then its dashboard; an advertiser goes to the More pages.
// The server keeps every business permission (adults only, region, role, person) on each call.
import { useEffect, useState } from 'react';
import { useConfig } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches';
import { loadAccount } from './api';

/** Where the Ads Manager entry opens: the sign-up for a new person, the Ads pages for an advertiser. */
export const adsEntryRoute = (advertiser: boolean) => (advertiser ? 'AdsMore' : 'Business');

export function useAdsEntry(): { show: boolean; route: string } {
  const f = useConfig(s => s.cfg.features as any);
  const on = f?.adsManagerApp === true && sectionOn('Business', f);
  const [advertiser, setAdvertiser] = useState(false);
  useEffect(() => {
    if (!on) { setAdvertiser(false); return; }
    let live = true;
    loadAccount().then(() => { if (live) setAdvertiser(true); }).catch(() => { if (live) setAdvertiser(false); });
    return () => { live = false; };
  }, [on]);
  return { show: on, route: adsEntryRoute(advertiser) };
}

/** Kept for older callers: true while the entry shows. */
export function useAdsSection(): boolean { return useAdsEntry().show; }
