// Creator hub cards (features.creatorHubCards, OFF): this week's planned posts, posts that didn't go out, brand work due soon,
// money waiting vs paid. Only real answers of the server and the phone's own outbox; each card loads on its own and says when it can't.
import React, { useCallback, useEffect, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Row, Section } from '../components/UI';
import { ListSkeleton } from '../lib/motion';
import { call, online, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { date, dateTime, inr } from '../lib/locale';
import { useOutbox, retry } from '../lib/outbox';
import { failedPosts, moneySplit, plannedThisWeek, weekStrip, workDue, type Planned, type Work } from '../lib/creatorCards';

type Got<X> = { d: X | null; err: boolean; load: () => void };
function useGot<X>(path: string, on: boolean): Got<X> {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState(false);
  const load = useCallback(() => { if (!on || !online()) return; setErr(false); call<X>('GET', path).then(setD, () => setErr(true)); }, [path, on]);
  useEffect(load, [load]);
  return { d, err, load };
}
const Oops = ({ said, again }: { said: string; again: () => void }) => <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{said}</Text>
  <Btn small kind="ghost" title={$t("app.screens.CreatorHubCards.try_again", "Try again")} onPress={again} style={{ marginTop: S.xs, alignSelf: 'flex-start' }} /></Card>;

export function CreatorHubCards({ navigation }: { navigation: any }) {
  const on = useSwitch('creatorHubCards');
  const plan = useGot<{ items: Planned[]; enabled: boolean }>('/posts/scheduled', on);
  const work = useGot<Work[]>('/me/applications', on);
  const money = useGot<Record<string, unknown>>('/me/earnings', on);
  const me = useSession(s => s.activeId); const out = useOutbox(s => s.items);
  useEffect(() => navigation?.addListener?.('focus', () => { plan.load(); work.load(); money.load(); }), [navigation, plan.load, work.load, money.load]);
  if (!on || !online()) return null;
  const now = Date.now(); const failed = failedPosts(out as any, me); const due = work.d ? workDue(now, work.d) : [];
  const week = plan.d ? plannedThisWeek(now, plan.d.items) : []; const strip = plan.d ? weekStrip(now, plan.d.items) : [];
  const cash = moneySplit(money.d as any);
  return <Section title={$t("app.screens.CreatorHubCards.this_week", "Your week")}>
    {plan.err ? <Oops said={$t("app.screens.CreatorHubCards.plan_err", "Your planned posts didn't load.")} again={plan.load} /> : !plan.d ? <ListSkeleton rows={2} label={$t("app.screens.CreatorHubCards.loading_week", "Loading your week")} /> : plan.d.enabled === false && !plan.d.items.length ? null :
      <Card holds style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('Scheduled')}>
        <Text style={T.h3}>{$t("app.screens.CreatorHubCards.planned", "Planned posts")}</Text>
        <View style={{ flexDirection: 'row', gap: 4, marginTop: S.sm }} accessible accessibilityLabel={$t("app.screens.CreatorHubCards.n_this_week", "{n} planned in the next 7 days").replace('{n}', String(week.length))}>
          {strip.map(d => <View key={d.key} style={{ flex: 1, alignItems: 'center', paddingVertical: S.xs, borderRadius: R.sm, backgroundColor: d.count ? C.violetSoft : C.track, borderWidth: d.today ? 1 : 0, borderColor: C.violet }}>
            <Text style={[T.small, { color: C.ink, fontWeight: d.count ? '700' : '400' }]}>{d.day}</Text><Text style={[T.small, { color: linkInk() }]}>{d.count || ' '}</Text></View>)}
        </View>
        {week.length ? week.slice(0, 3).map(p => <Text key={p.id} style={[T.small, { marginTop: S.xs }]} numberOfLines={2}>{dateTime(p.publishAt!)} · {(p.text || $t("app.screens.CreatorHubCards.a_post", "A post")).slice(0, 60)}</Text>)
          : <><Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.CreatorHubCards.nothing_planned", "Nothing planned for the next 7 days.")}</Text>
            <Btn small kind="ghost" icon="plus" title={$t("app.screens.CreatorHubCards.plan_one", "Plan a post")} onPress={() => navigation.navigate('NewPost')} style={{ marginTop: S.xs, alignSelf: 'flex-start' }} /></>}
      </Card>}
    {failed.length ? <Card style={{ marginBottom: S.sm }}>
      <Text style={T.h3}>{failed.length === 1 ? $t("app.screens.CreatorHubCards.one_failed", "1 post didn't go out") : $t("app.screens.CreatorHubCards.n_failed", "{n} posts didn't go out").replace('{n}', String(failed.length))}</Text>
      <Text style={T.small} numberOfLines={2}>{failed[0].label}{failed[0].error ? ` · ${failed[0].error}` : ''}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small title={$t("app.screens.CreatorHubCards.send_again", "Send again")} onPress={() => failed.forEach(f => retry(f.id))} />
        <Btn small kind="ghost" title={$t("app.screens.CreatorHubCards.see_them", "See them")} onPress={() => navigation.navigate('Outbox')} /></View>
    </Card> : null}
    {work.err ? <Oops said={$t("app.screens.CreatorHubCards.work_err", "Your brand work didn't load.")} again={work.load} /> : due.length ? <Card style={{ marginBottom: S.sm }}>
      <Text style={T.h3}>{$t("app.screens.CreatorHubCards.brand_due", "Brand work due")}</Text>
      {due.slice(0, 3).map(w => <Row key={w.id} icon="calendar" title={w.brief!.title} tint={w.late ? C.danger : C.violet}
        sub={w.late ? $t("app.screens.CreatorHubCards.past_day", "The last day has passed") : `${w.status === 'fix' ? $t("app.screens.CreatorHubCards.change_asked", "A change is asked") + ' · ' : ''}${$t("app.screens.CreatorHubCards.due_on", "Due {day}").replace('{day}', date(w.brief!.deadline))}`}
        onPress={() => navigation.navigate('Marketplace', { tab: 'work' })} />)}
    </Card> : null}
    {money.err ? <Oops said={$t("app.screens.CreatorHubCards.money_err", "Your money didn't load.")} again={money.load} /> : cash && (cash.waiting || cash.held || cash.paid) ? <Card style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('Earnings')}>
      <Text style={T.h3}>{$t("app.screens.CreatorHubCards.money", "Money")}</Text>
      <View style={{ flexDirection: 'row', gap: S.md, marginTop: S.xs }}>
        <View style={{ flex: 1 }}><Text style={T.small}>{$t("app.screens.CreatorHubCards.waiting", "Waiting")}</Text><Text style={[T.h3, { color: C.ink }]}>{inr(cash.waiting + cash.held)}</Text></View>
        <View style={{ flex: 1 }}><Text style={T.small}>{$t("app.screens.CreatorHubCards.paid_out", "Paid out")}</Text><Text style={[T.h3, { color: C.ink }]}>{inr(cash.paid)}</Text></View>
      </View>
      {cash.held ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.CreatorHubCards.on_hold", "{sum} of it is on hold").replace('{sum}', inr(cash.held))}</Text> : null}
    </Card> : null}
  </Section>;
}
