import React, { useEffect, useState } from 'react';
import { View, Text, Share } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { CCard, CBtn, CInput, ct } from './ui';
import { FieldRow } from '../components/FieldRow';
import { chat } from './useChat';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { dateTime } from '../lib/locale';
import { S } from '../theme/tokens';
import { FriendCode, cleanFriendCode, friendCodeLive, friendCodeReady, showFriendCode } from '../lib/friendCode';

/** L1181 (features.friendCode, OFF): make a one-time friend code (shown only right after making it; the server has no GET), and enter someone else's. Nothing is shown while the switch is off. */
export function FriendCodeCard({ show }: { show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).friendCode === true);
  const [mine, setMine] = useState<FriendCode | null>(null); const [busy, setBusy] = useState(false); const [typed, setTyped] = useState('');
  const [active, setActive] = useState<{ active: boolean; until?: number } | null>(null);
  useEffect(() => { if (on) call<{ active: boolean; until?: number }>('GET', '/me/friend-code').then(setActive).catch(() => setActive(null)); }, [on]);
  if (!on) return null;
  const live = friendCodeLive(mine); const waiting = !live && active?.active === true && (active.until ?? 0) > Date.now(); const code = live && mine ? showFriendCode(mine.code) : '';
  const act = (p: Promise<any>, ok: string) => { setBusy(true); p.then(() => show(ok)).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const make = () => act(call<FriendCode>('POST', '/me/friend-code').then(setMine), $t('app.chat.FriendCode.made2', 'Your friend code is ready'));
  const off = () => act(call('DELETE', '/me/friend-code').then(() => { setMine(null); setActive(null); }), $t('app.chat.FriendCode.off2', 'Friend code turned off'));
  const use = () => act(call('POST', '/friend-code/use', { code: cleanFriendCode(typed) }).then(() => { setTyped(''); return chat.loadFriends(); }), $t('app.chat.FriendCode.added', 'You are now friends'));
  const share = () => Share.share({ message: $t('app.chat.FriendCode.share_text', 'Add me on LoopVib with my friend code: {code}').replace('{code}', code) }).catch(() => {});
  return (
    <CCard style={{ marginBottom: S.md, gap: S.sm }}>
      <Text style={ct.h3}>{$t('app.chat.FriendCode.title', 'My friend code')}</Text>
      {live && mine ? (<>
        <Text style={[ct.h3, { letterSpacing: 3 }]} selectable>{code}</Text>
        <Text style={ct.small}>{$t('app.chat.FriendCode.until2', 'Works once, until {when}').replace('{when}', dateTime(mine.until))}</Text>
        <Text style={ct.tiny}>{$t('app.chat.FriendCode.hidden', 'Your code is shown only right after you make it.')}</Text>
        <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
          <CBtn small kind="ghost" title={$t('app.chat.FriendCode.copy', 'Copy')} onPress={() => { Clipboard.setStringAsync(code).then(() => show($t('app.chat.FriendCode.copied', 'Copied'))); }} />
          <CBtn small kind="ghost" title={$t('app.chat.FriendCode.share', 'Share')} icon="share" onPress={share} />
        </View></>) : waiting ? (
        <Text style={ct.small}>{$t('app.chat.FriendCode.live_until', 'A code is live until {when}').replace('{when}', dateTime(active?.until ?? 0))}</Text>) : (
        <Text style={ct.small}>{$t('app.chat.FriendCode.about2', 'A code that adds you as a friend once, within 24 hours. You can turn it off any time.')}</Text>)}
      <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
        <CBtn small title={live || waiting ? $t('app.chat.FriendCode.make_new', 'Make a new code') : $t('app.chat.FriendCode.make', 'Make my code')} disabled={busy} onPress={make} />
        {live || waiting ? <CBtn small kind="coral" title={$t('app.chat.FriendCode.turn_off', 'Turn it off')} disabled={busy} onPress={off} /> : null}
      </View>
      <Text style={[ct.tiny, { marginTop: S.sm }]}>{$t('app.chat.FriendCode.enter', 'Enter a code')}</Text>
      <FieldRow>
        <View style={{ flex: 1 }}><CInput placeholder={$t('app.chat.FriendCode.placeholder', 'ABCD-EFGH')} value={typed} onChangeText={setTyped} autoCapitalize="characters" autoCorrect={false} maxLength={12} /></View>
        <CBtn title={$t('app.chat.FriendCode.add', 'Add friend')} disabled={busy || !friendCodeReady(typed)} onPress={use} />
      </FieldRow>
    </CCard>
  );
}
