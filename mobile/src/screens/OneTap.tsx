// OneTap: what is connected, and the person's own orders and rides. While nothing is connected there is nothing to order here, and it says so.
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import { dateTime } from '../lib/locale';
import React, { useCallback, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadState, Remark } from '../components/UI';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { Ev } from '../lib/motionEvent';
import { MomentArt } from '../components/MomentArt';
import { OneTapAsk } from './OneTapAsk';
import { addPage, mayAsk, mayForget, nameOf as nameOfRule, namesFrom, OneTapOrder, orderLine, stateWord, total } from '../lib/onetapRules';

/** The order's word moves once when its state changes while you look; each state has its own switch. */
const STATE_MOTION: Record<string, string> = { placed: 'both.moment_onetap_40', accepted: 'both.moment_onetap_44', on_the_way: 'both.moment_onetap_48', cancelled: 'both.moment_onetap_51', refused: 'both.moment_onetap_43', delivered: 'both.moment_onetap_50', link: 'both.moment_onetap_44' };
export const stateMotion = (app: string, state: string) => (state === 'done' ? (app === 'ride' ? 'both.moment_onetap_61' : 'both.moment_onetap_50') : Object.hasOwn(STATE_MOTION, state) ? STATE_MOTION[state] : 'both.moment_onetap_42');

type Mine = { count: number; unknown: number; items: OneTapOrder[]; next: number | null };
type App = { app: string; name: string; connected: boolean };

export function OneTap() {
  const [apps, setApps] = useState<App[] | null>(null); const [d, setD] = useState<Mine | null>(null);
  const [err, setErr] = useState<string | null>(null); const [refused, setRefused] = useState(false); /* R114: the switch note only on the server 403 */ const [said, setSaid] = useState<{ id: string; text: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null); const [sure, setSure] = useState<string | null>(null);
  const [asks, setAsks] = useState(false);   // One Tap requests to LoopVib shops are on: they stand first, and an empty partner part isn't shown under them
  const turn = useRef(0); const working = useRef(false);
  const load = useCallback(async () => {
    const t = ++turn.current; setErr(null); setRefused(false);
    try {
      const [s, m] = await Promise.all([call<{ apps: App[] }>('GET', '/onetap/status'), call<Mine>('GET', '/onetap/orders')]);
      if (t === turn.current) { setApps(s.apps); setD(m); }
    } catch (e: any) { if (t === turn.current) { setErr(e?.message ?? 'This could not be loaded'); setRefused(e?.status === 403); } }
  }, []);
  usePulled(load);
  useFocusEffect(useCallback(() => { load(); return () => { turn.current++; }; }, [load]));
  const run = async (id: string, f: () => Promise<void>) => {
    if (working.current) return; working.current = true; setBusy(id); setSaid(null);
    try { await f(); } catch (e: any) { setSaid({ id, text: e?.message ?? 'That did not work. Please try again.' }); }
    finally { working.current = false; setBusy(null); setSure(null); }
  };
  const ask = (o: OneTapOrder) => run(o.id, async () => {
    const n = await call<OneTapOrder>('POST', `/onetap/orders/${o.id}/ask`);
    await load(); setSaid({ id: o.id, text: n.state === 'unknown' ? `${nameOf(o.app)} doesn't know it yet. Nothing was ordered again.` : stateWord(n.state) });
  });
  const forget = (o: OneTapOrder) => run(o.id, async () => { await call('DELETE', `/onetap/orders/${o.id}`); await load(); });
  const more = () => run('more', async () => {
    const t = turn.current; const n = await call<Mine>('GET', `/onetap/orders?before=${d!.next}`);
    if (t === turn.current) setD(x => (x ? { ...x, items: addPage(x.items, n.items), next: n.next } : n));
  });
  const names = namesFrom(apps); const nameOf = (app: string) => nameOfRule(app, names[app]);   // the admin's partner name
  const linked = (app: string) => apps?.some(a => a.app === app && a.connected) === true;
  return (
    <Screen>
      <Header title={$t("app.screens.OneTap.onetap", "OneTap")} sub={asks ? $t("app.screens.OneTap.sub_asks", "Ask shops on LoopVib") : $t("app.screens.OneTap.sub", "Orders from our partner apps")} />
      <OneTapAsk shown={setAsks} />
      {asks && d && apps && !apps.length && !d.items.length ? null : !d || !apps ? <><LoadState loading={!err} err={err} onRetry={load} />{err && refused ? <Remark feature="oneTapOrders" /> : null}</> : <>
        {err ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginBottom: 10 }]}>{`${err} What you see may be old.`}</Text> : null}
        {apps.map(a => (
          <Card key={a.app} style={{ marginBottom: 10 }}>
            <Text style={T.h3}>{a.name}</Text>
            <Ev motionKey="both.moment_onetap_21" kind="pop" when={a.connected} trigger={a.connected}><Ev motionKey="both.moment_onetap_22" kind="slide" when={!a.connected} trigger={a.connected}><Text style={T.small}>{a.connected ? 'Connected' : `${a.name} isn't connected to LoopVib yet. Please use the ${a.name} app.`}</Text></Ev></Ev>
          </Card>
        ))}
        <Text accessibilityRole="header" style={[T.h3, { marginTop: 8 }]}>{$t("app.screens.OneTap.my_orders_and_rides", "My orders and rides")}</Text>
        {d.count > 0 ? <MomentArt motionKey="both.moment_onetap_66" trigger={d.count} size={28} /> : null}<Text style={[T.small, { marginBottom: 10 }]}>{orderLine(d.count, d.unknown)}</Text>
        {d.items.map(o => (
          <Ev key={o.id} motionKey="both.moment_onetap_64" kind="rise"><Card style={{ marginBottom: 10 }}>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8 }}>
              <Text style={T.h3}>{nameOf(o.app)}</Text><MomentArt motionKey={stateMotion(o.app, o.state)} trigger={o.state} /><Ev motionKey={stateMotion(o.app, o.state)} kind="rise" trigger={o.state}><Text style={T.body}>{stateWord(o.state)}</Text></Ev>
            </View>
            <Text style={T.small}>{[dateTime(o.at), total(o), o.ref ?? ''].filter(Boolean).join(' · ')}</Text>
            {o.url ? <Btn small kind="ghost" title={$t('app.own.see_map', 'See where it is')} onPress={() => { openLinkSafely(o.url!); }} /> : null}
            {o.text ? <Text style={[T.body, { marginTop: 6 }]}>{o.text}</Text> : null}
            {said?.id === o.id ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }]}>{said.text}</Text> : null}
            <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
              {busy === o.id ? <MomentArt motionKey="both.moment_onetap_41" size={28} /> : null}
              {mayAsk(o, linked(o.app)) ? <Btn small kind="ghost" title={busy === o.id ? 'Asking…' : `Ask ${nameOf(o.app)}`} disabled={!!busy} onPress={() => ask(o)} /> : null}
              {mayForget(o) ? <Btn small kind="ghost" title={sure === o.id ? 'Remove it from LoopVib' : 'Remove'} disabled={!!busy} onPress={() => (sure === o.id ? forget(o) : setSure(o.id))} /> : null}
            </View>
            {sure === o.id ? <Text style={[T.small, { marginTop: 6 }]}>{`${nameOf(o.app)} keeps its own record. Press again to remove it here.`}</Text> : null}
          </Card></Ev>
        ))}
        {said?.id === 'more' ? <Text accessibilityLiveRegion="polite" style={T.small}>{said.text}</Text> : null}
        {d.next ? <Btn small kind="ghost" title={busy === 'more' ? 'Loading…' : 'Show more'} disabled={!!busy} onPress={more} /> : null}
      </>}
    </Screen>
  );
}
