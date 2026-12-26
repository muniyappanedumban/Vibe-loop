// In Settings, under the look (set-dark-at-dusk, OFF): light by day, dark from sunset to sunrise in the person's own town. The sum is done on the phone; no place is asked for.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Chip, ToggleRow } from '../../components/UI';
import { t as $t } from '../../lib/config';
import { appearanceMode, duskAt, redressForDusk, setDusk } from '../../theme/appearance';
import { sunTimes } from '../../theme/sunTimes';
import { C, S, T } from '../../theme/tokens';
import { CITY } from '../lib/base';
import { ownTown } from '../mine';
import { useHandy } from '../store';

const K = 'app.handy.live.';
export function DuskRow() {
  const on = useHandy('set-dark-at-dusk'); const [at, setAt] = useState(duskAt()), [town, setTown] = useState(at?.name ?? ''), [open, setOpen] = useState(false);
  useEffect(() => { if (on && !town) ownTown().then(x => { if (x) setTown(x); }).catch(() => {}); }, [on]); if (!on) return null;
  const name = town || 'Delhi', [lat, lon] = CITY[name], sun = sunTimes(new Date(), lat, lon), plain = !['light', 'schedule'].includes(appearanceMode());
  const put = async (n: string, yes: boolean) => { const v = yes ? { name: n, lat: CITY[n][0], lon: CITY[n][1] } : null; setAt(v); await setDusk(v); redressForDusk(); };
  return <View style={{ marginTop: S.md }}><ToggleRow label={$t(K + 'dusk', 'Dark at dusk')} value={!!at} onChange={v => { void put(name, v); }} />
    <Text style={T.small}>{plain ? $t(K + 'dusk_light', 'It works with the Light look.') : $t(K + 'dusk_words', '{town}: dark from {set}, light again from {rise}').replace('{town}', name).replace('{set}', sun.set).replace('{rise}', sun.rise)}</Text>
    {at ? <><Text accessibilityRole="button" onPress={() => setOpen(!open)} style={[T.small, { color: C.violet, fontWeight: '700', minHeight: 44, textAlignVertical: 'center', paddingVertical: S.md }]}>{$t(K + 'dusk_town', 'Another town')}</Text>
      {open ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{Object.keys(CITY).map(n => <Chip key={n} label={n} active={n === name} onPress={() => { setTown(n); setOpen(false); void put(n, true); }} />)}</View> : null}</> : null}
  </View>;
}
