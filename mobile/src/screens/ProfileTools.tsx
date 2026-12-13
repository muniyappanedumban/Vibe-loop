// Simple mode: everything that used to sit on Home and Profile besides stories, posts, Edit and Share. Nothing is removed: the same
// screens, behind the same switches, in one place. Profile > Tools opens it.
import React from 'react';
import { t as $t, useConfig, useSwitch, useFeature } from '../lib/config';
import { Screen, Header, Card, Row, Section } from '../components/UI';
import { useMoney } from './Money2';
import { useAdsEntry } from '../ads/section';
import { online } from '../lib/api';
import { MeSectionCards } from './MeSections';
import type { IconName } from '../components/Icon';

export function ProfileTools({ navigation }: any) {
  const moneyOn = useMoney(), adsOn = useMoney('ads'), ads = useAdsEntry(); const f = useConfig(s => s.cfg.features) as any;
  const personas = useFeature('personas'), reel = useFeature('lifeReel'), learnA = useSwitch('learnRoute'), learnB = useSwitch('learnRouteMobile');
  const spark = useConfig(c => (c.cfg as any).addons?.glow?.dailySpark) !== false; const on = online();
  const rows: [boolean, string, IconName, string, any?][] = [
    [on && ads.show, $t('app.screens.ProfileTools.ads', 'Ads Manager'), 'chart', ads.route],
    [on && adsOn, $t('app.screens.ProfileTools.promote', 'Promote my profile'), 'bolt', 'BusinessCampaignNew', { kind: 'profile_promotion' }],
    [moneyOn && !!f.store, $t('app.screens.ProfileTools.shop', 'My shop'), 'shop', 'Stash'],
    [on, $t('app.screens.ProfileTools.numbers', 'My numbers'), 'chart', 'CreatorInsights'],
    [on, $t('app.screens.ProfileTools.highlights', 'Saved stories'), 'star', 'Highlights'],
    [on && personas, $t('app.screens.ProfileTools.personas', 'Personas'), 'users', 'Personas'],
    [on && reel, $t('app.screens.ProfileTools.year', 'My year'), 'spark', 'LifeReel'],
    [on && learnA && learnB, $t('app.screens.ProfileTools.learn', 'Learn'), 'book', 'LearnRouteHome'],
    [on && spark, $t('app.screens.ProfileTools.question', 'Question of the day'), 'spark', 'DailySpark'],
    [true, $t('app.screens.ProfileTools.code', 'My code'), 'link', 'MyCode'],
    [true, $t('app.screens.ProfileTools.extras', 'More in Glow'), 'layers', 'GlowExtras'],
  ];
  return <Screen><Header title={$t('app.screens.ProfileTools.title', 'Tools')} sub={$t('app.screens.ProfileTools.sub', 'Business, creating and extras')} />
    <Card style={{ paddingVertical: 4 }}>{rows.filter(r => r[0]).map(([, title, icon, to, params]) => <Row key={to} icon={icon} title={title} onPress={() => navigation.navigate(to, params)} />)}</Card>
    <Section title={$t('app.screens.ProfileTools.all', 'All sections')}><MeSectionCards module="social" navigation={navigation} /></Section>
  </Screen>;
}
