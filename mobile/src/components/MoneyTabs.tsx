// R22 screen fixes 50: plan, payments, receipts, access and wallet are one page with tabs. Each screen keeps its own route,
// so every old link still opens the right tab. Access and Wallet show only while their own switch is on.
import { TourSpot } from './Tour';
import { vsp } from '../theme/tokens';
import React, { createContext, useContext, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, S, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { pickOf } from '../theme/skyline';
import { Header } from './UI';
import { t as $t, useConfig } from '../lib/config';
import { paySees, type PaySee } from '../lib/payKinds';
import { moneyTabs, type MoneyTab } from '../lib/moneyTabs';

const BODY: Partial<Record<MoneyTab, React.ComponentType<any>>> = {};
const Ctx = createContext<{ tab: MoneyTab; go: (t: MoneyTab) => void }>({ tab: 'plan', go: () => {} });
export const useMoneyTab = () => useContext(Ctx);

/** Wraps one of the five screens: opened by its own route it starts on its own tab, and the tabs swap the body in place. */
export function moneyPage(start: MoneyTab, Body: React.ComponentType<any>) {
  BODY[start] = Body;
  return function MoneyPage(p: any) {
    const [tab, go] = useState<MoneyTab>(start); const Now = BODY[tab] ?? Body;
    return <Ctx.Provider value={{ tab, go }}><Now {...p} /></Ctx.Provider>;
  };
}

export function MoneyHead({ sub, right }: { sub?: string; right?: React.ReactNode }) {
  const { tab, go } = useMoneyTab(); const sky = useSkyline('glow');
  const access = useConfig(x => (x.cfg.features as any).access_v2 === true), wallet = useConfig(x => (x.cfg.features as any).wallet === true);
  const cfg = useConfig(x => x.cfg), sees = (w: PaySee) => paySees(cfg, w);
  const name: Record<MoneyTab, string> = { plan: $t("app.components.MoneyTabs.plan", "Plan"), payments: $t("app.components.MoneyTabs.payments", "Payments"), receipts: $t("app.components.MoneyTabs.receipts", "Receipts"), access: $t("app.components.MoneyTabs.access", "Access"), wallet: $t("app.components.MoneyTabs.wallet", "Wallet") };
  return <>
    <Header title={$t("app.components.MoneyTabs.plan_and_payments", "Plan and payments")} sub={sub} right={right} />
    <View accessibilityRole="tablist" style={{ flexDirection: 'row', flexWrap: 'wrap', padding: vsp(4), marginBottom: S.md, borderRadius: 24, backgroundColor: sky ? sky.c.surface2 : C.surface }}>
      {moneyTabs(access, wallet, tab).filter(k => k === tab || (k === 'receipts' ? sees('receipts') : k === 'payments' ? sees('paid') : true)).map(k => { const on = k === tab; const el = (
        <Pressable key={k} onPress={() => go(k)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={name[k]}
          style={{ flexGrow: 1, minHeight: 44, borderRadius: 20, overflow: 'hidden', alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(7), backgroundColor: on && !sky ? C.violet : 'transparent' }}>
          {on && sky ? <LinearGradient colors={pickOf(sky.c, sky.mode).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ position: 'absolute', top: 0, right: 0, bottom: 0, left: 0 }} /> : null}
          <Text numberOfLines={1} style={[sky ? sky.type.label : T.small, { color: on ? (sky ? pickOf(sky.c, sky.mode).ink : '#fff') : sky ? sky.c.inkSoft : C.inkSoft, fontWeight: on ? '700' : '600' }]}>{name[k]}</Text>
        </Pressable>); return k === 'receipts' ? <TourSpot key={k} id="wallet.bills" style={{ flexGrow: 1 }}>{el}</TourSpot> : el; })}
    </View>
  </>;
}
