// Simple version, part 3 (owner, 13 Dec): the Hush "Me" tab. Photo and name, my code, people, then privacy and settings. Each row opens the
// page that already does the job; nothing here keeps its own copy of a setting. The full page comes back with "More tools".
import React from 'react';
import { View } from 'react-native';
import { online, useSession } from '../../lib/api';
import { t as $t, useConfig, useFeature } from '../../lib/config';
import { confirm } from '../../lib/dialog';
import { maySignOut } from '../../lib/maySignOut';
import { signOut } from '../../lib/sync';
import { tabAlias } from '../../lib/tabs';
import { S } from '../../theme/tokens';
import { MoreTools } from '../../components/MoreTools';
import { BusinessRow } from './Me';
import { SignInNeeded } from './Chats';
import { CAvatar, CBtn, CCard, CIconBtn, CRow, CScreen, CTop } from '../ui';
import { useChat } from '../useChat';

const K = 'app.chat.screens.MeSimple.';
export default function MeSimple({ navigation }: any) {
  const p = useChat(s => s.profile); const asked = useChat(s => s.incoming.length); const sess = useSession(); const full = useFeature('hushSettings'); const help = useConfig(s => s.cfg.screens?.ContentHub !== false);
  if (!online()) return <SignInNeeded navigation={navigation} />;
  const me = sess.accounts.find(a => a.id === sess.activeId); const go = (r: string, params?: any) => () => navigation.navigate(r, params); const name = p?.name ?? me?.name ?? '';
  const out = async () => {
    if (!(await confirm({ title: $t(K + 'sign_out_ask', 'Sign out of this account?'), ok: $t(K + 'sign_out', 'Sign out'), destructive: true })) || !(await maySignOut())) return;
    await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'ChatMain' : 'SignIn' }] });
  };
  return (
    <CScreen>
      <CTop title={$t(K + 'me', 'Me')} />
      <CCard style={{ marginBottom: S.lg }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
          <CAvatar name={name} h={me?.hue ?? 180} size={64} uri={p?.avatar_chat ?? p?.avatar_social} />
          <View style={{ flex: 1 }}><CRow title={name} sub={[p?.handle ?? me?.handle, p?.chat_bio].filter(Boolean).join(' · ')} onPress={go('EditProfile', { module: 'chat' })} /></View>
          <CIconBtn size={44} name="qr" label={$t(K + 'my_code', 'My code')} onPress={go('MyCode')} />
        </View>
      </CCard>
      <BusinessRow navigation={navigation} />
      <CCard style={{ marginBottom: S.lg }}>
        <CRow icon="friends" title={$t(K + 'people', 'People')} sub={asked ? `${asked} ${$t(K + 'want_to_connect', 'waiting for your answer')}` : undefined} onPress={go(tabAlias('Friends'))} />
        <CRow icon="star" title={$t(K + 'starred', 'Starred messages')} onPress={go('Starred')} />
        <CRow icon="switch" title={$t(K + 'accounts', 'Accounts')} onPress={go('Accounts')} />
      </CCard>
      <CCard style={{ marginBottom: S.lg }}>
        {full ? <>
          <CRow icon="shield" title={$t(K + 'privacy', 'Privacy')} sub={$t(K + 'privacy_sub', 'Who can message or call you, last seen, read ticks')} onPress={go('HushPrivacy')} />
          <CRow icon="lock" title={$t(K + 'security', 'Security')} onPress={go('HushSecurity')} />
          <CRow icon="bell" title={$t(K + 'notifications', 'Notifications')} onPress={go('HushNotifications')} />
          <CRow icon="chats" title={$t(K + 'chats', 'Chats')} sub={$t(K + 'chats_sub', 'Text size, background, backup')} onPress={go('HushChats')} />
          <CRow icon="folder" title={$t(K + 'storage', 'Storage and data')} onPress={go('HushStorage')} />
          <CRow icon="gear" title={$t(K + 'all_settings', 'All settings')} onPress={go('HushSettings')} />
        </> : <CRow icon="lock" title={$t(K + 'security', 'Security')} onPress={go('ChatSecurity')} />}
        {help ? <CRow icon="user" title={$t(K + 'help', 'Help')} onPress={go('ContentHub', { module: 'hush' })} /> : null}
      </CCard>
      <MoreTools />
      <CBtn kind="ghost" title={$t(K + 'sign_out', 'Sign out')} onPress={() => { out().catch(() => {}); }} />
    </CScreen>
  );
}
