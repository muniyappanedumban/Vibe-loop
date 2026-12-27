// Find a caterer or an event planner: where, when, how many, veg or not, cuisine, diet, style, budget; a list or the VibeMap.
import React, { useEffect, useRef, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Screen, Segmented } from '../components/UI';
import { Card } from '../components/CompactCard';
import { PlacesMap } from '../components/PlacesMap';
import { t as $t } from '../lib/config';
import { inr } from '../lib/locale';
import { whereIAm } from '../lift/where';
import { useLoad, wrap } from '../screens/shop/bits';
import { api, K, ProviderCard, useCateringOn, useRun } from './kit';
import { providersQuery, type Card as PCard, type Kind, type Veg } from './rules';

type Sort = 'near' | 'price' | 'stars';
export function CateringFind({ navigation, route }: any) {
  const on = useCateringOn(); const { toast, show, busy, run } = useRun();
  const p = route?.params ?? {}; const kind: Kind = p.kind === 'event_plan' ? 'event_plan' : 'catering';
  const first = useLoad(() => api.start(), [on]); const st = first.d;
  const [q, setQ] = useState(''); const [pin, setPin] = useState(''); const [at, setAt] = useState<{ lat: number; lng: number } | null>(null);
  const [event, setEvent] = useState<string>(p.event ?? ''); const [cuisine, setCuisine] = useState<string>(p.cuisine ?? ''); const [diet, setDiet] = useState(''); const [style, setStyle] = useState('');
  const [guests, setGuests] = useState(''); const [veg, setVeg] = useState<Veg | ''>(''); const [day, setDay] = useState(''); const [sort, setSort] = useState<Sort>('near'); const [asMap, setAsMap] = useState(false);
  const [rows, setRows] = useState<PCard[] | null>(null); const [lost, setLost] = useState<string | null>(null); const n = useRef(0); const [again, setAgain] = useState(0); const bg = (st as any)?.map?.url ? (st as any).map as { url: string; credit?: string } : null;
  const ready = /^\d{6}$/.test(pin) || !!at || !!p.saved;
  useEffect(() => { if (!on || !ready) return; const me = ++n.current; setRows(null); setLost(null);
    api.providers(providersQuery({ q, pin, lat: at?.lat, lng: at?.lng, event, cuisine, diet, style, guests: Number(guests) || 0, veg: veg || undefined, day, sort, kind }))
      .then(r => { if (me === n.current) setRows(p.saved && st ? r.rows.filter(x => st.saved.includes(x.id)) : r.rows); }).catch(x => { if (me === n.current) setLost(x?.message ?? ''); });
    return () => { n.current++; }; }, [on, ready, q, pin, at, event, cuisine, diet, style, guests, veg, day, sort, kind, again]);   // eslint-disable-line react-hooks/exhaustive-deps
  const title = kind === 'event_plan' ? $t(K + 'find_planners', 'Event planners') : $t(K + 'find_caterers', 'Caterers');
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!st) return <Screen><Header title={title} />{first.state}</Screen>;
  const pins = (rows ?? []).filter(r => (r as any).lat != null && (r as any).lng != null).map(r => ({ id: r.id, name: r.name, kind: 'shop', lat: (r as any).lat as number, lng: (r as any).lng as number }));
  return <View style={{ flex: 1 }}><Screen onRefresh={first.load}><Header title={title} sub={$t(K + 'find_sub', 'Only providers who serve your area and your date')} />
    <Card><Field label={$t(K + 'pin', 'PIN code of the venue')} value={at ? '' : pin} placeholder={at ? $t(K + 'here', 'Where I am now') : undefined} keyboardType="number-pad" maxLength={6} onChangeText={v => { setPin(v.replace(/\D/g, '')); setAt(null); }} />
      <Btn small kind="ghost" icon="pin" title={$t(K + 'near', 'Use where I am')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={() => run(async () => { const w = await whereIAm(m => show(m, 'err')); if (w) setAt({ lat: w.lat, lng: w.lng }); })} />
      <Field label={$t(K + 'search', 'Name or dish')} value={q} onChangeText={setQ} />
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Field label={$t(K + 'guests', 'Guests')} value={guests} keyboardType="number-pad" onChangeText={v => setGuests(v.replace(/\D/g, ''))} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'day', 'Day (YYYY-MM-DD)')} value={day} onChangeText={setDay} /></View></View>
      <View style={[wrap, { marginTop: S.sm }]}>{(['', 'veg', 'nonveg', 'mixed'] as const).map(v => <Chip key={v} label={v === '' ? $t(K + 'any_food', 'Any food') : v === 'veg' ? $t(K + 'veg', 'Veg') : v === 'nonveg' ? $t(K + 'nonveg', 'Non-veg') : $t(K + 'mixed', 'Veg and non-veg')} active={veg === v} onPress={() => setVeg(v)} />)}</View>
    </Card>
    {st.events.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}><Chip label={$t(K + 'any_event', 'Any event')} active={!event} onPress={() => setEvent('')} />{st.events.map(x => <Chip key={x.id} label={x.name} active={event === x.id} onPress={() => setEvent(x.id)} />)}</ScrollView> : null}
    {kind === 'catering' && st.cuisines.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}><Chip label={$t(K + 'any_cuisine', 'Any cuisine')} active={!cuisine} onPress={() => setCuisine('')} />{st.cuisines.map(x => <Chip key={x} label={x} active={cuisine === x} onPress={() => setCuisine(x)} />)}</ScrollView> : null}
    {kind === 'catering' && st.diets.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{st.diets.map(x => <Chip key={x.id} label={x.name} active={diet === x.id} onPress={() => setDiet(diet === x.id ? '' : x.id)} />)}</ScrollView> : null}
    {st.styles.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{st.styles.map(x => <Chip key={x.id} label={x.name} active={style === x.id} onPress={() => setStyle(style === x.id ? '' : x.id)} />)}</ScrollView> : null}
    <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center', marginTop: S.sm }}>
      <View style={{ flex: 1 }}><Segmented value={sort} onChange={setSort} options={[{ key: 'near', label: $t(K + 'sort_near', 'Nearest') }, { key: 'price', label: $t(K + 'sort_price', 'Price') }, { key: 'stars', label: $t(K + 'sort_stars', 'Stars') }]} /></View>
      {pins.length && bg ? <Btn small kind="ghost" icon={asMap ? 'layers' : 'pin'} title={asMap ? $t(K + 'as_list', 'List') : $t(K + 'as_map', 'Map')} onPress={() => setAsMap(!asMap)} /> : null}</View>
    {!ready ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'need_place', 'Type the PIN code of the venue, or use where you are.')}</Text>
      : !rows ? <LoadState loading={!lost} err={lost} onRetry={() => setAgain(a => a + 1)} />
      : !rows.length ? <LoadState empty={$t(K + 'none_found', 'Nobody serves this area and date yet. Try another day or a wider search.')} />
      : asMap && at ? <PlacesMap at={at} km={25} places={pins} bg={bg} onOpen={x => navigation.navigate('CateringProvider', { id: x.id, kind })} />
      : rows.map(r => <ProviderCard key={r.id} p={r} onPress={() => navigation.navigate('CateringProvider', { id: r.id, kind: r.kind ?? kind })} right={r.perGuestFrom != null ? <Text style={T.small}>{inr(r.perGuestFrom)}</Text> : undefined} />)}
  </Screen>{toast}</View>;
}
