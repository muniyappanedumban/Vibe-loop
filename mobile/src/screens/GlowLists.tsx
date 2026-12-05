// Glow gaps batch 1 (tab vibeloop7; server backend/app/glow_lists.py). Festival Flow, Foodie Streets, Most Saved / Discussed and
// look search. Each reads its own switch with === true; the state is the one the person picks here, never their position.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ScrollView } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { T, S } from '../theme/tokens';
import { Screen, Header, Card, Chip, Field, Btn } from '../components/UI';
import { call } from '../lib/api';
import { useSwitch } from '../lib/config';
import { IN_STATES } from '../lib/india';
import { Mo } from '../lib/motionKit';

type Drop = { id: string; text?: string; author?: { handle?: string; name?: string }; people?: number };

/** "1 person", "3 people": never "1 people". */
export const peopleLabel = (n: number) => n === 1 ? $t("app.screens.GlowLists.one_person", "1 person") : $t("app.screens.GlowLists.n_people", "{n} people").replace('{n}', String(n));

function Drops({ items, empty }: { items: Drop[] | null; empty: string }) {
  const nav = useNavigation<any>();
  if (!items) return null;
  if (!items.length) return <Text style={T.small}>{empty}</Text>;
  return <Mo motionKey="glow.r72_discover_search_typeahead_row_stagger" trigger={items.length}>{items.map(p => <Pressable key={p.id} accessibilityRole="button" onPress={() => nav.navigate('PostDetail', { id: p.id })}>
    <Card style={{ marginBottom: S.sm }}>
      <Text style={T.body} numberOfLines={3}>{p.text || $t("app.screens.GlowLists.a_drop", "A Drop")}</Text>
      <Text style={T.small}>{p.author?.handle ?? ''}{typeof p.people === 'number' ? ` · ${peopleLabel(p.people)}` : ''}</Text>
    </Card></Pressable>)}</Mo>;
}

function StatePicker({ value, onPick }: { value: string | null; onPick: (c: string) => void }) {
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: S.md }}>
    {IN_STATES.map(s => <Chip key={s.code} label={s.name} active={value === s.code} onPress={() => onPick(s.code)} />)}
  </ScrollView>;
}

const Off = () => <Card><Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text></Card>;

function useStateList(path: string, on: boolean) {
  const [st, setSt] = useState<string | null>(null); const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (!on) return; setErr(null); call<any>('GET', st ? `${path}?state=${st}` : path).then(r => { setD(r); if (!st && r.state) setSt(r.state); }).catch(e => setErr(e?.message ?? 'Error')); }, [st, on, path]);
  return { st, setSt, d, err };
}

export function FestivalFlow() {
  const on = useSwitch('festivalFlow'); const { st, setSt, d, err } = useStateList('/glow/festival', on);
  return <Screen><Header title={$t("app.screens.GlowLists.festival_flow", "Festival Flow")} sub={$t("app.screens.GlowLists.festival_sub", "Drops for the festival in the state you pick")} />
    {!on ? <Off /> : <>
      <StatePicker value={st} onPick={setSt} />
      {err ? <Text style={T.small}>{err}</Text> : d?.festival ? <Text style={[T.h3, { marginBottom: S.sm }]}>{d.festival.name}</Text> : d ? <Text style={T.small}>{$t("app.screens.GlowLists.no_festival", "No festival in this state right now.")}</Text> : null}
      {d?.festival ? <Drops items={d.items} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} /> : null}
    </>}</Screen>;
}

export function FoodieStreets() {
  const on = useSwitch('foodieStreets'); const { st, setSt, d, err } = useStateList('/glow/foodie', on);
  return <Screen><Header title={$t("app.screens.GlowLists.foodie_streets", "Foodie Streets")} sub={$t("app.screens.GlowLists.foodie_sub", "Food Drops people in the state you pick watched most this week")} />
    {!on ? <Off /> : <>
      <StatePicker value={st} onPick={setSt} />
      {err ? <Text style={T.small}>{err}</Text> : <Drops items={d ? d.items : null} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} />}
    </>}</Screen>;
}

export function MostLists() {
  const on = useSwitch('mostLists'); const [by, setBy] = useState<'saved' | 'discussed'>('saved'); const [d, setD] = useState<Drop[] | null>(null);
  useEffect(() => { if (on) call<any>('GET', `/glow/most?by=${by}`).then(r => setD(r.items)).catch(() => setD([])); }, [by, on]);
  return <Screen><Header title={$t("app.screens.GlowLists.most_title", "Most saved and discussed")} sub={$t("app.screens.GlowLists.most_sub", "Counted in different people, last 7 days")} />
    {!on ? <Off /> : <>
      <View style={{ flexDirection: 'row', marginBottom: S.md }}>
        <Chip label={$t("app.screens.GlowLists.most_saved", "Most saved")} active={by === 'saved'} onPress={() => setBy('saved')} />
        <Chip label={$t("app.screens.GlowLists.most_discussed", "Most discussed")} active={by === 'discussed'} onPress={() => setBy('discussed')} />
      </View>
      <Drops items={d} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} />
    </>}</Screen>;
}

const HUES: [string, number][] = [['Red', 0], ['Orange', 30], ['Yellow', 55], ['Green', 120], ['Teal', 175], ['Blue', 215], ['Purple', 275], ['Pink', 325]];
const LOOK_MOODS = ['Happy', 'Calm', 'Excited', 'Chill', 'Inspired', 'Nostalgic'];

export function LookSearch() {
  const on = useSwitch('lookSearch'); const [hue, setHue] = useState<number | null>(null); const [mood, setMood] = useState<string | null>(null); const [emoji, setEmoji] = useState('');
  const [d, setD] = useState<Drop[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const go = () => { const q = [hue !== null ? `hue=${hue}` : '', mood ? `mood=${encodeURIComponent(mood)}` : '', emoji.trim() ? `emoji=${encodeURIComponent(emoji.trim())}` : ''].filter(Boolean).join('&'); setErr(null); call<any>('GET', `/glow/look?${q}`).then(r => setD(r.items)).catch(e => setErr(e?.message ?? 'Error')); };
  return <Screen><Header title={$t("app.screens.GlowLists.look_title", "Search by colour or mood")} sub={$t("app.screens.GlowLists.look_sub", "Find Drops by their colour, mood or an emoji")} />
    {!on ? <Off /> : <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: S.sm }}>{HUES.map(([n, h]) => <Chip key={n} label={n} active={hue === h} onPress={() => setHue(hue === h ? null : h)} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: S.sm }}>{LOOK_MOODS.map(m => <Chip key={m} label={m} active={mood === m} onPress={() => setMood(mood === m ? null : m)} />)}</View>
      <Field value={emoji} onChangeText={setEmoji} placeholder={$t("app.screens.GlowLists.an_emoji", "An emoji")} maxLength={8} />
      <Btn title={$t("app.screens.GlowLists.search", "Search")} disabled={hue === null && !mood && !emoji.trim()} onPress={go} style={{ marginVertical: S.sm }} />
      {err ? <Text style={T.small}>{err}</Text> : <Drops items={d} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} />}
    </>}</Screen>;
}
