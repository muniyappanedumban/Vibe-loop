// R180: the Ads Manager section inside the main app. Shown only when the admin switch adsManagerApp is exactly true AND the
// person is an advertiser (GET /business/account answers). The server enforces the business permissions on every call.
import { useEffect, useState } from 'react';
import { useConfig } from '../lib/config';
import { loadAccount } from './api';

export function useAdsSection(): boolean {
  const on = useConfig(s => (s.cfg.features as any)?.adsManagerApp === true);
  const [advertiser, setAdvertiser] = useState(false);
  useEffect(() => {
    if (!on) { setAdvertiser(false); return; }
    let live = true;
    loadAccount().then(() => { if (live) setAdvertiser(true); }).catch(() => { if (live) setAdvertiser(false); });
    return () => { live = false; };
  }, [on]);
  return on && advertiser;
}
