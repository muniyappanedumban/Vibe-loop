/* R171 looks carousel (tab vibeloop6) under a camera shutter: the ONE filter catalog (tab vibeloop5, features.filterCatalog). Items come from
   GET /filters?kind= (only what the admin has on), minus the person's hidden ones (GET /me/filters/hidden), by rowOf; locked (premium) ones
   show a lock and can't be picked. The pick is a lens key (keyOf) that travels on the post's existing `lens` field; the camera draws it live
   with <LensOverlay lens={key} />. Nothing at all while filterCatalog is off. */
import { vfs, vsp } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { keyOf, rowOf, type CatalogItem } from '../lib/filterCatalog';
import { Icon } from './Icon';

export const usable = (x: CatalogItem & { locked?: boolean }) => !x.locked;

const RECENT = 'lv.looks.recent';
export function LooksCarousel({ kind, value, onPick }: { kind: 'photo' | 'video'; value: string | null; onPick: (lensKey: string | null) => void }) {
  const on = useConfig(s => (s.cfg.features as any)?.filterCatalog === true);
  const [items, setItems] = useState<(CatalogItem & { locked?: boolean })[]>([]); const [hidden, setHidden] = useState<string[]>([]); const [recent, setRecent] = useState<string[]>([]);
  useEffect(() => { AsyncStorage.getItem(RECENT).then(v => setRecent(JSON.parse(v ?? '[]').slice(0, 6))).catch(() => {}); }, []);
  const pick = (k: string | null) => { if (k) { const n = [k, ...recent.filter(x => x !== k)].slice(0, 6); setRecent(n); AsyncStorage.setItem(RECENT, JSON.stringify(n)).catch(() => {}); } onPick(k); };
  useEffect(() => {
    if (!on || !online()) return;
    call<any>('GET', `/filters?kind=${kind}`).then(r => setItems(Array.isArray(r) ? r : r?.items ?? [])).catch(() => setItems([]));
    call<any>('GET', '/me/filters/hidden').then(r => setHidden(Array.isArray(r) ? r : r?.hidden ?? [])).catch(() => setHidden([]));
  }, [on, kind]);
  if (!on || !items.length) return null;
  const all = rowOf(items, hidden, null); const row = [...recent.map(k => all.find(x => keyOf(x) === k)).filter(Boolean) as typeof all, ...all.filter(x => !recent.includes(keyOf(x)))];      // the person's last six first
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingHorizontal: vsp(16) }}>
    <Pressable onPress={() => onPick(null)} accessibilityRole="radio" accessibilityState={{ checked: !value }} style={chip(!value)}><Text style={label(!value)}>{$t("app.components.LooksCarousel.none", "None")}</Text></Pressable>
    {row.map(x => { const k = keyOf(x); const ok = usable(x); return <Pressable key={x.id} disabled={!ok} onPress={() => pick(k)} accessibilityRole="radio" accessibilityState={{ checked: value === k, disabled: !ok }}
      accessibilityLabel={ok ? x.name : `${x.name}, ${$t("app.components.LooksCarousel.locked", "locked")}`} style={chip(value === k)}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{ok ? null : <Icon name="lock" size={12} color={value === k ? '#141A26' : '#fff'} />}<Ev motionKey="glow.filter_swipe" kind="pop" when={value === k} trigger={value === k}><Text style={label(value === k)}>{x.name}</Text></Ev></View></Pressable>; })}
  </ScrollView>;
}
const chip = (on: boolean) => ({ minHeight: 44, paddingHorizontal: vsp(12), borderRadius: 22, justifyContent: 'center' as const, backgroundColor: on ? 'rgba(255,255,255,0.92)' : 'rgba(0,0,0,0.45)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.5)' });
const label = (on: boolean) => ({ color: on ? '#141A26' : '#fff', fontWeight: '700' as const, fontSize: vfs(13) });
