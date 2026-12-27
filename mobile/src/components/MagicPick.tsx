// Magic looks (R150): one tap puts a ready look on the photo; another tap on it takes it off. Admin's smart filter templates (R50) sit in the same row.
import { vsp } from '../theme/tokens';
import { t as $t, useConfig, useLooksOn, useShownLang } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { T } from '../theme/tokens';
import { OwnLooks } from './OwnLooks';
import { Chip } from './UI';
import { call, online } from '../lib/api';
import { useStore } from '../store/useStore';
import { GROUPS, MAGIC, magicLayers, placed, swapLook, templateLayer, type Group } from '../lib/magicLooks';
import { autoFill, type SfTemplate } from '../lib/smartFilters';
import type { Layer } from '../lib/layers';

const groupName = (): Record<Group, string> => ({ travel: $t("app.components.MagicPick.travel", "Travel"), outing: $t("app.components.MagicPick.outing", "Outing"), mood: $t("app.components.MagicPick.mood", "Mood"), season: $t("app.components.MagicPick.season", "Season") });
/** The name of a look is also the line it writes on the photo. */
const words = (): Record<string, string> => ({
  road: $t("app.components.MagicPick.road", "On the road"), train: $t("app.components.MagicPick.train", "Window seat"), hills: $t("app.components.MagicPick.hills", "Up in the hills"), beach: $t("app.components.MagicPick.beach", "Sea and sky"),
  camp: $t("app.components.MagicPick.camp", "Under the stars"), picnic: $t("app.components.MagicPick.picnic", "A day out"), chaitime: $t("app.components.MagicPick.chaitime", "Chai break"), friends: $t("app.components.MagicPick.friends", "My people"),
  happy: $t("app.components.MagicPick.happy", "So happy"), calm: $t("app.components.MagicPick.calm", "Quiet mind"), dreamy: $t("app.components.MagicPick.dreamy", "Daydreaming"), proud: $t("app.components.MagicPick.proud", "We did it"),
  firstrain: $t("app.components.MagicPick.firstrain", "First rain"), lamps: $t("app.components.MagicPick.lamps", "Festival of lights"), harvest: $t("app.components.MagicPick.harvest", "Harvest joy"), flowers: $t("app.components.MagicPick.flowers", "In full bloom") });
type P = { mode: 'glow' | 'hush'; list: Layer[]; onChange: (l: Layer[]) => void; before: React.MutableRefObject<Layer[]>; max: number; teenPublic: boolean; place: string; onLens: (k: string) => void; onError: (m: string) => void; dark?: boolean };
export function MagicPick({ mode, list, onChange, before, max, teenPublic, place, onLens, onError, dark }: P) {
  const f = useConfig(s => s.cfg.features as any), looks = useLooksOn(), lang = useShownLang(); const own = f.magicLooks === true && looks, admin = f.smartFilters === true && looks;
  const name = useStore(s => s.user.name); const [group, setGroup] = useState<Group>('travel'); const [on, setOn] = useState<string | null>(null);
  const [sf, setSf] = useState<{ types?: string[]; templates: SfTemplate[]; switches: Record<string, unknown> } | null>(null);
  useEffect(() => { if (!admin || !online()) return; let live = true; call<any>('GET', `/smart-filters?mode=${mode}&lang=${lang}`).then(r => { if (live) setSf(r); }).catch(() => {}); return () => { live = false; }; }, [admin, mode, lang]);
  const lines = admin && f.sfCustomTemplates === true && sf?.switches?.sfCustomTemplates === true && !!sf.types?.includes('smartText');      // a person kept away by staff gets no list and no lines
  if (!own && !lines && !(admin && sf?.templates?.length)) return null;
  const put = (key: string, next: Layer[], lens?: string) => {
    const off = on === key && list.some(l => placed(l, before.current)); const out = swapLook(list, before.current, off ? [] : next, max);
    if (!out) return onError($t("app.components.MagicPick.full", "No room for this look. Remove something first."));
    before.current = off ? [] : next; setOn(off ? null : key); onChange(out); if (lens) onLens(off ? 'none' : lens);
  };
  const w = words(), g = groupName(); const still = list.some(l => placed(l, before.current)); const auto = autoFill(sf?.switches ?? {});
  const fill = { name, city: place.split(',')[0]?.trim() || null, now: Date.now(), auto };
  const groups = GROUPS.map(x => <Chip key={x} label={g[x]} active={group === x} onPress={() => setGroup(x)} />);   // in the camera (dark) they stay on one line, so the words on the photo stay free
  return <View style={{ marginTop: 12, marginBottom: 10 }}>
    <Text style={[T.tiny, { marginBottom: 6 }, dark && { color: '#FFFFFF' }]}>{$t("app.components.MagicPick.title", "MAGIC LOOKS")}</Text>
    {own ? <>{dark ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{groups}</ScrollView> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{groups}</View>}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingVertical: vsp(8) }}>
        {MAGIC.filter(x => x.group === group).map(x => <Chip key={x.key} label={w[x.key]} active={still && on === x.key} onPress={() => put(x.key, magicLayers(x, w[x.key], teenPublic ? null : place), x.lens)} />)}
      </ScrollView></> : null}
    {admin && sf?.templates?.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>
      {sf.templates.map(x => { const l = templateLayer(x, lang, fill, teenPublic); return l ? <Chip key={x.id} label={x.name} active={still && on === x.id} onPress={() => put(x.id, [l], x.style?.lens)} /> : null; })}
    </ScrollView> : null}
    {lines ? <OwnLooks dark={dark} active={still ? on : null} onUse={x => { const l = templateLayer(x, lang, fill, teenPublic); if (l) put(x.id, [l]); else onError($t("app.ownLooks.no_town", "This line can't be used here. Choose a place first or leave the town out.")); }} /> : null}
  </View>;
}
