// The friends engines that are switched on, as rows on the People pages and in Extras (owner 26 Dec 2026). Nothing is drawn while all are off.
import React from 'react';
import { CCard, CRow } from '../../chat/ui';
import { useSwitch, t as $t } from '../../lib/config';
import { S } from '../../theme/tokens';
import { Row } from '../UI';
const K = 'app.screens.Engines.';
type One = { key: string; title: string; sub: string; icon: any; chat: any };
/** Which of them are on, with the words of their pages. */
export function useFriendEngines(): One[] {
  const orbit = useSwitch('friendOrbit'), moment = useSwitch('dailyMoment'), recap = useSwitch('weekRecap'), deck = useSwitch('vibeDeck');
  return [orbit && { key: 'friendOrbit', title: $t(K + 'orbit', 'Friend orbit'), sub: $t(K + 'orbit_sub', 'Your closest friends circle round you'), icon: 'user', chat: 'friends' }, moment && { key: 'dailyMoment', title: $t(K + 'moment', 'Daily moment'), sub: $t(K + 'moment_sub', 'One photo a day, at a surprise minute'), icon: 'camera', chat: 'camera' },
    recap && { key: 'weekRecap', title: $t(K + 'recap', 'Your week'), sub: $t(K + 'recap_sub', 'Four cards about your last seven days'), icon: 'chart', chat: 'star' }, deck && { key: 'vibeDeck', title: $t(K + 'deck', 'Vibe deck'), sub: $t(K + 'deck_sub', 'New people who like the same things'), icon: 'spark', chat: 'heart' }].filter(Boolean) as One[];
}
export function FriendRows({ navigation, before }: { navigation: any; before?: () => void }) {
  const list = useFriendEngines(); if (!list.length) return null;
  return <CCard style={{ marginBottom: S.md }}>{list.map(e => <CRow key={e.key} icon={e.chat} title={e.title} sub={e.sub} onPress={() => { before?.(); navigation.navigate('Engines', { kind: e.key }); }} />)}</CCard>;
}
/** The same in Glow's lists. */
export const FriendRowsGlow = ({ navigation }: { navigation: any }) => <>{useFriendEngines().map(e => <Row key={e.key} icon={e.icon} title={e.title} sub={e.sub} onPress={() => navigation.navigate('Engines', { kind: e.key })} />)}</>;
