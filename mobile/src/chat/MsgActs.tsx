// Act on a message (owner's 37 parts, 24; features.chatActs OFF): a day, a phone number, an address, a flight number or an amount in a message gets a small button; a tap shows what can be done.
// Read on this phone only (lib/chatActs.ts). Nothing happens without a second tap, and the other person sees nothing of it.
import React, { useMemo, useState } from 'react';
import { Linking, Platform, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { call } from '../lib/api';
import { actsIn, type Act } from '../lib/chatActs';
import { t as $t, useConfig } from '../lib/config';
import { dateTime } from '../lib/locale';
import { addressLink } from '../lib/raji';
import type { IconName } from '../components/Icon';
import { CC } from './theme';
import { CBtn, CCard, CChip, ct } from './ui';

const K = 'app.chat.MsgActs.'; const ICON: Record<Act['kind'], string> = { flight: 'send', date: 'bell', phone: 'phone', address: 'pin', amount: 'wallet' };
const label = (a: Act) => (a.kind === 'address' ? $t(K + 'address', 'Address') : a.text);
export function MsgActs({ text, at, me, convId, navigation, show }: { text?: string | null; at: number; me: boolean; convId: string; navigation: any; show: (m: string, bad?: boolean) => void }) {
  const found = useMemo(() => actsIn(text, at), [text, at]); const [open, setOpen] = useState<Act | null>(null), [busy, setBusy] = useState(false); const tabs = useConfig(x => (x.cfg as any).addons?.hush?.tab !== false);
  const acts = found.filter(a => a.kind !== 'date' || (a.at ?? 0) > Date.now()); if (!acts.length) return null;
  const copy = (t: string) => Clipboard.setStringAsync(t).then(() => show($t(K + 'copied', 'Copied'))).catch(() => {}); const go = (url: string) => Linking.openURL(url).catch(() => show($t(K + 'no_app', 'No app on this phone can open this.'), true));
  const when = (a: Act) => a.at ?? acts.find(x => x.kind === 'date')?.at ?? null;
  const remind = async (a: Act) => { const t = when(a); if (!t || busy) return; setBusy(true); try { await call('POST', '/me/planner/tasks', { title: (text ?? '').trim().replace(/\s+/g, ' ').slice(0, 200), due: t, remindAt: t }); show($t(K + 'set', 'Reminder set for {t}').replace('{t}', dateTime(t))); setOpen(null); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.'), true); } finally { setBusy(false); } };
  const a = open, t = a ? when(a) : null;
  return <View style={{ alignSelf: me ? 'flex-end' : 'flex-start', maxWidth: '88%', marginBottom: 8 }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: me ? 'flex-end' : 'flex-start' }}>{acts.map(x => <CChip key={x.kind} icon={ICON[x.kind] as any} label={label(x)} active={open?.kind === x.kind} onPress={() => setOpen(open?.kind === x.kind ? null : x)} />)}</View>
    {a ? <CCard style={{ marginTop: 6 }}><Text style={ct.h3}>{a.text}</Text>{a.kind === 'date' && a.at ? <Text style={ct.small}>{dateTime(a.at, { weekday: 'long', day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' })}</Text> : null}
      {a.kind === 'flight' ? <Text style={[ct.small, { marginTop: 4 }]}>{$t(K + 'flight', 'Please check the time on the airline’s own page.')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
        {t && (a.kind === 'date' || a.kind === 'flight') ? <CBtn small title={$t(K + 'remind', 'Remind me')} disabled={busy} onPress={() => remind(a)} /> : null}
        {a.kind === 'phone' ? <><CBtn small title={$t(K + 'call', 'Call')} onPress={() => go(`tel:${a.number}`)} /><CBtn small kind="ghost" title={$t(K + 'sms', 'Text message')} onPress={() => go(`sms:${a.number}`)} /></> : null}
        {a.kind === 'address' ? <CBtn small title={$t(K + 'map', 'Show on a map')} onPress={() => go(addressLink(Platform.OS, a.text))} /> : null}
        {a.kind === 'amount' && tabs ? <CBtn small title={$t(K + 'split', 'Split it')} onPress={() => navigation.navigate('HushTab', { convId, amount: a.amount })} /> : null}
        <CBtn small kind="ghost" title={$t(K + 'copy', 'Copy')} onPress={() => copy(a.kind === 'phone' ? a.number! : a.text)} /></View></CCard> : null}</View>;
}
