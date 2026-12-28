// LoopVib Business: the one way in (features.loopvibBusiness, OFF). GET /business/home lists the business parts that are on for this
// person; each row opens the screen that already serves it. With the master off this screen and its entry do not exist for anyone.
import { HubTiles } from '../components/HubTiles';
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { LoadState, Screen, Header, Row, Section, ToggleRow } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { grouped, partIcon, shown, type Home } from '../lib/businessHub';
import { HandyRow } from '../handy/Row';

const K = 'app.screens.BusinessHub.';

export function BusinessHub() {
  const on = useConfig(x => (x.cfg.features as any).loopvibBusiness === true); const pageOn = useConfig(x => (x.cfg.features as any).businessPage === true); const navigation = useNavigation<any>();
  const [h, setH] = useState<Home | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<Home>('GET', '/business/home').then(r => { setH(r); setErr(null); }).catch(e => setErr(e?.message ?? $t('app.common.not_available', 'Not available'))); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on) return <Screen><Header title={$t(K + 'title', 'Business')} /><OffNote text={$t(K + 'off', "Business isn't available right now.")} of={['loopvibBusiness']} /></Screen>;
  const rows = h ? shown(h) : [];
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Business')} sub={$t(K + 'sub', 'Everything for your shop or service, in one place.')} />
    {!h ? <LoadState loading={!err} err={err} onRetry={load} /> : err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text> : null}
    {h ? <Card><ToggleRow label={$t(K + 'mine', 'Use Business on this account')} value={h.on} onChange={(v: boolean) => { setH({ ...h, on: v }); call('PUT', '/business/me', { on: v }).then(load).catch(e => { setH({ ...h, on: !v }); setErr(e?.message ?? $t('app.common.not_saved', 'Not saved')); }); }} />
      {h.note ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{h.note}</Text> : null}</Card> : null}
    {grouped(rows).map(([g, list]) => <Section key={g} title={g === 'shop' ? $t(K + 'g_shop', 'Shop') : g === 'customers' ? $t(K + 'g_customers', 'Customers') : $t(K + 'g_numbers', 'Reviews and numbers')}>
      <HubTiles doors={list.map(p => ({ key: p.id, icon: partIcon(p.id), title: p.name, sub: p.sub, open: () => navigation.navigate(p.open) }))}><Card>{list.map(p => <Row key={p.id} icon={partIcon(p.id)} title={p.name} sub={p.sub} onPress={() => navigation.navigate(p.open)} />)}</Card></HubTiles></Section>)}
    {h && h.on ? <Card>
      {pageOn ? <Row icon="plus" title={$t(K + 'setup', 'Open a business account')} sub={$t(K + 'setup_sub', 'Five small steps: name, page, hours, buttons, check.')} onPress={() => navigation.navigate('BusinessSetup')} /> : null}
      <Row icon="user" title={$t(K + 'mode', 'Personal or business')} sub={$t(K + 'mode_sub', 'Switch how this account is used.')} onPress={() => navigation.navigate('AccountMode')} />
    </Card> : null}
    {h && h.on && !rows.length ? <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'none', 'No business tools are switched on yet.')}</Text> : null}<HandyRow sec="biz" ids={['can-we-take-this-order', 'lowest-safe-price', 'break-even-bell', 'staff-for-the-hour']} />
  </Screen></View>;
}
