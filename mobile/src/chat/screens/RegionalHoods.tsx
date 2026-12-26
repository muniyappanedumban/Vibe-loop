// Regional communities (EM-13-120): find Hoods tagged with your state / district; Hood admins tag their own Hood.
import { AlsoHere } from '../../components/AlsoHere';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CChip, CInput, useCToast, ct } from '../ui';
import { LoadState } from '../../components/UI';
import { call } from '../../lib/api';
import { useFeature } from '../../lib/config';

export function RegionalHoods({ navigation, route }: any) {
  const on = useFeature('regionalCommunities'); const { toast, show } = useCToast();
  const [states, setStates] = useState<{ code: string; name: string }[]>([]); const [st, setSt] = useState<string | null>(null);
  const [district, setDistrict] = useState(''); const [rows, setRows] = useState<any[] | null>(null);
  const tagTown = route?.params?.townId as string | undefined;   // opened from a Hood's settings → tag mode
  const [noStates, setNoStates] = useState<string | null>(null); const readStates = () => { setNoStates(null); call<any[]>('GET', '/geo/states').then(setStates).catch(e => setNoStates(e.message)); }; useEffect(readStates, []);
  const load = (code?: string | null) => { if (tagTown) return; const q = new URLSearchParams(); if (code) q.set('state', code); if (district.trim()) q.set('district', district.trim());
    call<any>('GET', `/towns/regional?${q}`).then(r => { setSt(r.state); setRows(r.towns); }).catch(e => show(e.message, true)); };
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.RegionalHoods.hoods_near_you", "Hoods near you")} /><Text style={ct.small}>{$t("app.chat.screens.RegionalHoods.regional_hoods_aren_t_switched_on_yet", "Regional Hoods aren't switched on yet.")}</Text></CScreen>;
  const tag = () => st && call('PUT', `/towns/${tagTown}/region`, { state: st, district: district.trim() || null }).then(() => { show($t('app.chat.screens.RegionalHoods.region_saved', 'Region saved')); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, true));
  return (
    <CScreen>
      <CHeader title={tagTown ? 'Set local group region' : 'Local groups near you'} />
      {!states.length ? <LoadState loading={!noStates} err={noStates} onRetry={readStates} /> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 8 }}>
        <View style={{ flexDirection: 'row', gap: 6 }}>{states.map(s => <CChip key={s.code} label={s.name} active={st === s.code} onPress={() => { setSt(s.code); load(s.code); }} />)}</View>
      </ScrollView>
      <CInput placeholder={$t("app.chat.screens.RegionalHoods.district_optional", "District (optional)")} value={district} onChangeText={setDistrict} onEndEditing={() => load(st)} />
      {tagTown ? <CBtn title={$t("app.chat.screens.RegionalHoods.save_region", "Save region")} disabled={!st} onPress={tag} /> : !st ? <Text style={ct.small}>{$t("app.chat.screens.RegionalHoods.pick_your_state_to_see_hoods_there", "Pick your state to see Hoods there.")}</Text> : rows === null ? null : !rows.length ? <Text style={ct.small}>{$t("app.chat.screens.RegionalHoods.no_hoods_tagged_here_yet", "No Hoods tagged here yet.")}</Text> :
        rows.map(t => <CCard key={t.id} style={{ marginBottom: 8 }}>
          <Text style={ct.h3}>{t.name}</Text>
          <Text style={ct.small}>{t.members} {$t("app.chat.screens.RegionalHoods.members", "members")}{t.region?.district ? ` · ${t.region.district}` : ''}{t.role ? ' · joined' : ''}</Text>
          <CBtn kind="ghost" title={$t("app.chat.screens.RegionalHoods.open", "Open")} onPress={() => navigation.navigate('TownRoom', { id: t.id })} />
        </CCard>)}
      {tagTown ? null : <AlsoHere hush routes={['PublicGroups']} navigation={navigation} />}
      {toast}
    </CScreen>
  );
}
