// R164 avatar maker (tab vibeloop6), features.avatarMaker (strict OFF): pick parts, see the picture, use it as the Glow or Hush photo. Drawn on our server.
import React, { useEffect, useRef, useState } from 'react';
import { Image, View, Text, Pressable } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { AvatarMoods } from './engines/AvatarMoods';
import { BG, CHOICES, HAIR, SKIN, START, surprise, type AvatarSpec } from '../lib/avatarSpec';
import { C, S, T } from '../theme/tokens';
import { colourName } from '../lib/colourName';
import { Btn, Card, Chip } from './UI';

const Swatches = ({ list, value, onPick, label }: { list: string[]; value: number; onPick: (i: number) => void; label: string }) => (
  <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.xs }}>{list.map((c, i) => <Pressable key={c} onPress={() => onPick(i)} accessibilityRole="button" accessibilityState={{ selected: value === i }} accessibilityLabel={`${label}: ${colourName(c)}`} hitSlop={6}
    style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: value === i ? 3 : 1, borderColor: value === i ? C.ink : C.line }} />)}</View>);

type Use = { onUse: (field: 'avatar_social' | 'avatar_chat', url: string) => void };
/** With features.avatarMoods (OFF) the maker with moods takes this one's place. */
export function AvatarMaker(p: Use) { return useSwitch('avatarMoods') ? <AvatarMoods {...p} /> : <Classic {...p} />; }
function Classic({ onUse }: Use) {
  const on = useConfig(s => (s.cfg.features as any).avatarMaker === true);
  const [open, setOpen] = useState(false); const [spec, setSpec] = useState<AvatarSpec>(START); const [img, setImg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const turn = useRef(0);
  useEffect(() => { if (!on || !open) return; const n = ++turn.current; const t = setTimeout(() => {
    call<{ image: string }>('POST', '/me/avatar-maker/preview', spec).then(r => { if (n === turn.current) { setImg(r.image); setErr(null); } }).catch(e => { if (n === turn.current) setErr(e.message); }); }, 250);
    return () => clearTimeout(t); }, [on, open, JSON.stringify(spec)]);
  if (!on) return null;
  if (!open) return <Btn small kind="ghost" icon="user" title={$t("app.components.AvatarMaker.make", "Make an avatar")} onPress={() => setOpen(true)} style={{ marginTop: S.sm }} />;
  const set = (p: Partial<AvatarSpec>) => setSpec(s => ({ ...s, ...p }));
  const use = (field: 'avatar_social' | 'avatar_chat') => { if (busy) return; setBusy(true); setErr(null);
    call<{ url: string }>('POST', '/me/avatar-maker', spec).then(r => onUse(field, r.url)).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3} accessibilityRole="header">{$t("app.components.AvatarMaker.title", "Your avatar")}</Text>
    <View style={{ alignItems: 'center', marginVertical: S.sm }}>{img ? <Image source={{ uri: img }} style={{ width: 120, height: 120, borderRadius: 60 }} accessibilityLabel={$t("app.components.AvatarMaker.preview", "Avatar preview")} /> : <View style={{ width: 120, height: 120, borderRadius: 60, backgroundColor: C.line }} />}</View>
    {err ? <Text style={[T.small, { color: C.danger }]} accessibilityLiveRegion="polite">{err}</Text> : null}
    <Text style={T.small}>{$t("app.components.AvatarMaker.skin", "Skin")}</Text><Swatches list={SKIN} value={spec.skin} onPick={skin => set({ skin })} label={$t("app.components.AvatarMaker.skin", "Skin")} />
    {(Object.keys(CHOICES) as (keyof typeof CHOICES)[]).map(k => <View key={k} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.xs }}>
      {CHOICES[k].map(([v, l]) => <Chip key={v} label={l} active={spec[k] === v} onPress={() => set({ [k]: v } as any)} />)}</View>)}
    <Text style={T.small}>{$t("app.components.AvatarMaker.hair_colour", "Hair colour")}</Text><Swatches list={HAIR} value={spec.hairColour} onPick={hairColour => set({ hairColour })} label={$t("app.components.AvatarMaker.hair_colour", "Hair colour")} />
    <Text style={T.small}>{$t("app.components.AvatarMaker.background", "Background")}</Text><Swatches list={BG} value={spec.bg} onPick={bg => set({ bg })} label={$t("app.components.AvatarMaker.background", "Background")} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      <Btn small kind="ghost" title={$t("app.components.AvatarMaker.surprise", "Surprise me")} onPress={() => setSpec(surprise(Math.random))} />
      <Btn small title={$t("app.components.AvatarMaker.use_glow", "Use as Glow photo")} disabled={busy} onPress={() => use('avatar_social')} />
      <Btn small title={$t("app.components.AvatarMaker.use_hush", "Use as Hush photo")} disabled={busy} onPress={() => use('avatar_chat')} />
      <Btn small kind="ghost" title={$t("app.components.AvatarMaker.close", "Close")} onPress={() => setOpen(false)} />
    </View>
  </Card>;
}
