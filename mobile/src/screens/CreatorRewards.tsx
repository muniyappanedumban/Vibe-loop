// Level rewards, milestones and season campaigns (REST_23 section V; backend creator_rewards.py). Switches creatorLevels, creatorMilestones, creatorSeasons, all OFF; each person's own on/off at the top.
import { PrintBand, StateRing } from '../components/MoneyTop';
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Header, LoadError, Screen, ToggleRow, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { date, inr, num } from '../lib/locale';
import { usePulled } from '../lib/usePulled';
import { levelName, nextLevel, nothing, percent, type Aim, type Rewards } from '../lib/creatorRewards';
import { C, S, T } from '../theme/tokens';

const n = (x: number) => num(x, 3);
const unit = (w: string) => w === 'watch' ? $t('app.screens.CreatorRewards.minutes', 'minutes watched') : $t('app.screens.CreatorRewards.views', 'checked views');
function Bar({ have, goal, what }: { have: number; goal: number; what: string }) {
  const p = percent(have, goal);
  return <View accessible accessibilityLabel={`${n(have)} / ${n(goal)} ${unit(what)}`} style={{ marginTop: 6 }}><View style={{ height: 8, borderRadius: 4, backgroundColor: C.line }}><View style={{ height: 8, borderRadius: 4, backgroundColor: C.violet, width: `${p}%` }} /></View>
    <Text style={[T.small, { marginTop: 2 }]}>{n(have)} / {n(goal)} {unit(what)}</Text></View>;
}
const Amount = ({ paise }: { paise: number }) => paise > 0 ? <Text style={T.small}>{$t('app.screens.CreatorRewards.reward', 'Reward')}: {inr(paise)}</Text> : null;
const Goal = ({ x }: { x: Aim }) => x.done ? <Text style={[T.small, { marginTop: 6 }]}>{$t('app.screens.CreatorRewards.reached', 'Reached')}</Text> : <Bar have={x.have} goal={x.goal} what={x.what} />;

export function CreatorRewards() {
  const a = useSwitch('creatorLevels'), b = useSwitch('creatorMilestones'), c = useSwitch('creatorSeasons'); const on = a || b || c; const { toast, show } = useToast(); const [d, setD] = useState<Rewards | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const fail = (e: any) => e?.message ?? $t('app.screens.BrandDeals.failed', 'That did not work. Try again.');
  const load = () => { if (!on) return; setErr(null); call<Rewards>('GET', '/me/creator-rewards').then(setD).catch(e => setErr(fail(e))); };
  usePulled(load); useEffect(load, [on]);
  const act = (p: Promise<Rewards>) => { setBusy(true); p.then(setD).catch(e => show(fail(e), 'err')).finally(() => setBusy(false)); };
  const l = d?.levels, next = l ? nextLevel(l) : null;
  return <View style={{ flex: 1 }}><Screen><Header title={$t('app.screens.CreatorRewards.title', 'Creator rewards')} sub={$t('app.screens.CreatorRewards.sub', 'Only checked views and minutes count')} />
    {!on ? <Card><Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text></Card> : err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : <>
      <Card style={{ marginBottom: S.md }}><ToggleRow label={$t('app.screens.CreatorRewards.take_part', 'Take part')} value={d.on} onChange={v => { if (!busy) act(call('PUT', '/me/creator-rewards', { on: v })); }} />
        <Text style={T.small}>{d.on ? $t('app.screens.CreatorRewards.on_note', 'An amount is an estimate until the month is checked and approved.') : $t('app.screens.CreatorRewards.off_note', 'Counting starts on the day you switch this on.')}</Text></Card>
      {nothing(d) ? <Text style={T.small}>{$t('app.screens.CreatorRewards.none', 'Nothing is open right now.')}</Text> : null}
      {l?.items.length ? <Card style={{ marginBottom: S.md }}>{levelName(l) ? <PrintBand who={levelName(l)!} /> : null}<Text style={T.h3}>{$t('app.screens.CreatorRewards.level', 'Your level')}: {levelName(l) ?? $t('app.screens.CreatorRewards.no_level', 'none yet')}</Text>
        <Text style={T.small}>{$t('app.screens.CreatorRewards.level_note', 'Counted again every month from the month before.')}</Text>
        {next ? <View style={{ marginTop: S.sm }}><Text style={T.body}>{sayWith($t('app.screens.CreatorRewards.next', 'This month, for {x}'), next.name)}</Text><Amount paise={next.paise} />{next.views ? <Bar have={l.month.views} goal={next.views} what="views" /> : null}{next.watch ? <Bar have={l.month.watch} goal={next.watch} what="watch" /> : null}</View> : null}</Card> : null}
      {d.seasons?.map(s => <Card key={s.id} style={{ marginBottom: S.md }}>{s.joined && s.goal > 0 ? <StateRing full={s.done ? 1 : Math.min(0.95, s.have / s.goal)} tone={s.done ? 'good' : 'wait'} size={72} /> : null}<Text style={T.h3}>{s.name}</Text><Text style={T.small}>{date(Date.parse(s.from))} – {date(Date.parse(s.to))}</Text><Amount paise={s.paise} />{s.rules ? <Text style={[T.body, { marginTop: 6 }]}>{s.rules}</Text> : null}
        {s.joined ? <Goal x={s} /> : <Text style={[T.small, { marginTop: 6 }]}>{n(s.goal)} {unit(s.what)}</Text>}
        {s.done ? null : <Btn small kind={s.joined ? 'ghost' : undefined} style={{ marginTop: S.sm }} disabled={busy || !d.on} title={s.joined ? $t('app.screens.CreatorRewards.leave', 'Leave') : $t('app.screens.CreatorRewards.join', 'Join')} onPress={() => act(call('POST', `/me/creator-rewards/seasons/${s.id}/${s.joined ? 'leave' : 'join'}`, {}))} />}</Card>)}
      {d.milestones?.length ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t('app.screens.CreatorRewards.milestones', 'Milestones')}</Text>{d.milestones.map(m => <View key={m.id} style={{ marginTop: S.md }}><Text style={T.body}>{m.name}</Text><Amount paise={m.paise} /><Goal x={m} /></View>)}</Card> : null}
      {d.got.length ? <Card><Text style={T.h3}>{$t('app.screens.CreatorRewards.got', 'What you reached')}</Text>{d.got.map((g, i) => <View key={i} style={{ marginTop: S.sm }}><Text style={T.body}>{g.name}{g.paise ? ` · ${inr(g.paise)}` : ''}</Text><Text style={T.small}>{date(g.at)}{g.why ? ` · ${$t('app.screens.CreatorRewards.no_amount', 'No amount counted')}: ${g.why}` : ''}</Text></View>)}</Card> : null}</>}
  </Screen>{toast}</View>;
}
