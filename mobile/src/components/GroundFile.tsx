// A drawn background as a picture of its own for a film (features.avatarUse, OFF): made on this phone, a layer apart from the person. Nothing is chosen by itself; the festival of the day only stands first.
import React, { useRef, useState } from 'react';
import { PixelRatio, Platform, Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { groundOps } from '../lib/groundPicture';
import type { Ground } from '../lib/myAvatar';
import type { Put } from '../lib/studioTemplates';
import { uploadMedia } from '../lib/uploads';
import { WEARS } from '../lib/wearNames';
import { DesignSheet, type SheetRef } from './DesignSheet';
import { Chip } from './UI';
import { S, T } from '../theme/tokens';
const K = 'app.components.GroundFile.', SIZE: Record<string, [number, number]> = { '9:16': [1080, 1920], '16:9': [1920, 1080], '1:1': [1080, 1080], '4:5': [1080, 1350] };
export function GroundFile({ grounds, shape, disabled, onFile, onError }: { grounds: Ground[]; shape: string; disabled?: boolean; onFile: (f: Put) => void; onError: (m: string) => void }) {
  const [now, setNow] = useState<Ground | null>(null), sheet = useRef<SheetRef>(null), today = useConfig(c => (c.cfg as any).festival?.id as string | undefined), [w, h] = SIZE[shape] ?? SIZE['9:16'], names = WEARS(); if (!grounds.length) return null;
  const make = async (g: Ground) => { if (now) return; setNow(g); try { await new Promise(q => setTimeout(q, 120)); const k = Platform.OS === 'ios' ? 1 / PixelRatio.get() : 1, raw = (await sheet.current!.png(Math.round(w * k), Math.round(h * k))).replace(/^data:[^,]*,/, '').replace(/\s/g, ''); let uri = `data:image/png;base64,${raw}`, F: any = null;
    if (Platform.OS !== 'web') { F = await import('expo-file-system/legacy'); uri = `${F.cacheDirectory}ground-${Date.now()}.png`; await F.writeAsStringAsync(uri, raw, { encoding: 'base64' }); }
    try { onFile({ url: (await uploadMedia(uri, 'image/png', 'background.png')).url.split('?')[0], name: (names[g.id] ?? g.name).slice(0, 60), kind: 'image', dur: 0 }); } finally { F?.deleteAsync(uri, { idempotent: true }).catch(() => {}); } } catch (e: any) { onError(e?.message || $t(K + 'fail', 'The background could not be made. Try again.')); } finally { setNow(null); } };
  return <View style={{ gap: 6, marginTop: S.sm }}><Text style={T.small}>{$t(K + 'title', 'Or a drawn background')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{[...grounds].sort((a, b) => Number(!!today && b.festival.includes(today)) - Number(!!today && a.festival.includes(today))).map(g => <Chip key={g.id} label={now?.id === g.id ? '…' : names[g.id] ?? g.name} onPress={() => { if (!disabled) void make(g); }} />)}</View>
    {now ? <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', opacity: 0.02 }}><DesignSheet ref={sheet} ops={groundOps(now, w, h)} w={w} h={h} shown={100} /></View> : null}</View>;
}
