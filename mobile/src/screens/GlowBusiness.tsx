// R169 §4/5.2/7 Glow Business (server: backend/app/glow_business.py): the business's own 20 Glow settings, its community, and the plan tiers.
// Glow only: the Hush Business settings are separate and never change with these.
import { PrintBand } from '../components/MoneyTop';
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card, Header, LoadState, Row, Screen, Section, Tag, ToggleRow, useToast } from '../components/UI';
import { call } from '../lib/api';
import { rupees } from '../lib/earnTools';

type Setting = { key: string; label: string; on: boolean };
type Tier = { tier: string; name: string; includes: string; plan: { id: string; price: { amount: number } | null } | null };
type Town = { id: string; name: string; myRole?: string };

export function GlowBusiness() {
  const { toast, show } = useToast(); const [st, setSt] = useState<Setting[] | null>(null); const [no, setNo] = useState<string | null>(null);
  const [tiers, setTiers] = useState<Tier[] | null>(null); const [towns, setTowns] = useState<Town[] | null>(null); const [noTowns, setNoTowns] = useState<string | null>(null); const [community, setCommunity] = useState<string | null>(null);
  const load = useCallback(() => { setNo(null); setNoTowns(null);
    call<{ settings: Setting[]; community: string | null }>('GET', '/business/glow-settings').then(r => { setSt(r.settings); setCommunity(r.community ?? null); }).catch(e => setNo(e?.message ?? $t('app.common.not_available', 'Not available')));
    call<{ tiers: Tier[] }>('GET', '/business/plan-tiers').then(r => setTiers(r.tiers)).catch(() => setTiers([]));
    call<Town[]>('GET', '/towns').then(xs => setTowns(xs.filter(t => t.myRole === 'owner'))).catch(e => setNoTowns(e?.message ?? $t('app.common.not_available', 'Not available')));
  }, []); useEffect(load, [load]);
  const flip = async (k: string, on: boolean) => { try { setSt((await call<{ settings: Setting[] }>('PUT', '/business/glow-settings', { [k]: on })).settings); } catch (e: any) { show(e?.message ?? $t('app.common.not_saved', 'Not saved'), 'err'); } };
  const pick = async (id: string | null) => { try { await call('PUT', '/business/community', { townId: id }); setCommunity(id); show(id ? $t('app.screens.GlowBusiness.community_shown', 'Shown on your page') : $t('app.screens.GlowBusiness.community_removed', 'Removed from your page')); } catch (e: any) { show(e?.message ?? $t('app.common.not_saved', 'Not saved'), 'err'); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.GlowBusiness.title', 'Glow Business')} sub={$t('app.screens.GlowBusiness.sub', 'Your public business on Glow. Hush Business is set separately.')} />
    {!st ? <LoadState loading={!no} err={no} onRetry={load} /> : <>
      <Section title={$t('app.screens.GlowBusiness.settings', 'Settings')}><Card>{st.map(s => <ToggleRow key={s.key} label={$t(`app.screens.GlowBusiness.s_${s.key}`, s.label)} value={s.on} onChange={v => flip(s.key, v)} />)}</Card></Section>
      <Section title={$t('app.screens.GlowBusiness.community', 'Community')}><Card>
        <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.screens.GlowBusiness.community_hint', 'Show one open Town you run on your business page.')}</Text>
        {noTowns || !towns ? <LoadState loading={!noTowns} err={noTowns} onRetry={load} /> : towns.length ? towns.map(t => <Row key={t.id} icon="users" title={t.name} right={community === t.id ? <Tag label={$t('app.screens.GlowBusiness.shown', 'Shown')} /> : undefined} onPress={() => pick(community === t.id ? null : t.id)} />)
          : <Text style={T.small}>{$t('app.screens.GlowBusiness.no_towns', 'You don’t run a Town yet.')}</Text>}</Card></Section>
    </>}
    {tiers && tiers.length ? <Section title={$t('app.screens.GlowBusiness.plans', 'Business plans')}>{tiers.map(t => <Card key={t.tier} style={{ marginBottom: S.sm }}><PrintBand who={t.name} />
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}><Text style={T.h3}>{t.name}</Text><Tag label={t.plan ? (t.plan.price ? rupees(t.plan.price.amount) : $t('app.screens.GlowBusiness.free', 'Free')) : $t('app.screens.GlowBusiness.not_offered', 'Not offered yet')} /></View>
      <Text style={T.small}>{t.includes}</Text></Card>)}</Section> : null}
  </Screen>{toast}</View>;
}
