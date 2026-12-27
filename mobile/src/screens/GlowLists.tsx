// Glow gaps batch 1 (tab vibeloop7; server backend/app/glow_lists.py). Festival Flow, Foodie Streets, Most Saved / Discussed and
// look search. Each reads its own switch with === true; the state is the one the person picks here, never their position.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ScrollView } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { T, S, C } from '../theme/tokens';
import { date } from '../lib/locale';
import { Screen, Header, Card, Chip, Field, Btn, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { MoreRows } from '../components/ShowMore';
import { useSwitch } from '../lib/config';
import { IN_STATES } from '../lib/india';
import { Mo } from '../lib/motionKit';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { onLeave } from '../lib/accountScope';

type Drop = { id: string; text?: string; author?: { handle?: string; name?: string }; people?: number };

/** "1 person", "3 people": never "1 people". */
export const peopleLabel = (n: number) => n === 1 ? $t("app.screens.GlowLists.one_person", "1 person") : $t("app.screens.GlowLists.n_people", "{n} people").replace('{n}', String(n));

function DropRow({ p }: { p: Drop }) {
  const nav = useNavigation<any>();
  return <Pressable accessibilityRole="button" onPress={() => nav.navigate('PostDetail', { id: p.id })}>
    <Card style={{ marginBottom: S.sm }}>
      <Text style={T.body} numberOfLines={3}>{p.text || $t("app.screens.GlowLists.a_drop", "A Drop")}</Text>
      <Text style={T.small}>{p.author?.handle ?? ''}{typeof p.people === 'number' ? ` · ${peopleLabel(p.people)}` : ''}</Text>
    </Card></Pressable>;
}
function Drops({ items, empty }: { items: Drop[] | null; empty: string }) {
  if (!items) return null;
  if (!items.length) return <Text style={T.small}>{empty}</Text>;
  return <Mo motionKey="glow.r72_discover_search_typeahead_row_stagger" trigger={items.length}>{items.map(p => <DropRow key={p.id} p={p} />)}</Mo>;
}

function StatePicker({ value, onPick }: { value: string | null; onPick: (c: string) => void }) {
  return <View style={{ marginBottom: S.md }}>
    <ScrollView horizontal showsHorizontalScrollIndicator={false}>
      {IN_STATES.map(s => <Chip key={s.code} label={s.name} active={value === s.code} onPress={() => onPick(s.code)} />)}
    </ScrollView>
    {value ? null : <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.GlowLists.pick_a_state", "Pick a state to see its Drops.")}</Text>}
  </View>;
}

const Off = () => <Card><Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text></Card>;

const PICK = 'vl.glow.pickedState';      // the state the person last picked on these lists (this phone only; gone at sign-out)
onLeave(() => { AsyncStorage.removeItem(PICK).catch(() => {}); });

function useStateList(path: string, on: boolean) {
  const [st, setSt] = useState<string | null>(null); const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { AsyncStorage.getItem(PICK).then(v => { if (v) setSt(v); }).catch(() => {}); }, []);
  const pick = (c: string) => { setSt(c); AsyncStorage.setItem(PICK, c).catch(() => {}); };
  const [again, setAgain] = useState(0); const load = () => setAgain(n => n + 1);
  useEffect(() => { if (!on || !st) return; let live = true; setErr(null); setD(null);      // another state's list never stays under this one, and a late answer never replaces it
    call<any>('GET', `${path}${path.includes('?') ? '&' : '?'}state=${st}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(e?.message ?? 'Error'); }); return () => { live = false; }; }, [st, on, path, again]);
  return { st, setSt: pick, d, err, load };
}

export function FestivalFlow() {
  const on = useSwitch('festivalFlow'); const calOn = useSwitch('regionalCalendar'); const { st, setSt, d, err, load } = useStateList('/glow/festival', on);
  return <Screen><Header title={$t("app.screens.GlowLists.festival_flow", "Festival Flow")} sub={$t("app.screens.GlowLists.festival_sub", "Drops for the festival in the state you pick")} />
    {!on ? <Off /> : <>
      <StatePicker value={st} onPick={setSt} />
      {err || (st && !d) ? <LoadState loading={!err} err={err} onRetry={load} /> : d?.festival ? <Text style={[T.h3, { marginBottom: S.sm }]}>{d.festival.name}</Text> : d ? <Text style={T.small}>{$t("app.screens.GlowLists.no_festival", "No festival in this state right now.")}</Text> : null}
      {d?.festival ? <Drops items={d.items} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} /> : null}
      {calOn && st ? <ComingUp st={st} /> : null}
    </>}</Screen>;
}

/** L304 regional calendar (features.regionalCalendar, OFF): festivals coming up in the picked state, from the admin's schedule. */
function ComingUp({ st }: { st: string }) {
  const [rows, setRows] = useState<any[] | null>(null); const [no, setNo] = useState<string | null>(null), [again, setAgain] = useState(0);
  useEffect(() => { let live = true; setRows(null); setNo(null); call<any>('GET', `/glow/calendar?state=${st}`).then(r => { if (live) setRows(r.items ?? []); }).catch(e => { if (live) setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }); return () => { live = false; }; }, [st, again]);
  const day = (ms: number) => date(ms, { day: 'numeric', month: 'short' });   // India time (lib/locale)
  if (no) return <LoadState err={no} onRetry={() => setAgain(n => n + 1)} />;
  if (!rows) return null;
  return <View style={{ marginTop: S.lg }}>
    <Text accessibilityRole="header" style={[T.h3, { marginBottom: S.sm }]}>{$t("app.screens.GlowLists.coming_up", "Coming up")}</Text>
    {rows.length ? rows.map(r => <View key={r.key} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(8) }}>
      <Text style={T.body}>{r.name}</Text>
      <Text style={T.small}>{r.now ? $t("app.screens.GlowLists.on_now", "On now") : `${day(r.startAt)} – ${day(r.endAt)}`}</Text></View>)
      : <Text style={T.small}>{$t("app.screens.GlowLists.no_festivals_coming", "No festivals in the next 90 days.")}</Text>}
  </View>;
}

export function FoodieStreets() {
  const on = useSwitch('foodieStreets'); const { st, setSt, d, err, load } = useStateList('/glow/foodie', on);
  return <Screen><Header title={$t("app.screens.GlowLists.foodie_streets", "Foodie Streets")} sub={$t("app.screens.GlowLists.foodie_sub", "Food Drops people in the state you pick watched most this week")} />
    {!on ? <Off /> : <>
      <StatePicker value={st} onPick={setSt} />
      {err || (st && !d) ? <LoadState loading={!err} err={err} onRetry={load} /> : <Drops items={d ? d.items : null} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} />}
    </>}</Screen>;
}

export function MostLists() {
  const on = useSwitch('mostLists'); const [by, setBy] = useState<'saved' | 'discussed'>('saved'); const [d, setD] = useState<Drop[] | null>(null); const [err, setErr] = useState<string | null>(null), [again, setAgain] = useState(0);
  useEffect(() => { if (!on) return; let live = true; setD(null); setErr(null); call<any>('GET', `/glow/most?by=${by}`).then(r => { if (live) setD(r.items); }).catch(e => { if (live) setErr(e?.message ?? 'Error'); }); return () => { live = false; }; }, [by, on, again]);
  return <Screen><Header title={$t("app.screens.GlowLists.most_title", "Most saved and discussed")} sub={$t("app.screens.GlowLists.most_sub", "Counted in different people, last 7 days")} />
    {!on ? <Off /> : <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: S.md }}>
        <Chip label={$t("app.screens.GlowLists.most_saved", "Most saved")} active={by === 'saved'} onPress={() => setBy('saved')} />
        <Chip label={$t("app.screens.GlowLists.most_discussed", "Most discussed")} active={by === 'discussed'} onPress={() => setBy('discussed')} />
      </View>
      {d ? <Drops items={d} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} /> : <LoadState loading={!err} err={err} onRetry={() => setAgain(n => n + 1)} />}
    </>}</Screen>;
}

export function LookSearch() {
  const on = useSwitch('lookSearch'); const [emoji, setEmoji] = useState('');
  const [d, setD] = useState<{ path: string; r: any } | null>(null); const [err, setErr] = useState<string | null>(null);
  const go = () => { setErr(null); const path = `/glow/look?emoji=${encodeURIComponent(emoji.trim())}`; call<any>('GET', path).then(r => setD({ path, r })).catch(e => setErr(e?.message ?? 'Error')); };
  return <Screen><Header title={$t("app.screens.GlowLists.emoji_title", "Search by emoji")} sub={$t("app.screens.GlowLists.emoji_sub", "Find Drops that use an emoji")} />
    {!on ? <Off /> : <>
      <Field value={emoji} onChangeText={setEmoji} placeholder={$t("app.screens.GlowLists.an_emoji", "An emoji")} maxLength={8} />
      <Btn title={$t("app.screens.GlowLists.search", "Search")} disabled={!emoji.trim()} onPress={go} style={{ marginVertical: S.sm }} />
      {err ? <LoadState err={err} onRetry={go} /> : d ? <><Drops items={d.r.items} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} /><MoreRows path={d.path} first={d.r} by="cursor" row={(p: Drop) => <DropRow key={p.id} p={p} />} /></> : null}
    </>}</Screen>;
}

const DESI_LANGS: [string, string][] = [['', 'Any'], ['hi', 'Hindi'], ['ta', 'Tamil'], ['te', 'Telugu'], ['ml', 'Malayalam'], ['kn', 'Kannada'], ['bn', 'Bengali'], ['mr', 'Marathi'], ['gu', 'Gujarati'], ['pa', 'Punjabi'], ['en', 'English']];
/** L991: the state and the language the person picks. */
export function DesiVibes() {
  const on = useSwitch('desiVibes'); const [lang, setLang] = useState('');
  const { st, setSt, d, err, load } = useStateList(lang ? `/glow/desi?lang=${lang}` : '/glow/desi', on);
  return <Screen><Header title={$t("app.screens.GlowLists.desi_vibes", "Desi Vibes")} sub={$t("app.screens.GlowLists.desi_sub", "Drops from the state and language you pick")} />
    {!on ? <Off /> : <>
      <StatePicker value={st} onPick={setSt} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: S.md }}>{DESI_LANGS.map(([k, n]) => <Chip key={k || 'any'} label={n} active={lang === k} onPress={() => setLang(k)} />)}</ScrollView>
      {err || (st && !d) ? <LoadState loading={!err} err={err} onRetry={load} /> : <Drops items={d ? d.items : null} empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} />}
    </>}</Screen>;
}

/** NP 46 State League (features.stateLeague, OFF): this week's creators of the picked state, ranked by different people who viewed. */
export function StateLeague() {
  const on = useSwitch('stateLeague'); const nav = useNavigation<any>(); const { st, setSt, d, err, load } = useStateList('/glow/league', on);
  return <Screen><Header title={$t("app.screens.GlowLists.state_league", "State League")} sub={$t("app.screens.GlowLists.state_league_sub", "This week's creators in the state you pick")} />
    {!on ? <Off /> : <>
      <StatePicker value={st} onPick={setSt} />
      {err || (st && !d) ? <LoadState loading={!err} err={err} onRetry={load} /> : d && !d.items?.length ? <Text style={T.small}>{$t("app.screens.GlowLists.no_drops", "Nothing here yet.")}</Text> : null}
      {(d?.items ?? []).map((x: any) => <Pressable key={x.userId} accessibilityRole="button" onPress={() => nav.navigate('CreatorProfile', { id: x.userId })}>
        <Card style={{ marginBottom: S.sm, flexDirection: 'row', alignItems: 'center', gap: S.md }}>
          <Text style={[T.h3, { minWidth: 32 }]}>{x.rank}</Text>
          <View style={{ flex: 1 }}><Text style={T.body}>{x.name}</Text><Text style={T.small}>{peopleLabel(x.viewers)}</Text></View>
        </Card></Pressable>)}
      <SellerLeague st={st} />
    </>}</Screen>;
}

/** NP 52 seller league (features.sellerLeague, OFF): the state's open stores by orders delivered in 7 days, under the creators. */
function SellerLeague({ st }: { st: string | null }) {
  const on = useSwitch('sellerLeague'); const nav = useNavigation<any>(); const [d, setD] = useState<any>(null);
  useEffect(() => { if (!on || !st) return; call<any>('GET', `/glow/league/sellers?state=${st}`).then(setD).catch(() => setD(null)); }, [on, st]);
  if (!on || !d?.items?.length) return null;
  return <View style={{ marginTop: S.lg }}><Text style={[T.h3, { marginBottom: S.sm }]}>{$t("app.screens.GlowLists.top_sellers_this_week", "Top sellers this week")}</Text>
    {d.items.map((x: any) => <Pressable key={x.storeId} accessibilityRole="button" onPress={() => nav.navigate('ShopStorePage', { id: x.storeId })}>
      <Card style={{ marginBottom: S.sm, flexDirection: 'row', alignItems: 'center', gap: S.md }}><Text style={[T.h3, { minWidth: 32 }]}>{x.rank}</Text>
        <View style={{ flex: 1 }}><Text style={T.body}>{x.name}</Text><Text style={T.small}>{x.town ? `${x.town} · ` : ''}{$t("app.screens.GlowLists.delivered_n", "{n} orders delivered").replace('{n}', String(x.delivered))}</Text></View></Card></Pressable>)}</View>;
}

/** NP 36 Creator Map (features.creatorMap, OFF): how many creators each state had this week. Counts only, no names. */
export function CreatorMap() {
  const on = useSwitch('creatorMap'); const nav = useNavigation<any>(); const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const read = () => { if (!on) return; setErr(null); call<any>('GET', '/glow/creator-map').then(setD).catch(e => setErr(e?.message ?? 'Error')); };
  useEffect(read, [on]);
  const rows: any[] = [...(d?.states ?? [])].sort((a, b) => b.creators - a.creators); const top = rows[0]?.creators || 1;
  return <Screen><Header title={$t("app.screens.GlowLists.creator_map", "Creator Map")} sub={$t("app.screens.GlowLists.creator_map_sub", "Creators in each state this week")} />
    {!on ? <Off /> : !d ? <LoadState loading={!err} err={err} onRetry={read} /> : !rows.length ? <Text style={T.small}>{$t("app.screens.GlowLists.no_drops", "Nothing here yet.")}</Text> :
      rows.map(r => <Pressable key={r.state} accessibilityRole="button" onPress={() => { AsyncStorage.setItem(PICK, r.state).catch(() => {}); nav.navigate('StateLeague'); }}>
        <View style={{ paddingVertical: vsp(8), minHeight: 44 }}>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={T.body}>{r.name}</Text><Text style={T.small}>{r.creators}</Text></View>
          <View style={{ height: 6, borderRadius: 3, marginTop: S.xs, width: `${Math.max(4, Math.round(r.creators / top * 100))}%`, backgroundColor: C.violet }} />
        </View></Pressable>)}
  </Screen>;
}
