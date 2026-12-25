// Magic filters for Drops (#329): pick a look for a photo in the tray; the server bakes it into a new unpublished photo (open by its exact URL until used)
// (original untouched) and the tray item becomes that photo. Hidden unless the server offers magic filters.
import { t as $t } from '../lib/config';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { ScrollView, Pressable, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { call, online } from '../lib/api';
import { showUrl } from '../lib/showUrl';
import { t as $t, useSwitch } from '../lib/config';
import { Chip, Field } from './UI';
import { uploadMedia } from '../lib/uploads';

/** One choice for all the pictures of a page that puts it on itself (a post card): the same names, and "None". */
/** How strong the look is: the server bakes exactly this into the new photo (0.2-1.0) */
const STRENGTH: [number, string][] = [[0.4, 'Light'], [0.7, 'Medium'], [1, 'Full']];
export function FilterChoice({ value, busy, onPick }: { value: string | null; busy: boolean; onPick: (id: string | null) => void }) {
  const [list, setList] = useState<{ id: string; label: string }[]>([]); useEffect(() => { if (online()) call<any[]>('GET', '/media/magic/filters').then(setList).catch(() => setList([])); }, []);
  if (!list.length) return null; const none = $t('app.components.MagicFilters.none', 'None');
  return <View style={{ marginVertical: 8 }}><Text style={[T.small, { marginBottom: 6 }]}>{$t('app.components.MagicFilters.pictures', 'Filter for the pictures')}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{[{ id: null as string | null, label: none }, ...list].map(m => <Chip key={m.id ?? 'none'} label={busy && m.id === value ? '…' : m.label} active={m.id === value} onPress={() => { if (!busy) onPick(m.id); }} />)}</ScrollView></View>;
}

export function MagicFilters({ tray, onError, onSwap }: { tray: any; onError: (m: string) => void; onSwap?: (was: string, now: string) => void }) {
  const [list, setList] = useState<{ id: string; label: string }[]>([]); const [busy, setBusy] = useState<string | null>(null); const inMagic = useSwitch('magicEdit'); const [q, setQ] = useState(''); const [str, setStr] = useState(1);   // Magic Edit has the filters in its own screen
  useEffect(() => { if (online()) call<any[]>('GET', '/media/magic/filters').then(setList).catch(() => setList([])); }, []);
  const target = (tray.items as any[]).find(x => x.file?.kind === 'image');
  if (inMagic || !list.length || !target) return null;
  const apply = async (f: string) => {
    if (tray.isLocked()) return;
    setBusy(f);
    try {
      const url = target.url ?? (await uploadMedia(target.file.uri, target.file.mime || 'image/jpeg', target.file.name || 'photo.jpg')).url;
      const r = await call<{ url: string }>('POST', '/media/magic', { url, filter: f, strength: str }, 60000);
      const uri = showUrl(r.url)!;
      if (!tray.swapRemote(target, r.url, uri)) onError('The photo changed meanwhile, so the filter was not applied');
      else onSwap?.(target.file.uri, uri);   // the same picture under a new address
    } catch (e: any) { if (tray.current().some((x: any) => x.id === target.id && x.file === target.file)) onError(e?.message ?? 'Filter failed'); }   // a failure for a photo no longer there says nothing
    finally { setBusy(null); }
  };
  return (
    <View style={{ marginVertical: 8 }}>
      <Text style={[T.small, { marginBottom: 4 }]}>{$t("app.components.MagicFilters.magic_filters_applied_to_your_first_phot", "Magic filters — applied to your first photo")}</Text>
      {list.length > 8 ? <Field placeholder={$t('app.components.MagicFilters.search', 'Search looks')} value={q} onChangeText={setQ} maxLength={30} /> : null}
      <View style={{ flexDirection: 'row', gap: 6, marginBottom: 6 }}>{STRENGTH.map(([v, l]) => <Chip key={v} label={$t('app.components.MagicFilters.s' + v * 10, l)} active={str === v} onPress={() => setStr(v)} />)}</View>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>
        {list.filter(m => !q.trim() || m.label.toLowerCase().includes(q.trim().toLowerCase())).map(m => <Pressable key={m.id} disabled={!!busy || tray.locked} onPress={() => apply(m.id)} accessibilityRole="button" accessibilityLabel={`Magic filter ${m.label}`}
          style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(12), paddingVertical: vsp(7), borderRadius: 999, backgroundColor: C.violetSoft }}><Text style={{ color: C.ink, fontWeight: '600' }}>{busy === m.id ? '…' : m.label}</Text></Pressable>)}
      </ScrollView>
    </View>
  );
}
