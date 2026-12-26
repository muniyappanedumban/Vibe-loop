// Owner GO 15 Dec: how LoopVib notifications look (features.notifyLook, OFF). Only the parts the admin allows are shown; a person may hide more, never show more.
import { C, T, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { View, Text, Image } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { Card, Chip, ToggleRow } from './UI';
import { useSkyline } from '../theme/skylineHooks';
import { SKY_RADIUS, SKY_SPACE, SKY_TYPE } from '../theme/skyline';

type Look = { allowed: string[]; kinds: string[]; adminPrivacy: string; tile: string; source: boolean; actions: boolean; group: boolean; badge: boolean; privacy: string };
const PART = (): Record<string, string> => ({ source: $t('app.components.NotifyLook.source', 'Say where it is from (Hush, Glow, RAJI…)'), actions: $t('app.components.NotifyLook.actions', 'Reply and Mark read from the notification'), group: $t('app.components.NotifyLook.group', 'Group by chat'), badge: $t('app.components.NotifyLook.badge', 'Count on the app icon') });
// Each kind's own ON/OFF is the existing Push notifications list above (/me/push-prefs): not repeated here.
const PRIV = (): Record<string, string> => ({ full: $t('app.components.NotifyLook.full', 'Show everything'), name: $t('app.components.NotifyLook.name', 'Name only'), hidden: $t('app.components.NotifyLook.hidden', 'Hide all') });
const ORDER = ['full', 'name', 'hidden'];

export function NotifyLook() {
  const on = useSwitch('notifyLook'); const sky = useSkyline('glow') as any;
  const [l, setL] = useState<Look | null>(null); const [err, setErr] = useState(''); const part = PART(), priv = PRIV();
  useEffect(() => { if (on) call<Look>('GET', '/me/notify-look').then(setL).catch(() => setL(null)); }, [on]);
  if (!on || !l) return null;
  const save = (b: Partial<Look>) => { setErr(''); return call<Look>('PATCH', '/me/notify-look', b).then(setL).catch(() => setErr($t('app.components.NotifyLook.not_saved', 'Not saved. Try again.'))); };
  const ink = sky?.c?.ink, head = sky?.font?.heading;      // Skyline tokens (light/dark/glass come with sky.c)
  return (
    <Card>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: SKY_SPACE.m, marginBottom: SKY_SPACE.sm }}>
        <View style={{ backgroundColor: l.tile, borderRadius: SKY_RADIUS.chip, padding: vsp(4) }}><Image source={require('../../assets/icon.png')} style={{ width: 28, height: 28, borderRadius: SKY_RADIUS.chip - 4 }} accessibilityLabel={$t("app.components.NotifyLook.loopvib", "LoopVib")} /></View>
        <Text style={{ ...SKY_TYPE.h3, fontFamily: head, color: ink }}>{$t('app.components.NotifyLook.title', 'LoopVib notifications')}</Text>
      </View>
      {Object.keys(part).filter(p => l.allowed.includes(p)).map(p => <ToggleRow key={p} label={part[p]} value={(l as any)[p]} onChange={v => save({ [p]: v } as any)} />)}
      {l.allowed.includes('privacy') && <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: SKY_SPACE.s, marginTop: SKY_SPACE.sm }}>
        {ORDER.filter(p => ORDER.indexOf(p) >= ORDER.indexOf(l.adminPrivacy)).map(p => <Chip key={p} label={priv[p]} active={l.privacy === p} onPress={() => save({ privacy: p })} />)}
      </View>}
      {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: SKY_SPACE.s }]}>{err}</Text> : null}
    </Card>
  );
}
