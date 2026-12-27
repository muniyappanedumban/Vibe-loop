// Something of mine as a card in a chat (owner 27 Dec; chatThings, OFF): a booking, a shop order, a ride, a ticket, a Hood event, an offer of my store, a parcel I sent.
// Server: chat_things.py. The chat keeps no words of it: the card is made at each reading, so it shows how things stand now.
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { thingPage, thingState, type Thing } from '../lib/chatThings';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { S } from '../theme/tokens';
import { ChatIcon, type ChatIconName } from './ChatIcon';
import { CC } from './theme';
import { CBtn, CCard, CRow, ct } from './ui';
import { chat } from './useChat';

const K = 'app.chat.Things.';
const ICON: Record<Thing['kind'], ChatIconName> = { booking: 'clock', order: 'bag', ride: 'pin', ticket: 'ticket', event: 'friends', offer: 'star', parcel: 'box' };
const kindName = (k: Thing['kind']) => ({ booking: $t(K + 'booking', 'Booking'), order: $t(K + 'order', 'Shop order'), ride: $t(K + 'ride', 'Ride'), ticket: $t(K + 'ticket', 'Ticket'), event: $t(K + 'event', 'Event'), offer: $t(K + 'offer', 'Offer'), parcel: $t(K + 'parcel', 'Parcel') })[k];
const said = (t: Pick<Thing, 'kind'>, state?: string) => { const s = thingState(t.kind, state); return s ? $t(K + s.key, s.en) : ''; };
const under = (t: Thing) => [t.line, t.at && t.kind !== 'order' ? dateTime(t.at) : '', t.people && t.people > 1 ? $t(K + 'people', '{n} people').replace('{n}', String(t.people)) : ''].filter(Boolean).join(' · ');

export const useThings = () => useSwitch('chatThings');

/** In the "+" of a chat: my own things, one tap sends one. */
export function ThingsPick({ cid, onClose, show }: { cid: string; onClose: () => void; show: (m: string, err?: boolean) => void }) {
  const [list, setList] = useState<(Thing & { id: string })[] | null>(null), [bad, setBad] = useState(false), [busy, setBusy] = useState(false);
  const load = () => { const who = scope(); setBad(false); call<{ items: (Thing & { id: string })[] }>('GET', '/me/chat-things').then(r => { if (same(who)) setList(r.items); }, () => { if (same(who)) setBad(true); }); };
  useEffect(load, []);
  const send = async (id: string) => { if (busy) return; setBusy(true); try { await chat.share(cid, 'thing', id); onClose(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  return <CCard style={{ gap: S.sm, marginBottom: S.sm }}>
    <Text style={ct.h3}>{$t(K + 'title', 'Send something of mine')}</Text>
    <Text style={ct.small}>{$t(K + 'why', 'Everyone in this chat sees how it stands now. No codes, prices or home addresses are on it.')}</Text>
    {bad ? <View style={{ gap: S.sm }}><Text accessibilityRole="alert" style={ct.small}>{$t(K + 'failed', "This didn't load.")}</Text><CBtn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} /></View>
      : !list ? <Text style={ct.small}>{$t(K + 'loading', 'Loading…')}</Text> : !list.length ? <Text style={ct.small}>{$t(K + 'none', 'Nothing to send now. Bookings, orders, parcels, rides, tickets and events of yours come here.')}</Text>
        : list.map(t => <CRow key={t.id} icon={ICON[t.kind]} title={t.title} sub={[kindName(t.kind), under(t)].filter(Boolean).join(' · ')} onPress={busy ? undefined : () => send(t.id)} />)}
    <CBtn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} />
  </CCard>;
}

/** The card in a message. */
export function ThingCard({ t, me, note, onLong }: { t: Thing; me: boolean; note?: string; onLong?: () => void }) {
  const nav = useNavigation<any>(), to = thingPage(t), ink = me ? '#fff' : CC.ink, soft = me ? '#fff' : CC.inkSoft; const now = said(t, t.state), line = under(t);
  const inside = <><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs }}><ChatIcon name={ICON[t.kind]} size={16} color={ink} /><Text style={[ct.small, { color: soft, flexShrink: 1 }]}>{kindName(t.kind)}</Text></View>
    <Text style={{ fontWeight: '700', color: ink }}>{t.gone ? $t(K + 'gone', "This isn't shown any more") : t.title}</Text>
    {t.gone ? null : <>
      {line ? <Text style={[ct.small, { color: soft }]}>{line}</Text> : null}
      {t.text ? <Text style={{ color: ink }}>{t.text}</Text> : null}
      {(t.parts ?? []).map((p, i) => <Text key={i} style={{ color: ink }}>{(t.parts!.length > 1 ? p.store + ': ' : '') + said(t, p.state)}</Text>)}
      {now ? <Text style={{ fontWeight: '700', color: ink }}>{now}</Text> : null}
      {t.over ? <Text style={[ct.small, { color: soft }]}>{$t(K + 'over', 'It is over')}</Text> : null}
      {t.until ? <Text style={[ct.small, { color: soft }]}>{$t(K + 'until', 'Until {t}').replace('{t}', dateTime(t.until))}</Text> : null}
      {to ? <Text style={{ fontWeight: '700', color: me ? '#fff' : CC.aqua }}>{$t(K + 'open', 'Open')}</Text> : null}</>}
    {note ? <Text style={{ color: ink }}>{note}</Text> : null}</>;
  const box = { gap: S.xs, minWidth: 180, minHeight: 44 } as const;
  return to ? <Pressable accessibilityRole="button" accessibilityLabel={[kindName(t.kind), t.title, line, now, $t(K + 'open', 'Open')].filter(Boolean).join(', ')} onPress={() => nav.navigate(to.name, to.params)} onLongPress={onLong} style={box}>{inside}</Pressable> : <View style={box}>{inside}</View>;
}
