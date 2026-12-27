// "Show me the way" for delivery people, Lift drivers and helpers. With mapChoice (OFF) the person also picks the map; the last one picked stays.
import React from 'react';
import { View, type StyleProp, type ViewStyle } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Btn, Chip } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { openMapApp, useMapApp, type Goal, type MapApp } from '../lib/openMapApp';
import { useTravelOn } from '../lib/travel';
import { S } from '../theme/tokens';

const K = 'app.components.WayButton.';
export function WayButton({ to, title, style, disabled, noChoice }: { /** the choice of the map stands beside another button of the same page */ noChoice?: boolean; to: Goal; title: string; style?: StyleProp<ViewStyle>; disabled?: boolean }) {
  const pick = useSwitch('mapChoice'), own = useTravelOn('travelMap', 'glow'), { app: saved, set } = useMapApp(), nav = useNavigation<any>(); const app: MapApp = !pick || (saved === 'vibemap' && !own) ? 'phone' : saved;
  const go = () => (app === 'vibemap' ? nav.navigate('CityMap', { lat: to.lat, lng: to.lng, routeTo: to }) : openMapApp(to, app));
  const all: [MapApp, string][] = [...(own ? [['vibemap', 'VibeMap'] as [MapApp, string]] : []), ['google', $t(K + 'other', 'Another map')], ['phone', $t(K + 'phone', "Phone's map")]];
  return <View style={style}><Btn small kind="ghost" icon="compass" style={{ alignSelf: 'flex-start' }} title={title} disabled={disabled} onPress={go} />
    {pick && !noChoice ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.xs }}>{all.map(([k, n]) => <Chip key={k} label={n} active={app === k} onPress={() => set(k)} />)}</View> : null}</View>;
}
