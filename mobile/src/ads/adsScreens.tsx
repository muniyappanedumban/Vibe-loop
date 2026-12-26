// R180 (owner, 7 Dec): the Ads Manager is a module inside the main app. This is the one contract with tab vibeloop4, who mounts it
// (the navigation entry, the adsManagerApp switch, the business-role gate, route names). Each screen takes React Navigation's
// { navigation, route }; Back is navigation.goBack(). No app root and no auth of its own: every call goes through lib/api's session.
// Held until vibeloop1 decides link-or-replace (tab vibeloop4, 7 Dec): the screens that overlap the main app's Business* screens
// (campaign detail, leads, billing, invoices), so they are not in this map.
import React from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { Btn, Header, LoadState, Screen } from '../components/UI';
import { Card } from '../components/CompactCard';
import { useEffect, useState } from 'react';
import { mayOpen, pageOn, shownPages } from './gates';
import { samePages } from '../lib/adSame';
import { SAME_VIEWS } from './samePages';
import { loadAccount } from './api';
import { loadFeatures } from './readApi';
import { AdLibraryView, AiView, CreateAccount, CreativesView, noAccount, LearnView, MoreScreen, NoticesView, ReportsView } from './readScreens';

type NavProps = { navigation: { goBack: () => void; navigate: (name: string, params?: object) => void }; route?: { params?: object } };

/** The pages this map mounts (the More list shows only these), and the route name of each. */
export const ADS_PAGES = { library: 'AdsCreatives', analytics: 'AdsReports', 'ad-library': 'AdsLibrary', ai: 'AdsAi', learn: 'AdsLearn', notifications: 'AdsNotifications' } as const;

/** Every page keeps the website's role and switch rule even when opened by route name (a deep link or a stale stack). */
type Shut = 'account' | 'role' | 'off' | 'failed';
const why2 = (w: Exclude<Shut, 'account'>): [string, string] => ({
  role: [$t('app.ads.role_title', 'Your role doesn’t include this page'), $t('app.ads.role_sub', 'Ask the owner of the business account to give you access.')],
  off: [$t('app.ads.off_title', 'This page is turned off'), $t('app.ads.off_sub', 'LoopVib has switched this page off for now. You can still open your ads.')],
  failed: [$t('app.ads.failed_title', 'This page didn’t load'), $t('app.ads.failed_sub', 'Check your internet connection and try again.')] } as Record<string, [string, string]>)[w];
function Gated({ page, navigation, children }: { page: string; navigation: NavProps['navigation']; children: React.ReactNode }) {
  const [ok, setOk] = useState<boolean | null>(null); const [why, setWhy] = useState<Shut>('failed'); const [n, setN] = useState(0);
  useEffect(() => { let live = true;
    Promise.all([loadFeatures(), loadAccount()]).then(([f, a]) => { if (!live) return; const same = page in SAME_VIEWS && !(page in ADS_PAGES); setWhy((same ? samePages(f, () => true).includes(page) : pageOn(f, page)) ? 'role' : 'off'); setOk(same ? samePages(f, x => mayOpen(a.can, x)).includes(page) : shownPages(f, a.can).some(p => p.page === page)); })
      .catch(e => { if (live) { setWhy(noAccount(e?.message) ? 'account' : 'failed'); setOk(false); } });
    return () => { live = false; }; }, [page, n]);
  if (ok === null) return <Screen><Header title={$t("app.ads.adsScreens.ads_manager", "Ads Manager")} /><LoadState loading /></Screen>;
  return ok ? <>{children}</> : <Screen><Header title={$t("app.ads.adsScreens.ads_manager", "Ads Manager")} />{why === 'account' ? <CreateAccount open={() => navigation.navigate('Business')} /> : <Card><Text style={T.h3}>{why2(why)[0]}</Text><Text style={[T.small, { marginTop: 4 }]}>{why2(why)[1]}</Text>
    <Btn small title={why === 'failed' ? $t('app.ads.again', 'Try again') : $t('app.ads.go', 'Go to your ads')} style={{ marginTop: 10, alignSelf: 'flex-start' }} onPress={() => { if (why === 'failed') { setOk(null); setN(n + 1); } else navigation.navigate('Business'); }} /></Card>}</Screen>;
}

const wrap = (page: keyof typeof ADS_PAGES, View: (p: { onBack: () => void }) => React.JSX.Element) =>
  ({ navigation }: NavProps) => <Gated page={page} navigation={navigation}><View onBack={() => navigation.goBack()} /></Gated>;

export const adsScreens = {
  AdsMore: ({ navigation }: NavProps) => <MoreScreen only={Object.keys(ADS_PAGES)} open={page => navigation.navigate(page === 'business' ? 'Business' : ADS_PAGES[page as keyof typeof ADS_PAGES])} openSame={page => navigation.navigate('AdsSame', { page })} />,
  AdsCreatives: wrap('library', CreativesView),
  AdsReports: wrap('analytics', ReportsView),
  AdsLibrary: wrap('ad-library', AdLibraryView),
  AdsAi: wrap('ai', AiView),
  AdsLearn: wrap('learn', LearnView),
  AdsNotifications: wrap('notifications', NoticesView),
  /** One screen for the pages the website had alone (features.adsSamePages, OFF); params.page says which. */
  AdsSame: ({ navigation, route }: NavProps) => { const page = String((route?.params as any)?.page ?? ''), View = Object.hasOwn(SAME_VIEWS, page) ? SAME_VIEWS[page] : null; return <Gated page={page} navigation={navigation}>{View ? <View navigation={navigation} /> : <Screen>{null}</Screen>}</Gated>; },
};
