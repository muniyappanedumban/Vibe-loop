// Simple mode: everything that used to sit on Home and Profile besides stories, posts, Edit and Share. Nothing is removed: the same
// screens, behind the same switches, in one place. Profile > Tools opens it.
import { vsp } from '../theme/tokens';
import React from 'react';
import { t as $t, useConfig, useSwitch, useFeature } from '../lib/config';
import { Screen, Header, Card, Row, Section } from '../components/UI';
import { useMoney } from './Money2';
import { S } from '../theme/tokens';
import { online } from '../lib/api';
import { MeSectionCards } from './MeSections';
import { sectionOn } from '../lib/sectionSwitches';
import { toolsFrom, PLACED_ROUTES, shownInTools } from '../lib/simplePlaces';
import { useSimple } from '../lib/simple';
import { doorOf } from '../lib/oneDoor';
import { vibeIdOn } from '../lib/vibeModules';
import type { IconName } from '../components/Icon';

export function ProfileTools({ navigation }: any) {
  const moneyOn = useMoney(undefined, 'product'), adsOn = useMoney('ads', 'ad_topup'); const f = useConfig(s => s.cfg.features) as any;
  const personas = useFeature('personas'), reel = useFeature('lifeReel'), learnA = useSwitch('learnRoute'), learnB = useSwitch('learnRouteMobile');
  const spark = useConfig(c => (c.cfg as any).addons?.glow?.dailySpark) !== false; const on = online();
  const simple = useSimple(); const [more, setMore] = React.useState(false); const show = (r: string) => shownInTools(r, simple, more);
  const cfg = useConfig(s => s.cfg) as any; const all = toolsFrom(cfg); const placed = all.filter(x => show(x.route));   // the admin's choice and order; each item's own switch is applied by the server
  const rows: [boolean, string, IconName, string, any?][] = [
    [on && adsOn, $t('app.screens.ProfileTools.promote', 'Promote my profile'), 'bolt', 'BusinessCampaignNew', { kind: 'profile_promotion' }],
    [moneyOn && !!f.store, $t('app.screens.ProfileTools.shop', 'My shop'), 'shop', 'Stash'],
    [on, $t('app.screens.ProfileTools.numbers', 'My numbers'), 'chart', 'CreatorInsights'],
    [on, $t('app.screens.ProfileTools.highlights', 'Saved stories'), 'star', 'Highlights'],
    [on && personas, $t('app.screens.ProfileTools.personas', 'Personas'), 'users', 'Personas'],
    [on && reel, $t('app.screens.ProfileTools.year', 'My year'), 'spark', 'LifeReel'],
    [on && learnA && learnB, $t('app.screens.ProfileTools.learn', 'Learn'), 'book', 'LearnRouteHome'],
    [on && spark, $t('app.screens.ProfileTools.question', 'Question of the day'), 'spark', 'DailySpark'],
    [on && f.myDay === true, $t('app.screens.MyDay.title', 'My Day'), 'calendar', 'MyDay'],
    [true, $t('app.screens.ProfileTools.code', 'My code'), 'link', 'MyCode'],
    [on && simple && vibeIdOn(f), $t('app.screens.ProfileTools.id_card', 'Identity card'), 'user', 'VibeId'],
    [true, $t('app.screens.ProfileTools.extras', 'More in Glow'), 'layers', 'GlowExtras'],
  ];
  return <Screen><Header title={$t('app.screens.ProfileTools.title', 'Tools')} sub={$t('app.screens.ProfileTools.sub', 'Business, creating and extras')} />
    {placed.length ? <Card style={{ paddingVertical: vsp(4), marginBottom: S.md }}>{placed.map(x => <Row key={x.route} icon={x.icon as IconName} title={x.title} onPress={() => navigation.navigate(doorOf(x.route, cfg))} />)}</Card> : null}
    <Card style={{ paddingVertical: vsp(4) }}>{rows.filter(r => r[0] && sectionOn(r[3], f) && show(r[3])).map(([, title, icon, to, params]) => <Row key={to} icon={icon} title={title} onPress={() => navigation.navigate(to, params)} />)}
      {simple && !more ? <Row icon="layers" title={$t('app.screens.ProfileTools.more', 'More')} onPress={() => setMore(true)} /> : null}</Card>
    <Section title={$t('app.screens.ProfileTools.all', 'All sections')}><MeSectionCards module="social" navigation={navigation} skip={PLACED_ROUTES} /></Section>
  </Screen>;
}
