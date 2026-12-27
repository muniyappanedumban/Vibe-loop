// VibeMap by name (owner 15 Dec 2026; server switches travelStreets, travelForYou, travelAsk, all OFF).
// PlaceFind: streets, shops, areas and villages while typing, each said in words. PlacesForYou: places with their reason, asked once; off and cleared by the person.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field } from './UI';
import { PressRow } from './PlaceRow';
import { call } from '../lib/api';
import { At } from '../lib/cityMap';
import { Side } from '../lib/travel';
import { FindTab, ForYou, Found, TABS, askUrl, inTab, isAsk, searchUrl } from '../lib/placeFind';

const K = 'app.components.PlaceFind.';
export function PlaceFind({ side, at, ask, onPick, onErr }: { side: Side; at: At | null; ask: boolean; onPick: (f: Found) => void; onErr: (m: string) => void }) {
  const [q, setQ] = useState(''); const [rows, setRows] = useState<Found[] | null>(null); const [tab, setTab] = useState<FindTab>('all'); const [say, setSay] = useState(''); const [busy, setBusy] = useState(false); const n = useRef(0);
  const names: Record<FindTab, string> = { all: $t(K + 'all', "All"), street: $t(K + 'streets', "Streets"), place: $t(K + 'places', "Places"), area: $t(K + 'areas', "Areas") };
  const t = q.trim(); const asks = ask && isAsk(t);
  useEffect(() => { const me = ++n.current; setSay(''); if (t.length < 2 || asks) { setRows(null); return; }
    const id = setTimeout(() => call<{ found: Found[] }>('GET', searchUrl(side, t, at)).then(r => { if (me === n.current) setRows(r.found); }).catch(e => { if (me === n.current) onErr(e?.message ?? 'Not found'); }), 300);
    return () => clearTimeout(id); }, [t, asks]);
  const doAsk = () => { if (busy || t.length < 3) return; const me = ++n.current; setBusy(true);
    call<{ say: string; places: Found[] }>('GET', askUrl(side, t, at)).then(r => { if (me === n.current) { setSay(r.say); setRows(r.places); setTab('all'); } }).catch(e => onErr(e?.message ?? 'Not found')).finally(() => setBusy(false)); };
  const pick = (f: Found) => { n.current++; setQ(''); setRows(null); setSay(''); onPick(f); };
  const shown = (rows ?? []).filter(f => inTab(f, tab)); const kinds = TABS.filter(x => x === 'all' || (rows ?? []).some(f => inTab(f, x)));
  return <View style={{ marginBottom: S.sm }}>
    <Field placeholder={$t(K + 'find', "Street, shop, area, village or PIN code")} value={q} onChangeText={setQ} onSubmitEditing={asks ? doAsk : undefined} returnKeyType="search" autoCorrect={false} />
    {asks && !rows ? <Btn small kind="ink" icon="search" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={busy ? '…' : $t(K + 'ask', "Find these places")} disabled={busy} onPress={doAsk} /> : null}
    {say ? <Text style={[T.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{say}</Text> : null}
    {rows && kinds.length > 2 ? <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingVertical: vsp(6) }}>{kinds.map(x => <Chip key={x} label={names[x]} active={tab === x} onPress={() => setTab(x)} />)}</ScrollView> : null}
    {shown.length ? <Card style={{ paddingVertical: vsp(4), marginTop: 6 }}>{shown.map(f => <PressRow key={f.id} f={f} q={say ? '' : t} onPress={() => pick(f)} />)}</Card>
      : rows && !say ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'none', "Not in the open map yet. Try a shorter name, or the PIN code.")}</Text> : null}
  </View>;
}

export function PlacesForYou({ side, at, onPick, onErr }: { side: Side; at: At | null; onPick: (f: Found) => void; onErr: (m: string) => void }) {
  const [s, setS] = useState<ForYou | null>(null); const [busy, setBusy] = useState(false);
  const here = at ? `&lat=${at.lat.toFixed(2)}&lng=${at.lng.toFixed(2)}` : '';      // about a kilometre: enough for places near the middle of the map
  const load = () => call<ForYou>('GET', `/travel/foryou?side=${side}${here}`).then(setS);
  useEffect(() => { let live = true; const id = setTimeout(() => call<ForYou>('GET', `/travel/foryou?side=${side}${here}`).then(r => { if (live) setS(r); }).catch(() => {}), 600); return () => { live = false; clearTimeout(id); }; }, [side, here]);
  const act = (p: Promise<unknown>) => { if (busy) return; setBusy(true); p.then(load).catch(e => onErr(e?.message ?? 'Not saved')).finally(() => setBusy(false)); };
  const set = (on: boolean) => act(call('PUT', `/travel/foryou?side=${side}`, { on }));
  if (!s) return null;
  return <View style={{ marginTop: S.md }}>
    <Text style={[T.h3, { marginBottom: 6 }]}>{$t(K + 'you', "Places for you")}</Text>
    {s.ask ? <Card><Text style={T.small}>{$t(K + 'you_ask', "LoopVib can pick places from what you like, save and follow in Glow. Your Hush chats are never read.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small disabled={busy} title={$t(K + 'yes', "Yes, pick for me")} onPress={() => set(true)} /><Btn small kind="ghost" disabled={busy} title={$t(K + 'no', "No")} onPress={() => set(false)} /></View></Card> : null}
    {s.recent.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 6 }}>{s.recent.map(f => <Chip key={f.id} icon="clock" label={f.name} onPress={() => onPick(f)} />)}</View> : null}
    {s.places.length ? <Card style={{ paddingVertical: vsp(4), marginTop: 6 }}>{s.places.map(f => <PressRow key={f.id} f={f} q="" onPress={() => onPick(f)} />)}</Card>
      : at && !s.ask ? <Text style={T.small}>{$t(K + 'you_none', "No places to suggest here yet.")}</Text> : null}
    {!s.ask ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
      <Btn small kind="ghost" disabled={busy} title={s.on ? $t(K + 'stop', "Stop picking for me") : $t(K + 'start', "Pick for me")} onPress={() => set(!s.on)} />
      {s.on ? <Btn small kind="ghost" icon="trash" disabled={busy} title={$t(K + 'clear', "Clear")} onPress={() => act(call('DELETE', '/travel/foryou'))} /> : null}</View> : null}
  </View>;
}

/** The address of a place in words: floor, road, area, town, and a known place close by. */
export function PlaceWords({ id, side }: { id: string; side: Side }) {
  const [w, setW] = useState<{ line: string; close: string[] } | null>(null);
  useEffect(() => { let live = true; setW(null); call<{ line: string; close: string[] }>('GET', `/travel/words?side=${side}&id=${encodeURIComponent(id)}`).then(r => { if (live) setW(r); }).catch(() => {}); return () => { live = false; }; }, [id]);
  if (!w || !(w.line || w.close.length)) return null;
  return <View style={{ marginTop: 4 }}>{w.line ? <Text style={[T.small, { color: C.ink }]}>{w.line}</Text> : null}{w.close.map(x => <Text key={x} style={[T.small, { color: C.inkSoft }]}>{x}</Text>)}</View>;
}
