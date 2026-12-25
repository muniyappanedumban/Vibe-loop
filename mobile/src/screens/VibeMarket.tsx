// R167-18 VibeMarket: paid sessions, services and store items people offer, in one list (server: backend/app/vibe_market.py).
// Each card opens its own page, which books or pays there. features.vibeMarket, and a person's own off on this screen.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Screen, Tag, useToast, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { rupees } from '../lib/earnTools';

type Kind = 'session' | 'service' | 'item';
type Offer = { kind: Kind; id: string; title: string; price: number; minutes?: number; at?: number; by: { id: string; handle: string; name: string }; open: { screen: string; params: any } };
const KINDS: { key: Kind | null; label: string }[] = [{ key: null, label: 'All' }, { key: 'session', label: 'Sessions' }, { key: 'service', label: 'Services' }, { key: 'item', label: 'Items' }];

export function VibeMarket({ navigation }: any) {
  const { toast, show } = useToast(); const [kind, setKind] = useState<Kind | null>(null); const [q, setQ] = useState(''); const [rows, setRows] = useState<Offer[] | null>(null); const [no, setNo] = useState<string | null>(null);
  const load = () => { const p = new URLSearchParams(); if (kind) p.set('kind', kind); if (q.trim()) p.set('q', q.trim());
    call<{ items: Offer[] }>('GET', `/market?${p.toString()}`).then(r => { setRows(r.items); setNo(null); }).catch(e => { setRows([]); setNo(e?.message ?? 'Not available'); }); };
  useEffect(() => { load(); }, [kind]);
  const off = async () => { try { await call('PUT', '/me/extensions/vibeMarket', { on: false }); show($t('app.screens.VibeMarket.off_for_you', 'VibeMarket is off for you. Turn it on again in Settings')); navigation.goBack(); } catch (e: any) { show(e?.message ?? 'Not changed', 'err'); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.VibeMarket.title', 'VibeMarket')} sub={$t('app.screens.VibeMarket.sub', 'Sessions, services and things people offer')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.sm }}>{KINDS.map(k => <Chip key={k.label} label={$t(`app.screens.VibeMarket.k_${k.key ?? 'all'}`, k.label)} active={kind === k.key} onPress={() => setKind(k.key)} />)}</View>
    <Field label={$t('app.screens.VibeMarket.search', 'Search')} value={q} maxLength={60} onChangeText={setQ} onSubmitEditing={load} returnKeyType="search" />
    {no ? <Text style={T.small}>{no}</Text> : !rows ? <Text style={T.small}>{$t('app.screens.VibeMarket.loading', 'Loading…')}</Text>
      : !rows.length ? <LoadState empty={$t('app.screens.VibeMarket.empty', 'Nothing here yet.')} />
      : rows.map(x => <Card key={`${x.kind}:${x.id}`} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate(x.open.screen, x.open.params)}>
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}><Text style={[T.h3, { flex: 1 }]} numberOfLines={2}>{x.title}</Text><Tag label={$t(`app.screens.VibeMarket.k_${x.kind}`, x.kind)} /></View>
        <Text style={T.small}>{x.by.name} · {x.price ? rupees(x.price) : $t('app.screens.VibeMarket.free', 'Free')}{x.minutes ? ` · ${x.minutes} min` : ''}{x.at ? ` · ${new Date(x.at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}` : ''}</Text></Card>)}
    <Btn small kind="ghost" title={$t('app.screens.VibeMarket.turn_off', 'Turn VibeMarket off for me')} onPress={off} style={{ marginTop: S.md, alignSelf: 'flex-start' }} />
  </Screen>{toast}</View>;
}
