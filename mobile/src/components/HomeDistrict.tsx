// The person's own district, chosen by hand (no GPS): what an admin sets up for a district reaches them. Switch features.homeDistrict (OFF). Server: geo_india.py /me/region.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { Btn, Chip, Field } from './UI';

type Region = { state: string | null; district: string | null };
export function HomeDistrict({ state }: { state: string }) {
  const on = useConfig(s => (s.cfg.features as any).homeDistrict === true) && online() && !!state;
  const [all, setAll] = useState<{ id: string; name: string }[]>([]); const [mine, setMine] = useState<Region | null>(null); const [q, setQ] = useState(''); const [busy, setBusy] = useState(false); const [no, setNo] = useState('');
  useEffect(() => { let live = true; setAll([]); setQ(''); setNo(''); if (!on) return;
    Promise.all([call<{ id: string; name: string }[]>('GET', `/geo/states/${encodeURIComponent(state)}/districts`), call<Region>('GET', '/me/region')]).then(([d, r]) => { if (live) { setAll(d); setMine(r); } }).catch(e => { if (live) setNo(e?.message ?? ''); });
    return () => { live = false; }; }, [on, state]);
  if (!on || (!all.length && !no)) return null;
  const cur = all.find(d => d.id === mine?.district); const k = q.trim().toLowerCase(); const hits = all.filter(d => d.id !== cur?.id && (!k || d.name.toLowerCase().includes(k))).slice(0, 8);
  const put = (district: string | null) => { if (busy) return; const me = scope(); setBusy(true); setNo('');
    call<Region>('PUT', '/me/region', { state, district }).then(r => { if (same(me)) { setMine(r); setQ(''); } }).catch(e => { if (same(me)) setNo(e?.message ?? $t("app.components.HomeDistrict.failed", "Not saved. Try again.")); }).finally(() => setBusy(false)); };
  return <View style={{ marginTop: 14 }}>
    <Text style={T.h3}>{$t("app.components.HomeDistrict.title", "District")}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{$t("app.components.HomeDistrict.why", "Optional. For local news and offers. Nobody sees it, and it is saved at once.")}</Text>
    {cur ? <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', flexWrap: 'wrap', marginBottom: 8 }}><Chip label={cur.name} active onPress={() => {}} /><Btn small kind="ghost" disabled={busy} title={$t("app.components.HomeDistrict.remove", "Remove")} onPress={() => put(null)} /></View> : null}
    {all.length > 8 ? <Field label={$t("app.components.HomeDistrict.find", "Find a district")} value={q} onChangeText={setQ} maxLength={60} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{hits.map(d => <Chip key={d.id} label={d.name} onPress={() => put(d.id)} />)}</View>
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}
  </View>;
}
