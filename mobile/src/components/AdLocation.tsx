// Owner 28 Nov: the same location picker as the Ads Manager website — one search box for states, PIN codes and places,
// one or several, include / exclude chips, and a radius around a place in km or miles. Everything optional.
// Output is the same targeting the website sends: zone {states, pins, excludeStates, excludePins} and radius {lat,lng,km,label}.
import React, { useState } from 'react';
import { View, Text, TextInput, Pressable } from 'react-native';
import { C, T } from '../theme/tokens';
import { Chip } from './UI';
import { call } from '../lib/api';
import { IN_STATES } from '../lib/india';

export type AdWhere = { states: string[]; pins: string[]; excludeStates: string[]; excludePins: string[]; radius: { lat: number; lng: number; km: number; label: string } | null };
export const emptyWhere = (): AdWhere => ({ states: [], pins: [], excludeStates: [], excludePins: [], radius: null });
export const whereToTargeting = (w: AdWhere) => ({
  ...(w.states.length || w.pins.length || w.excludeStates.length || w.excludePins.length ? { zone: { states: w.states, pins: w.pins, excludeStates: w.excludeStates, excludePins: w.excludePins, strict: false } } : {}),
  ...(w.radius ? { radius: w.radius } : {}),
});
const KM = [2, 5, 10, 25, 50, 100];

export function AdLocation({ w, set }: { w: AdWhere; set: (w: AdWhere) => void }) {
  const [q, setQ] = useState(''); const [multi, setMulti] = useState(true); const [unit, setUnit] = useState<'km' | 'mi'>('km');
  const [pin, setPin] = useState<any>(null); const [places, setPlaces] = useState<any[]>([]);
  const search = (v: string) => {
    setQ(v); setPin(null); setPlaces([]);
    if (/^[1-9]\d{5}$/.test(v)) call<any>('GET', `/geo/pin/${v}`).then(setPin).catch(() => {});
    else if (v.trim().length >= 3 && !/^\d+$/.test(v)) call<any>('GET', `/places/search?q=${encodeURIComponent(v.trim())}`).then(d => setPlaces((d.items ?? []).slice(0, 5))).catch(() => {});
  };
  const add = (k: keyof Omit<AdWhere, 'radius'>, v: string) => { const base = multi ? w : { ...w, states: [], pins: [] }; if (!base[k].includes(v)) set({ ...base, [k]: [...base[k], v] }); setQ(''); setPin(null); setPlaces([]); };
  const drop = (k: keyof Omit<AdWhere, 'radius'>, v: string) => set({ ...w, [k]: w[k].filter(x => x !== v) });
  const stHits = q.trim().length >= 2 ? IN_STATES.filter(s => s.name.toLowerCase().includes(q.trim().toLowerCase()) || s.code.toLowerCase() === q.trim().toLowerCase()).slice(0, 5) : [];
  const nm = (c: string) => IN_STATES.find(s => s.code === c)?.name ?? c;
  const Hit = ({ title, sub, onIn, onOut, inLabel = 'Include' }: { title: string; sub?: string; onIn: () => void; onOut?: () => void; inLabel?: string }) => (
    <View style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 8, gap: 8 }}>
      <View style={{ flex: 1 }}><Text style={{ fontWeight: '700' }}>{title}</Text>{sub ? <Text style={T.small}>{sub}</Text> : null}</View>
      <Chip label={inLabel} onPress={onIn} />{onOut ? <Chip label="Exclude" onPress={onOut} /> : null}
    </View>);
  const show = (km: number) => unit === 'km' ? `${km} km` : `${Math.round(km / 1.609)} mi`;
  return (
    <View>
      <Text style={[T.tiny, { marginBottom: 6 }]}>WHERE (OPTIONAL — EMPTY = ALL OF INDIA)</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 8 }}><Chip label="One place" active={!multi} onPress={() => setMulti(false)} /><Chip label="Several places" active={multi} onPress={() => setMulti(true)} /></View>
      <TextInput value={q} onChangeText={search} placeholder="Search a state, city, area or 6-digit PIN" placeholderTextColor={C.inkSoft} accessibilityLabel="Search location"
        style={{ borderWidth: 1, borderColor: C.line, borderRadius: 12, paddingHorizontal: 12, paddingVertical: 10, color: C.ink }} />
      {stHits.map(s => <Hit key={s.code} title={s.name} sub="state / UT" onIn={() => add('states', s.code)} onOut={() => add('excludeStates', s.code)} />)}
      {pin ? <Hit title={pin.pin} sub={`${pin.district ?? ''}${pin.state ? `, ${pin.state.name}` : ''}`} onIn={() => add('pins', pin.pin)} onOut={() => add('excludePins', pin.pin)} /> : null}
      {places.map(p => <Hit key={`${p.lat},${p.lng}`} title={p.name} sub={p.address} inLabel="Around here" onIn={() => { set({ ...w, radius: { lat: +(+p.lat).toFixed(4), lng: +(+p.lng).toFixed(4), km: w.radius?.km ?? 10, label: String(p.name).slice(0, 80) } }); setQ(''); setPlaces([]); }} />)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
        {w.states.map(v => <Chip key={'s' + v} label={`${nm(v)} ✕`} active onPress={() => drop('states', v)} />)}
        {w.pins.map(v => <Chip key={'p' + v} label={`${v} ✕`} active onPress={() => drop('pins', v)} />)}
        {w.excludeStates.map(v => <Chip key={'xs' + v} label={`not ${nm(v)} ✕`} onPress={() => drop('excludeStates', v)} />)}
        {w.excludePins.map(v => <Chip key={'xp' + v} label={`not ${v} ✕`} onPress={() => drop('excludePins', v)} />)}
      </View>
      {w.radius ? <View style={{ marginTop: 10 }}>
        <Text style={T.small}>Within <Text style={{ fontWeight: '700' }}>{show(w.radius.km)}</Text> of {w.radius.label}  <Text style={{ color: C.violet, fontWeight: '700' }} onPress={() => set({ ...w, radius: null })}>Remove</Text></Text>
        <View style={{ flexDirection: 'row', gap: 6, marginTop: 6, flexWrap: 'wrap' }}><Chip label="km" active={unit === 'km'} onPress={() => setUnit('km')} /><Chip label="miles" active={unit === 'mi'} onPress={() => setUnit('mi')} />
          {KM.map(k => <Chip key={k} label={show(k)} active={w.radius!.km === k} onPress={() => set({ ...w, radius: { ...w.radius!, km: k } })} />)}</View>
        <Text style={[T.small, { marginTop: 4 }]}>People are matched on an approximate location (about 1 km) only — never an exact address.</Text>
      </View> : null}
    </View>
  );
}
