// Owner GO 15 Dec: how LoopVib notifications look (features.notifyLook, OFF). Only the parts the admin allows are shown; a person may hide more, never show more.
import React, { useEffect, useState } from 'react';
import { View, Text, Image } from 'react-native';
import { call } from '../lib/api';
import { useSwitch } from '../lib/config';
import { Card, Chip, ToggleRow } from './UI';
import { useSkyline } from '../theme/skylineHooks';
import { SKY_RADIUS, SKY_SPACE, SKY_TYPE } from '../theme/skyline';

type Look = { allowed: string[]; kinds: string[]; adminPrivacy: string; tile: string; source: boolean; actions: boolean; group: boolean; badge: boolean; privacy: string; kindsOff: string[] };
const PART: Record<string, string> = { source: 'Say where it is from (Hush, Glow, RAJI…)', actions: 'Reply and Mark read from the notification', group: 'Group by chat', badge: 'Count on the app icon' };
const KIND: Record<string, string> = { messages: 'Messages', calls: 'Calls', social: 'Glow activity', money: 'Earnings & payments', location: 'Orbit Map', account: 'Account', default: 'Other' };
const PRIV: Record<string, string> = { full: 'Show everything', name: 'Name only', hidden: 'Hide all' };
const ORDER = ['full', 'name', 'hidden'];

export function NotifyLook() {
  const on = useSwitch('notifyLook'); const sky = useSkyline('glow') as any;
  const [l, setL] = useState<Look | null>(null);
  useEffect(() => { if (on) call<Look>('GET', '/me/notify-look').then(setL).catch(() => setL(null)); }, [on]);
  if (!on || !l) return null;
  const save = (b: Partial<Look>) => call<Look>('PATCH', '/me/notify-look', b).then(setL).catch(() => {});
  const ink = sky?.c?.ink, head = sky?.font?.heading;      // Skyline tokens (light/dark/glass come with sky.c)
  return (
    <Card>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: SKY_SPACE.m, marginBottom: SKY_SPACE.sm }}>
        <View style={{ backgroundColor: l.tile, borderRadius: SKY_RADIUS.chip, padding: 4 }}><Image source={require('../../assets/icon.png')} style={{ width: 28, height: 28, borderRadius: SKY_RADIUS.chip - 4 }} accessibilityLabel="LoopVib" /></View>
        <Text style={{ ...SKY_TYPE.h3, fontFamily: head, color: ink }}>LoopVib notifications</Text>
      </View>
      {Object.keys(PART).filter(p => l.allowed.includes(p)).map(p => <ToggleRow key={p} label={PART[p]} value={(l as any)[p]} onChange={v => save({ [p]: v } as any)} />)}
      {l.allowed.includes('privacy') && <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: SKY_SPACE.s, marginTop: SKY_SPACE.sm }}>
        {ORDER.filter(p => ORDER.indexOf(p) >= ORDER.indexOf(l.adminPrivacy)).map(p => <Chip key={p} label={PRIV[p]} active={l.privacy === p} onPress={() => save({ privacy: p })} />)}
      </View>}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: SKY_SPACE.s, marginTop: SKY_SPACE.sm }}>
        {l.kinds.map(k => { const off = l.kindsOff.includes(k); return <Chip key={k} label={KIND[k] ?? k} active={!off} onPress={() => save({ kindsOff: off ? l.kindsOff.filter(x => x !== k) : [...l.kindsOff, k] })} />; })}
      </View>
    </Card>
  );
}
