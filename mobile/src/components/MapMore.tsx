// Under VibeMap in the LoopVib look (owner's pattern, 27 Dec, step 74): who sees me now, my own places, and help. Each part only while its own switch is on.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useSharing } from '../chat/LiveLocation';
import { useSession } from '../lib/api';
import type { At } from '../lib/cityMap';
import { t as $t, useSwitch } from '../lib/config';
import { minutesLeft } from '../lib/liveLocation';
import { dropPlace, loadPlaces, useMyPlaces, type MyPlace } from '../lib/myPlaces';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { Btn, Card } from './UI';

const K = 'app.components.MapMore.';
function WhoSees({ onErr }: { onErr: (m: string) => void }) {
  const s = useSharing(), [busy, setBusy] = useState(false); if (!s) return null;
  const end = async (id?: string) => { if (busy) return; setBusy(true); try { await s.stop(id); } catch (e: any) { onErr(e.message); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md, gap: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text accessibilityRole="header" style={[T.h3, { flex: 1 }]}>{$t(K + 'who', 'Who sees me')}</Text>
    {s.list.length ? <Btn small kind="danger" title={$t(K + 'stop_all', 'Stop all')} disabled={busy} onPress={() => end()} /> : null}</View>
    {!s.list.length ? <Text style={T.small}>{$t(K + 'nobody', 'Nobody. You can share live from any chat.')}</Text>
      : s.list.map(l => <View key={l.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Icon name="eye" size={22} color={C.ink} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{l.name || $t(K + 'a_chat', 'A chat')}</Text>
        <Text style={T.small}>{$t(K + 'left', '{n} minutes left').replace('{n}', String(minutesLeft(l.until, Date.now())))}</Text></View><Btn small kind="ghost" title={$t(K + 'stop', 'Stop')} disabled={busy} onPress={() => end(l.id)} /></View>)}</Card>;
}

function MyOwn({ onGo, onErr }: { onGo: (p: At) => void; onErr: (m: string) => void }) {
  const on = useSwitch('myPlaces'), of = useSession(s => s.activeId), m = useMyPlaces(), [busy, setBusy] = useState(false); useEffect(() => { if (on) void loadPlaces(); }, [on, of]);
  const d = m.of === of ? m.d : null; if (!on || !d?.open) return null;
  const word = (p: MyPlace) => (p.kind === 'home' ? $t(K + 'home', 'Home') : p.kind === 'work' ? $t(K + 'work', 'Work') : p.name);
  const drop = async (id: string) => { if (busy) return; setBusy(true); try { await dropPlace(id); } catch (e: any) { onErr(e.message); } finally { setBusy(false); } };
  return <Card style={{ marginTop: S.md, gap: S.sm }}><Text accessibilityRole="header" style={T.h3}>{$t(K + 'mine', 'My places')}</Text>
    {!d.items.length ? <Text style={T.small}>{$t(K + 'mine_none', 'Home, work, the best tea. Tap a place on the map and keep it. Then one tap is enough.')}</Text>
      : d.items.map(p => <View key={p.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
        <Pressable onPress={() => onGo({ lat: p.lat, lng: p.lng })} accessibilityRole="button" accessibilityLabel={word(p)} style={{ flex: 1, minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
          <Icon name={p.kind === 'home' ? 'home' : 'pin'} size={22} color={C.ink} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{word(p)}</Text>{word(p) !== p.name ? <Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.name}</Text> : null}</View></Pressable>
        {p.from === 'mine' ? <Pressable onPress={() => drop(p.id)} disabled={busy} accessibilityRole="button" accessibilityLabel={`${$t(K + 'away', 'Take away')}: ${word(p)}`} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={18} color={C.inkSoft} /></Pressable> : null}</View>)}</Card>;
}

function MapHelp() {
  const live = useSwitch('liveLocation'), own = useSwitch('myPlaces'), [all, setAll] = useState(false), [open, setOpen] = useState('');
  const rows: [string, string, string][] = [
    ...(live ? [['share', $t(K + 'q_share', 'How do I share where I am?'), $t(K + 'a_share', 'Open a chat, press plus, then Live location. Choose for how long. Only that chat sees it.')],
      ['stop', $t(K + 'q_stop', 'How do I stop sharing?'), $t(K + 'a_stop', 'Press Stop sharing on the card in the chat, or Stop all on this page. It ends at once and the last place is wiped.')],
      ['old', $t(K + 'q_old', 'Why does it say minutes old?'), $t(K + 'a_old', 'The phone gave no new place. We never show an old place as live.')]] as [string, string, string][] : []),
    ['no', $t(K + 'q_no', 'I said no to my place. What now?'), $t(K + 'a_no', 'Everything still works. Drag the map or search for the place. You can say yes later in the settings of your phone.')],
    ...(own ? [['keep', $t(K + 'q_keep', 'How do I keep Home and Work?'), $t(K + 'a_keep', 'Tap a place on the map and keep it as Home, Work or Other. Only you see your list.')] as [string, string, string]] : [])];
  return <View style={{ marginTop: S.md }}><Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={all ? $t(K + 'help_close', 'Close help') : $t(K + 'help', 'Help with the map')} onPress={() => setAll(!all)} />
    {all ? <Card style={{ marginTop: S.sm }}>{rows.map(([id, q, a]) => <View key={id}><Pressable onPress={() => setOpen(open === id ? '' : id)} accessibilityRole="button" accessibilityState={{ expanded: open === id }} style={{ minHeight: 52, justifyContent: 'center' }}><Text style={[T.body, { fontWeight: '700' }]}>{q}</Text></Pressable>
      {open === id ? <Text style={[T.body, { marginBottom: S.sm }]}>{a}</Text> : null}</View>)}</Card> : null}</View>;
}

/** Under the map in the LoopVib look: who sees me, my places, help. */
export const MapMore = ({ onGo, onErr }: { onGo: (p: At) => void; onErr: (m: string) => void }) => <><WhoSees onErr={onErr} /><MyOwn onGo={onGo} onErr={onErr} /><MapHelp /></>;
