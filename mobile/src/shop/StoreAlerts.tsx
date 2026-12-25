// How a new order rings in a store (server: shop_alerts.py; shop + shopRing, OFF). Owner and managers choose for the store; everybody chooses for themselves.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Field, Section, ToggleRow, useToast } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { RingSetup, ReadAloudRow } from './Ring';
import { keep } from './storeApi';
import { Frame, Off, Wait, failed, useLoad, useStore } from './storeKit';

const K = 'app.shop.store.'; const good = (t: string) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t);
export function ShopStoreAlerts({ route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopRing'), { store } = useStore(id), title = $t(K + 'alerts', 'Order alerts'); const l = useLoad(id && on ? () => keep.alerts(id) : null, [id, on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false), [a, setA] = useState(''), [b, setB] = useState(''); const v = l.v;
  useEffect(() => { if (v) { setA(v.from ?? ''); setB(v.to ?? ''); } }, [v?.from, v?.to]);
  if (!on) return <Off title={title} />;
  const put = async (x: Record<string, unknown>) => { if (busy) return; setBusy(true); try { l.set(await keep.setAlerts(id, x)); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreAlerts" store={store} title={title} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <><><RingSetup /><ReadAloudRow /></>
    <Card>{v.mayChange ? <ToggleRow label={$t(K + 'al_on', 'Ring when an order comes')} value={v.on} onChange={x => put({ on: x })} /> : <Text style={T.h3}>{v.on ? $t(K + 'al_is_on', 'New orders ring in this store.') : $t(K + 'al_is_off', 'New orders do not ring in this store.')}</Text>}
      <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'al_how', 'It rings for {n} seconds at most, on all these phones. When one of you answers the order, it stops on all. It never rings while the store is closed.').replace('{n}', String(v.seconds))}</Text></Card>
    <Section title={$t(K + 'al_who', 'Who is told?')}><Card>{v.people.map(p => <ToggleRow key={p.id} label={p.me ? $t(K + 'al_me', 'Me') : p.name} value={p.on} onChange={x => put({ person: p.id, personOn: x })} />)}</Card></Section>
    {v.mayChange ? <Section title={$t(K + 'al_quiet', 'Quiet hours')}><Card><Text style={T.small}>{$t(K + 'al_quiet_why', 'Orders still come in, they just do not ring.')}</Text><View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.md }}><View style={{ flex: 1 }}><Field label={$t(K + 'al_from', 'From')} value={a} onChangeText={setA} maxLength={5} placeholder="22:00" /></View><View style={{ flex: 1 }}><Field label={$t(K + 'al_to', 'Until')} value={b} onChangeText={setB} maxLength={5} placeholder="07:00" /></View></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => (good(a) && good(b) ? put({ from: a, to: b }) : show($t(K + 'al_bad', 'Write the times like 22:00'), 'err'))} />{v.from ? <Btn small kind="ghost" title={$t(K + 'al_none', 'No quiet hours')} disabled={busy} onPress={() => put({ noQuiet: true })} /> : null}</View></Card></Section> : null}</> : null}</Frame>{toast}</View>;
}
