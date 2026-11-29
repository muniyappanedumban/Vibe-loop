// Regional communities (EM-13-120): find Hoods tagged with your state / district; Hood admins tag their own Hood.
import { newestOnly } from '../../lib/newestOnly';
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CChip, CInput, useCToast, ct } from '../ui';
import { call } from '../../lib/api';
import { useFeature } from '../../lib/config';

export function RegionalHoods({ navigation, route }: any) {
  const on = useFeature('regionalCommunities'); const { toast, show } = useCToast();
  const [states, setStates] = useState<{ code: string; name: string }[]>([]); const [st, setSt] = useState<string | null>(null);
  const [district, setDistrict] = useState(''); const [rows, setRows] = useState<any[] | null>(null);
  const tagTown = route?.params?.townId as string | undefined;   // opened from a Hood's settings → tag mode
  useEffect(() => { call<any[]>('GET', '/geo/states').then(setStates).catch(() => {}); }, []);
  const turn = useState(newestOnly)[0];   // a slower answer to an earlier choice never replaces a later one
  const load = (code?: string | null) => { if (tagTown) return; const q = new URLSearchParams(); if (code) q.set('state', code); if (district.trim()) q.set('district', district.trim());
    const my = turn.take(); call<any>('GET', `/towns/regional?${q}`).then(r => { if (turn.latest(my)) { setSt(r.state); setRows(r.towns); } }).catch(e => { if (turn.latest(my)) show(e.message, true); }); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <CScreen><CHeader title="Hoods near you" /><Text style={ct.small}>Regional Hoods aren't switched on yet.</Text></CScreen>;
  const tag = () => st && call('PUT', `/towns/${tagTown}/region`, { state: st, district: district.trim() || null }).then(() => { show('Region saved'); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, true));
  const pull = async () => { if (tagTown) { setStates(await call<any[]>('GET', '/geo/states')); return; } const p = new URLSearchParams(); if (st) p.set('state', st); if (district.trim()) p.set('district', district.trim()); const my = turn.take(); const r = await call<any>('GET', `/towns/regional?${p}`); if (!turn.latest(my)) return; setSt(r.state); setRows(r.towns); };
  return (
    <CScreen onRefresh={pull}>
      <CHeader title={tagTown ? 'Set Hood region' : 'Hoods near you'} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 8 }}>
        <View style={{ flexDirection: 'row', gap: 6 }}>{states.map(s => <CChip key={s.code} label={s.name} active={st === s.code} onPress={() => { setSt(s.code); load(s.code); }} />)}</View>
      </ScrollView>
      <CInput placeholder="District (optional)" value={district} onChangeText={setDistrict} onEndEditing={() => load(st)} />
      {tagTown ? <CBtn title="Save region" disabled={!st} onPress={tag} /> : !st ? <Text style={ct.small}>Pick your state to see Hoods there.</Text> : rows === null ? null : !rows.length ? <Text style={ct.small}>No Hoods tagged here yet.</Text> :
        rows.map(t => <CCard key={t.id} style={{ marginBottom: 8 }}>
          <Text style={ct.h3}>{t.name}</Text>
          <Text style={ct.small}>{t.members} members{t.region?.district ? ` · ${t.region.district}` : ''}{t.role ? ' · joined' : ''}</Text>
          <CBtn kind="ghost" title="Open" onPress={() => navigation.navigate('TownRoom', { id: t.id })} />
        </CCard>)}
      {toast}
    </CScreen>
  );
}
