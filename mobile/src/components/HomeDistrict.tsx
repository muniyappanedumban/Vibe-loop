// The person's own district and PIN, chosen by hand (no GPS): what an admin sets up for a district reaches them. Switch features.homeDistrict (OFF).
// Server: geo_india.py — districts searched by name (?q=), PINs loaded lazily per district and paged; PUT /me/region checks each pick against its parent.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { Btn, Chip, Field } from './UI';
import { MomentArt } from './MomentArt';

type Region = { state: string | null; district: string | null; pin?: string | null };
type District = { id: string; name: string };
type Pin = { pin: string; office: string };

export function HomeDistrict({ state }: { state: string }) {
  const on = useConfig(s => (s.cfg.features as any).homeDistrict === true) && online() && !!state;
  const [all, setAll] = useState<District[]>([]); const [found, setFound] = useState<District[] | null>(null); const [mine, setMine] = useState<Region | null>(null);
  const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [no, setNo] = useState(''); const [last, setLast] = useState<'new' | 'changed' | 'gone'>('new');
  useEffect(() => { let live = true; setLast('new'); setAll([]); setFound(null); setQ(''); setNo(''); if (!on) return;
    Promise.all([call<District[]>('GET', `/geo/states/${encodeURIComponent(state)}/districts`), call<Region>('GET', '/me/region')]).then(([d, r]) => { if (live) { setAll(d); setMine(r); } }).catch(e => { if (live) setNo(e?.message ?? ''); });
    return () => { live = false; }; }, [on, state]);
  useEffect(() => {      // the server searches by name; the newest answer wins
    const k = q.trim(); if (!on || !k) { setFound(null); return; } let live = true;
    const t = setTimeout(() => call<District[]>('GET', `/geo/states/${encodeURIComponent(state)}/districts?q=${encodeURIComponent(k)}`).then(d => { if (live) setFound(d); }).catch(() => {}), 250);
    return () => { live = false; clearTimeout(t); }; }, [on, state, q]);
  if (!on || (!all.length && !no)) return null;
  const cur = all.find(d => d.id === mine?.district);
  const hits = (found ?? all).filter(d => d.id !== cur?.id).slice(0, 8);
  const put = (district: string | null, pin?: string | null) => { if (busy) return; const me = scope(); setBusy(true); setNo('');
    call<Region>('PUT', '/me/region', { state, district, ...(pin !== undefined ? { pin } : {}) }).then(r => { if (same(me)) { if (district !== cur?.id) setLast(!district ? 'gone' : cur ? 'changed' : 'new'); setMine(r); setQ(''); } })
      .catch(e => { if (same(me)) setNo(e?.message ?? $t("app.components.HomeDistrict.failed", "Not saved. Try again.")); }).finally(() => setBusy(false)); };
  return <View style={{ marginTop: 14 }}>
    <Text style={T.h3}>{$t("app.components.HomeDistrict.title", "District")}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{$t("app.components.HomeDistrict.why", "Optional. For local news and offers. Nobody sees it, and it is saved at once.")}</Text>
    {cur ? <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', flexWrap: 'wrap', marginBottom: 8 }}><Chip label={cur.name} active onPress={() => {}} /><MomentArt motionKey={last === 'changed' ? 'both.moment_adsloc_56' : 'both.moment_adsloc_55'} trigger={cur.id} /><Btn small kind="ghost" disabled={busy} title={$t("app.components.HomeDistrict.remove", "Remove")} onPress={() => put(null)} /></View> : all.length ? <MomentArt motionKey={last === 'gone' ? 'both.moment_adsloc_60' : 'both.moment_adsloc_58'} size={28} /> : null}
    {q.trim() && found?.length ? <MomentArt motionKey="both.moment_adsloc_52" size={28} /> : null}
    {all.length > 8 ? <Field label={$t("app.components.HomeDistrict.find", "Find a district")} value={q} onChangeText={setQ} maxLength={60} autoCorrect={false} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{hits.map(d => <Chip key={d.id} label={d.name} onPress={() => put(d.id)} />)}</View>
    {cur ? <PinPicker district={cur.id} pin={mine?.pin ?? null} busy={busy} onPick={p => put(cur.id, p)} /> : null}
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}
  </View>;
}

/** The area step: PINs of one district, loaded only when asked for, 20 at a time; digits match the PIN start, words the post office. */
function PinPicker({ district, pin, busy, onPick }: { district: string; pin: string | null; busy: boolean; onPick: (p: string | null) => void }) {
  const [q, setQ] = useState(''); const [pins, setPins] = useState<Pin[] | null>(null); const [next, setNext] = useState<string | null>(null); const ask = useRef(0);
  const load = (after: string | null) => { const n = ++ask.current; const k = q.trim();
    call<{ pins: Pin[]; next: string | null }>('GET', `/geo/districts/${encodeURIComponent(district)}/pins?limit=20${k ? `&q=${encodeURIComponent(k)}` : ''}${after ? `&after=${encodeURIComponent(after)}` : ''}`)
      .then(r => { if (n !== ask.current) return; setPins(p => (after && p ? [...p, ...r.pins] : r.pins)); setNext(r.next); }).catch(() => { if (n === ask.current) setPins([]); }); };
  useEffect(() => { setPins(null); setNext(null); setQ(''); }, [district]);
  useEffect(() => { setNext(null); if (!q.trim()) { if (pins !== null) load(null); return; } const t = setTimeout(() => load(null), 250); return () => clearTimeout(t); }, [q]);      // cleared: back to the plain list, so More never mixes two lists
  return <View style={{ marginTop: 12 }}>
    <Text style={T.h3}>{$t("app.components.HomeDistrict.pin_title", "Area (PIN code)")}</Text>
    {pin ? <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', marginVertical: 6 }}><Chip label={pin} active onPress={() => {}} /><MomentArt motionKey="both.moment_adsloc_53" trigger={pin} /><Btn small kind="ghost" disabled={busy} title={$t("app.components.HomeDistrict.remove", "Remove")} onPress={() => onPick(null)} /></View> : null}
    <Field label={$t("app.components.HomeDistrict.find_pin", "PIN code or post office")} value={q} onChangeText={setQ} maxLength={60} autoCorrect={false} />
    {pins === null ? <Btn small kind="ghost" title={$t("app.components.HomeDistrict.show_pins", "Show PIN codes")} onPress={() => load(null)} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(pins ?? []).filter(p => p.pin !== pin).map(p => <Chip key={p.pin} label={`${p.pin} · ${p.office}`} onPress={() => onPick(p.pin)} />)}</View>
    {pins && !pins.length ? <MomentArt motionKey="both.moment_adsloc_54" /> : null}
    {pins && !pins.length ? <Text style={T.small}>{$t("app.components.HomeDistrict.no_pins", "No PIN code matches.")}</Text> : null}
    {next ? <Btn small kind="ghost" title={$t("app.components.HomeDistrict.more", "More")} onPress={() => load(next)} /> : null}
  </View>;
}
