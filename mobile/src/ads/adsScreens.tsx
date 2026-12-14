// R180 (owner, 7 Dec): the Ads Manager is a module inside the main app. This is the one contract with tab vibeloop4, who mounts it
// (the navigation entry, the adsManagerApp switch, the business-role gate, route names). Each screen takes React Navigation's
// { navigation, route }; Back is navigation.goBack(). No app root and no auth of its own: every call goes through lib/api's session.
// Held until vibeloop1 decides link-or-replace (tab vibeloop4, 7 Dec): the screens that overlap the main app's Business* screens
// (campaign detail, leads, billing, invoices), so they are not in this map.
import React from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Header, Screen } from '../components/UI';
import { useEffect, useState } from 'react';
import { shownPages } from './gates';
import { loadAccount } from './api';
import { loadFeatures } from './readApi';
import { AdLibraryView, AiView, CreativesView, LearnView, MoreScreen, NoticesView, ReportsView } from './readScreens';

type NavProps = { navigation: { goBack: () => void; navigate: (name: string, params?: object) => void }; route?: { params?: object } };

/** The pages this map mounts (the More list shows only these), and the route name of each. */
export const ADS_PAGES = { library: 'AdsCreatives', analytics: 'AdsReports', 'ad-library': 'AdsLibrary', ai: 'AdsAi', learn: 'AdsLearn', notifications: 'AdsNotifications' } as const;

/** Every page keeps the website's role and switch rule even when opened by route name (a deep link or a stale stack). */
function Gated({ page, children }: { page: string; children: React.ReactNode }) {
  const [ok, setOk] = useState<boolean | null>(null);
  useEffect(() => { let live = true;
    Promise.all([loadFeatures(), loadAccount()]).then(([f, a]) => { if (live) setOk(shownPages(f, a.can).some(p => p.page === page)); }).catch(() => { if (live) setOk(false); });
    return () => { live = false; }; }, [page]);
  if (ok === null) return <Screen>{null}</Screen>;
  return ok ? <>{children}</> : <Screen><Header title="Ads Manager" /><Card><Text style={T.body}>This page isn’t open for your role, or it is switched off.</Text></Card></Screen>;
}

const wrap = (page: keyof typeof ADS_PAGES, View: (p: { onBack: () => void }) => React.JSX.Element) =>
  ({ navigation }: NavProps) => <Gated page={page}><View onBack={() => navigation.goBack()} /></Gated>;

export const adsScreens = {
  AdsMore: ({ navigation }: NavProps) => <MoreScreen only={Object.keys(ADS_PAGES)} open={page => navigation.navigate(page === 'business' ? 'Business' : ADS_PAGES[page as keyof typeof ADS_PAGES])} />,
  AdsCreatives: wrap('library', CreativesView),
  AdsReports: wrap('analytics', ReportsView),
  AdsLibrary: wrap('ad-library', AdLibraryView),
  AdsAi: wrap('ai', AiView),
  AdsLearn: wrap('learn', LearnView),
  AdsNotifications: wrap('notifications', NoticesView),
};
