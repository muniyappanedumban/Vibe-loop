// Audit A/P2 Edit profile → "Profile look" (features.profileThemes, OFF): colours, name font and how the Drops are laid out. Everyone who opens the profile sees it.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { COLOURS, FONTS, FRAMES, LAYOUTS, type ProfileTheme } from '../lib/profileTheme';
import { Card, Chip, LoadState } from './UI';
import { usePhotoPair } from '../engines/photoPair';
import { S, T } from '../theme/tokens';

export function ProfileThemeCard({ show }: { show: (m: string, k?: any) => void }) {
  const on = useConfig(s => (s.cfg.features as any).profileThemes === true); const account = useSession(s => s.activeId);
  const [th, setTh] = useState<ProfileTheme | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const photo = usePhotoPair('profile');
  const load = () => { setErr(null); call<ProfileTheme>('GET', '/me/profile-theme').then(x => { if (useSession.getState().activeId === account) setTh(x); }).catch(e => setErr(e.message)); };
  useEffect(() => { setTh(null); if (on && online()) load(); }, [on, account]);
  if (!on) return null;
  const set = async (k: keyof ProfileTheme, v: string) => { if (!th || busy) return; setBusy(true);
    try { setTh(await call<ProfileTheme>('PUT', '/me/profile-theme', { ...th, [k]: v })); show($t("app.components.ProfileThemeCard.saved", "Saved")); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const name: Record<string, string> = { '': $t("app.components.ProfileThemeCard.usual", "Usual"), sunset: $t("app.components.ProfileThemeCard.sunset", "Sunset"), ocean: $t("app.components.ProfileThemeCard.ocean", "Ocean"), forest: $t("app.components.ProfileThemeCard.forest", "Forest"),
    berry: $t("app.components.ProfileThemeCard.berry", "Berry"), night: $t("app.components.ProfileThemeCard.night", "Night"), gold: $t("app.components.ProfileThemeCard.gold", "Gold"), serif: $t("app.components.ProfileThemeCard.serif", "Classic"), mono: $t("app.components.ProfileThemeCard.mono", "Typewriter"),
    grid: $t("app.components.ProfileThemeCard.grid", "Grid"), list: $t("app.components.ProfileThemeCard.list", "List"), mosaic: $t("app.components.ProfileThemeCard.mosaic", "Mosaic"), circle: $t("app.components.ProfileThemeCard.circle", "Round"), soft: $t("app.components.ProfileThemeCard.soft", "Soft corners"), square: $t("app.components.ProfileThemeCard.square", "Square") };
  const row = (title: string, k: keyof ProfileTheme, all: string[]) => <><Text style={[T.small, { marginTop: S.sm, marginBottom: 4 }]}>{title}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{['', ...all].map(v => <Chip key={v} label={name[v]} active={(th?.[k] ?? '') === v} onPress={() => set(k, v)} />)}{k === 'colour' && (photo || th?.colour.startsWith('photo:')) ? <Chip icon="image" label={$t('app.engines.Colours.mine', 'From my photo')} active={!!th?.colour.startsWith('photo:')} onPress={() => { if (photo) void set(k, photo); }} /> : null}</View></>;
  return <Card style={{ marginBottom: 12 }}>
    <Text style={T.h3}>{$t("app.components.ProfileThemeCard.profile_look", "Profile look")}</Text>
    <Text style={T.small}>{$t("app.components.ProfileThemeCard.hint", "Everyone who opens your Glow profile sees this.")}</Text>
    {!th ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      {row($t("app.components.ProfileThemeCard.colours", "Colours (when you have no cover photo)"), 'colour', Object.keys(COLOURS))}
      {row($t("app.components.ProfileThemeCard.name_font", "Name"), 'font', FONTS)}
      {row($t("app.components.ProfileThemeCard.drops", "Drops"), 'layout', LAYOUTS)}
      {row($t("app.components.ProfileThemeCard.frame", "Photo frame"), 'frame', FRAMES)}</>}
  </Card>;
}
