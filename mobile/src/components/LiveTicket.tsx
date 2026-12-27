// A ticket for a live that is announced (liveTickets, OFF; server live_tickets.py). The maker names the price before it starts, a viewer pays it once, then the live opens for them.
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Field, Tag, useToast } from './UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { inr } from '../lib/locale';
import { payTitle, usePayShown } from '../lib/payShown';
import { typedPaise } from '../lib/planLengths';
import { useGet } from '../lib/useGet';
import { checkout, PayLabel, PayMethods } from '../screens/Money2';
import { RefundRule } from './RefundRule';

const K = 'app.components.LiveTicket.';
type Info = { price: number; mine: boolean };
export function LiveTicket({ id, host, mine, onOpen }: { id: string; host?: string; mine?: boolean; onOpen?: () => void }) {
  const on = useSwitch('liveTickets'), shown = usePayShown('ticket'), g = useGet<Info>(on ? `/live/${encodeURIComponent(id)}/ticket` : null); const { toast, show } = useToast();
  const [typing, setTyping] = useState<string | null>(null), [busy, setBusy] = useState(false), going = useRef(false); const d = g.d; if (!on || !d) return null;
  const run = async (f: () => Promise<unknown>) => { if (going.current) return; going.current = true; setBusy(true); try { await f(); await g.load(); } catch (e: any) { show(e.message, 'err'); } finally { going.current = false; setBusy(false); } };
  const save = (price: number) => run(async () => { await call('PUT', `/live/${encodeURIComponent(id)}/ticket`, { price }); setTyping(null); show(price ? $t(K + 'saved', 'The ticket price is saved') : $t(K + 'gone', 'This live is free now')); });
  if (mine) {
    if (!shown && !d.price) return null; const paise = typing === null ? null : typedPaise(typing);
    return <View style={{ gap: S.sm, marginTop: S.sm, alignSelf: 'stretch' }}>
      <Text style={T.body}>{d.price ? $t(K + 'costs', 'A ticket costs {a}').replace('{a}', inr(d.price)) : $t(K + 'free', 'Free for everybody')}</Text>
      {typing === null ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{shown ? <Btn small kind="ghost" title={d.price ? $t(K + 'change', 'Change the price') : $t(K + 'sell', 'Sell tickets')} onPress={() => setTyping(d.price ? String(d.price / 100) : '')} /> : null}{d.price ? <Btn small kind="ghost" disabled={busy} title={$t(K + 'make_free', 'Make it free')} onPress={() => save(0)} /> : null}</View>
        : <><Field label={$t(K + 'price', 'Price of a ticket in rupees')} value={typing} onChangeText={setTyping} keyboardType="decimal-pad" maxLength={8} /><Text style={T.small}>{$t(K + 'price_hint', 'It can’t change once somebody has paid.')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small disabled={busy || paise === null || paise < 100} title={$t(K + 'save', 'Save the price')} onPress={() => save(paise!)} /><Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={() => setTyping(null)} /></View></>}{toast}</View>;
  }
  if (!d.price) return null;
  if (d.mine) return <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm, marginTop: S.sm }}><Tag label={$t(K + 'have', 'You have a ticket')} />{onOpen ? <Btn small title={$t(K + 'go_in', 'Go in')} onPress={onOpen} /> : null}</View>;
  return <View style={{ gap: S.sm, marginTop: S.sm, alignSelf: 'stretch' }}><Text style={T.body}>{$t(K + 'needs', 'This live needs a ticket.')}</Text>
    {shown ? <><PayLabel /><PayMethods kind="ticket" />{host ? <RefundRule creatorId={host} /> : null}<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small disabled={busy} title={`${payTitle(inr(d.price))} ${$t(K + 'for_ticket', 'for a ticket')}`} onPress={() => run(() => checkout(`/live/${encodeURIComponent(id)}/ticket/buy`, {}, show))} />
      <Btn small kind="ghost" title={$t(K + 'paid', 'I have paid')} onPress={() => run(async () => {})} /></View></> : null}{toast}</View>;
}
