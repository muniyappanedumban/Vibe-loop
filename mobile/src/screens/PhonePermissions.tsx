// Phone permissions (features.phonePermissions, OFF): one page that shows what LoopVib may use on this phone, why, and the way to the phone's settings. Opened from Control Room → Look & accessibility.
import { t as $t } from '../lib/config';
import React, { useCallback, useState } from 'react';
import { Linking, Platform, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Btn, Header, NotReady, Row, Screen, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { useConfig } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { PERM_KINDS, PERM_WORDS, needsSettings, orderPerms, permLine, type PermKind, type PermState } from '../lib/phonePermissions';

const useOn = () => useConfig(s => (s.cfg.features as any).phonePermissions === true);
/** The way in, in Control Room. Only while the admin has it on. */
export function PhonePermissionsRow({ navigation }: any) {
  return useOn() ? <Row icon="shield" title={$t('app.screens.PhonePermissions.title', 'Phone permissions')} sub={$t('app.screens.PhonePermissions.sub', 'What LoopVib may use on this phone, and why')} onPress={() => navigation.navigate('PhonePermissions')} /> : null;
}

/** Ask the phone, never the person: read-only status of each permission. A missing module or the web means `null`. */
async function ask(kind: PermKind): Promise<PermState | null> {
  if (Platform.OS === 'web') return null;
  try {
    const get = async (): Promise<any> => {
      if (kind === 'camera') return (await import('expo-camera')).Camera.getCameraPermissionsAsync();
      if (kind === 'mic') return (await import('expo-camera')).Camera.getMicrophonePermissionsAsync();
      if (kind === 'notifications') return (await import('expo-notifications')).getPermissionsAsync();
      if (kind === 'location') return (await import('expo-location')).getForegroundPermissionsAsync();
      if (kind === 'photos') return (await import('expo-media-library')).getPermissionsAsync();
      return (await import('expo-contacts')).getPermissionsAsync();
    };
    const r = await get(); if (!r || !r.status) return null;
    return { status: r.status === 'granted' ? 'granted' : r.status === 'undetermined' ? 'undetermined' : 'denied', canAskAgain: r.canAskAgain };
  } catch { return null; }
}

export function PhonePermissions() {
  const on = useOn(); const [states, setStates] = useState<Partial<Record<PermKind, PermState | null>>>({}); const [asked, setAsked] = useState(false);
  const load = useCallback(() => { let live = true; Promise.all(PERM_KINDS.map(async k => [k, await ask(k)] as const)).then(rows => { if (live) { setStates(Object.fromEntries(rows)); setAsked(true); } }); return () => { live = false; }; }, []);
  useFocusEffect(load);      // back from the phone's settings: read again
  if (!on) return <Screen><Header title={$t('app.screens.PhonePermissions.title', 'Phone permissions')} /><NotReady always feature="Phone permissions" why="LoopVib hasn't turned this on yet." /></Screen>;
  const tone: Record<string, [string, string]> = { ok: [C.mint, C.mintSoft], off: [C.danger, C.dangerSoft], ask: [C.warn, C.warnSoft], none: [C.inkSoft, C.surface] };
  return (
    <Screen>
      <Header title={$t('app.screens.PhonePermissions.title', 'Phone permissions')} sub={$t('app.screens.PhonePermissions.sub', 'What LoopVib may use on this phone, and why')} />
      <Card><Text style={T.small}>{$t('app.screens.PhonePermissions.none_needed', 'Nothing here is needed to use LoopVib. Each one is asked only when you first use that part, and you can change any of them in your phone’s settings.')}</Text></Card>
      <Card style={{ marginTop: S.md }}>
        {orderPerms(states).map(k => { const st = states[k] ?? null; const line = permLine(asked ? st : { status: 'undetermined' }); const w = PERM_WORDS[k];
          return <Row key={k} icon={w.icon as any} title={$t(`app.screens.PhonePermissions.${k}`, w.title)} sub={`${$t(`app.screens.PhonePermissions.${k}_why`, w.why)}\n${asked ? $t(`app.screens.PhonePermissions.state_${line.tone}`, line.words) : $t('app.screens.PhonePermissions.checking', 'Checking…')}`}
            right={<Tag label={asked ? (line.tone === 'ok' ? $t('app.screens.PhonePermissions.allowed', 'Allowed') : line.tone === 'off' ? $t('app.screens.PhonePermissions.off', 'Off') : line.tone === 'ask' ? $t('app.screens.PhonePermissions.not_asked', 'Not asked') : '—') : '…'} color={tone[line.tone][0]} bg={tone[line.tone][1]} />}
            onPress={asked && needsSettings(st) ? () => Linking.openSettings().catch(() => {}) : undefined} />; })}
      </Card>
      <View style={{ marginTop: S.md }}><Btn kind="ghost" icon="gear" title={$t('app.screens.PhonePermissions.open_settings', 'Open my phone’s settings')} onPress={() => Linking.openSettings().catch(() => {})} /></View>
    </Screen>
  );
}
