// V2 §0.2 tab hubs (vlq #350, features.navV2). They only link to screens that exist in this build — entries whose screen
// isn't registered (or is switched off by config) are left out, so nothing here points at an unfinished feature.
import React from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Row } from '../components/UI';
import type { IconName } from '../components/Icon';
import { CScreen, CHeader, CCard, CRow } from '../chat/ui';
import type { ChatIconName } from '../chat/ChatIcon';
import { C, T } from '../theme/tokens';
import { CC } from '../chat/theme';
import { useConfig } from '../lib/config';

type E = { route: string; title: string; sub: string };
const useAvailable = (navigation: any, xs: E[]) => {
  const screens = useConfig(s => s.cfg.screens) as Record<string, boolean>;
  let names: string[] = [];
  try { names = navigation.getParent?.()?.getState?.()?.routeNames ?? []; } catch {}
  return xs.filter(x => (!names.length || names.includes(x.route)) && screens[x.route] !== false);
};

const SPACES: (E & { icon: IconName })[] = [
  { route: 'Channels', title: 'Channels', sub: 'Follow updates from creators and groups', icon: 'wave' },
  { route: 'Loops', title: 'Loops', sub: 'Releases you joined or tested', icon: 'loops' },
  { route: 'Library', title: 'Library', sub: 'Your saved sounds and media', icon: 'library' },
  { route: 'Vault', title: 'Saved', sub: 'Drops you kept', icon: 'bookmark' },
];
export function SpacesHub({ navigation }: any) {
  const xs = useAvailable(navigation, SPACES) as typeof SPACES;
  return <Screen><Header title="Spaces" sub="Places to gather around what you like" />
    {xs.length ? xs.map(x => <Card key={x.route} style={{ marginBottom: 8 }}><Row icon={x.icon} title={x.title} sub={x.sub} onPress={() => navigation.navigate(x.route)} /></Card>)
      : <Text style={T.small}>Nothing here yet.</Text>}
  </Screen>;
}

const WORK: (E & { icon: ChatIconName })[] = [
  { route: 'ProHub', title: 'Professional', sub: 'Your work profile and services', icon: 'board' },
  { route: 'Jobs', title: 'Jobs', sub: 'Openings and your applications', icon: 'folder' },
  { route: 'Business', title: 'Business', sub: 'Your business account and promotions', icon: 'crown' },
  { route: 'ServiceOrders', title: 'Service orders', sub: 'Payments, receipts and refunds', icon: 'key' },
];
export function WorkHub({ navigation }: any) {
  const xs = useAvailable(navigation, WORK) as typeof WORK;
  return <CScreen><CHeader title="Work" sub="Work chats stay separate from personal ones" />
    {xs.length ? xs.map(x => <CCard key={x.route} style={{ marginBottom: 8 }}><CRow icon={x.icon} title={x.title} sub={x.sub} onPress={() => navigation.navigate(x.route)} /></CCard>)
      : <View><Text style={{ color: CC.inkSoft }}>Work tools aren't switched on yet.</Text></View>}
  </CScreen>;
}
