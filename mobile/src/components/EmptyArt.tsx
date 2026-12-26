// R132 "empty-state illustration settles": the admin's picture for this page when one is uploaded, otherwise a small drawn mark that settles once.
// The page's own words stay below it. With the place's switch OFF (the default) nothing is added, so the page looks as before; Reduce Motion keeps it still.
import React from 'react';
import { View } from 'react-native';
import { C } from '../theme/tokens';
import { Icon, type IconName } from './Icon';
import { FestMark } from './FestivalDay';
import { MotionArt } from './MotionArt';
import { Ev } from '../lib/motionEvent';
import { useMotion, useMotionArt } from '../lib/motion';
export function EmptyArt({ k, icon = 'spark' }: { k: string; icon?: IconName }) {
  const on = useMotion(k); const art = useMotionArt(k);
  if (!on) return null;
  if (art) return <View style={{ alignItems: 'center' }}><MotionArt slot={k} motionKey={k} kind="fade" style={{ width: 140, height: 110, marginTop: 12, marginBottom: 8 }} /></View>;
  return <Ev motionKey={k} kind="rise" style={{ alignItems: 'center' }}><View accessible={false} style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center', marginTop: 12, marginBottom: 8 }}><FestMark size={52}><Icon name={icon} size={28} color={C.violet} /></FestMark></View></Ev>;
}
