// Hangout (features.hangout, OFF): a door on the Glow home when friends are in a group voice call now. A tap opens that same call; nobody is rung and nothing is
// joined before the tap. A hidden chat is never named here, and while the vault is not read yet there is no door.
import React, { useCallback, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Avatar } from '../components/UI';
import { Icon } from '../components/Icon';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { S, vfs } from '../theme/tokens';
import { useShown, useVaultForCounts } from './vault';

const K = 'app.chat.HangDoor.', WHITE = { color: '#FFFFFF' };
type Open = { callId: string; convId: string; title: string; participants: { id: string; name: string; hue?: number; avatar?: string | null }[] };
export function HangDoor({ navigation }: { navigation: any }) { const hang = useSwitch('hangout'), calls = useSwitch('groupCalls'); return hang && calls ? <Door navigation={navigation} /> : null; }
function Door({ navigation }: { navigation: any }) {
  const [list, setList] = useState<Open[]>([]), vault = useVaultForCounts(), shown = useShown();
  useFocusEffect(useCallback(() => { let live = true; const ask = () => { if (online()) call<{ calls: Open[] }>('GET', '/calls/group/open').then(r => { if (live) setList(r.calls ?? []); }).catch(() => { if (live) setList([]); }); };
    ask(); const t = setInterval(ask, 45_000); return () => { live = false; clearInterval(t); }; }, []));
  const c = vault ? list.find(x => shown(x.convId)) : undefined; if (!c) return null; const n = c.participants.length;
  return <Pressable onPress={() => navigation.navigate('GroupCall', { convId: c.convId, callId: c.callId, media: 'audio', title: c.title, hang: true })} accessibilityRole="button" accessibilityLabel={`${c.title}. ${n === 1 ? $t(K + 'one', '1 friend is in. Walk in.') : $t(K + 'many', '{n} friends are in. Walk in.').replace('{n}', String(n))}`}
    style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 68, borderRadius: 24, padding: S.md, marginBottom: S.md, backgroundColor: '#16225E' }}>
    <View style={{ flexDirection: 'row' }}>{c.participants.slice(0, 3).map((p, i) => <View key={p.id} style={{ marginLeft: i ? -14 : 0, borderRadius: 24, borderWidth: 2, borderColor: '#FFB21E' }}><Avatar name={p.name} hue={p.hue} size={38} uri={p.avatar as any} /></View>)}</View>
    <View style={{ flex: 1 }}><Text style={[WHITE, { fontSize: vfs(16), fontWeight: '800' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.title}</Text>
      <Text style={[WHITE, { fontSize: vfs(13) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{n === 1 ? $t(K + 'one', '1 friend is in. Walk in.') : $t(K + 'many', '{n} friends are in. Walk in.').replace('{n}', String(n))}</Text></View>
    <Icon name="chevron" size={20} color="#FFFFFF" /></Pressable>;
}
