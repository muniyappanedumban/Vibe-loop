// V2 §0.2 tab hubs (vlq #350, features.navV2). They only link to screens that exist in this build — entries whose screen
// isn't registered (or is switched off by config) are left out, so nothing here points at an unfinished feature.
import { t as $t } from '../lib/config';
import React from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Row } from '../components/UI';
import type { IconName } from '../components/Icon';
import { CScreen, CHeader, CCard, CRow } from '../chat/ui';
import type { ChatIconName } from '../chat/ChatIcon';
import { C, T } from '../theme/tokens';
import { CC } from '../chat/theme';
import { useConfig } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches';
import { WaysToEarn } from '../components/WaysToEarn';
import { waysFor } from '../lib/waysToEarn';

type E = { route: string; title: string; sub: string; /** its switch in Extras */ flag?: string };
/** Hidden exactly when the screen behind it is switched off (components/Gate.tsx) or left out of Extras. */
const switchedOn = (x: E, cfg: any) => { const [m, k] = (x.flag ?? '').split('.'); return cfg.screens?.[x.route] !== false && sectionOn(x.route, cfg.features) && (!k || cfg.addons?.[m]?.[k] !== false); };
const useAvailable = (navigation: any, xs: E[]) => {
  const cfg = useConfig(s => s.cfg);
  let names: string[] = [];
  try { names = navigation.getParent?.()?.getState?.()?.routeNames ?? []; } catch {}
  return xs.filter(x => (!names.length || names.includes(x.route)) && switchedOn(x, cfg));
};

const SPACES: (E & { icon: IconName })[] = [
  { route: 'Channels', title: 'Channels', sub: 'Follow updates from creators and groups', icon: 'wave' },
  { route: 'Loops', title: 'Loops', sub: 'Releases you joined or tested', icon: 'loops' },
  { route: 'Library', title: 'Library', sub: 'Your saved sounds and media', icon: 'library' },
  { route: 'Saved', title: 'Saved', sub: 'Posts you kept', icon: 'bookmark' },
];
export function SpacesHub({ navigation }: any) {
  const xs = useAvailable(navigation, SPACES) as typeof SPACES;
  return <Screen><Header title={$t("app.screens.NavV2Hubs.spaces", "Nooks")} sub={$t("app.screens.NavV2Hubs.places_to_gather_around_what_you_like", "Places to gather around what you like")} />
    {xs.length ? xs.map(x => <Card key={x.route} style={{ marginBottom: 8 }}><Row icon={x.icon} title={x.title} sub={x.sub} onPress={() => navigation.navigate(x.route)} /></Card>)
      : <Text style={T.small}>{$t("app.screens.NavV2Hubs.nothing_here_yet", "Nothing here yet.")}</Text>}
  </Screen>;
}

const WORK: (E & { icon: ChatIconName })[] = [
  { route: 'ProHome', title: 'Professional', sub: 'Your work profile and services', flag: 'glow.jobs', icon: 'board' },
  { route: 'Jobs', title: 'Jobs', sub: 'Openings and your applications', flag: 'glow.jobs', icon: 'folder' },
  { route: 'Business', title: 'Business', sub: 'Your business account and promotions', icon: 'crown' },
  { route: 'MyReceipts', title: 'My receipts', sub: 'Every payment that went through', icon: 'key' },
];
export function WorkHub({ navigation }: any) {
  const xs = useAvailable(navigation, WORK) as typeof WORK, f = useConfig(s => s.cfg.features) as any, earn = waysFor(f, r => sectionOn(r, f)).length > 0;
  return <CScreen><CHeader title={$t("app.screens.NavV2Hubs.work", "Work")} sub={$t("app.screens.NavV2Hubs.work_chats_stay_separate_from_personal_o", "Work chats stay separate from personal ones")} />
    <WaysToEarn navigation={navigation} />
    {xs.length ? xs.map(x => <CCard key={x.route} style={{ marginBottom: 8 }}><CRow icon={x.icon} title={x.title} sub={x.sub} onPress={() => navigation.navigate(x.route)} /></CCard>)
      : earn ? null : <View><Text style={{ color: CC.inkSoft }}>{$t("app.screens.NavV2Hubs.work_tools_aren_t_switched_on_yet", "Work tools aren't switched on yet.")}</Text></View>}
  </CScreen>;
}
