// Curated 020: save the app's settings in a passphrase-locked file, and use them again on any phone (features.prefsBackup, OFF).
import { t as $t } from '../lib/config';
import React, { useRef, useState } from 'react';
import { Platform, Text } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { Directory, File } from 'expo-file-system';
import { Btn, Field, Header, NotReady, Row, Screen, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { useConfig } from '../lib/config';
import { date } from '../lib/locale';
import { scope, Scope } from '../lib/accountScope';
import { MIN_PASS } from '../chat/backup';
import { applyPrefs, makePrefsFile, openPrefsFile } from '../lib/prefsBackup';
import type { Prefs } from '../lib/prefsBackupRule';
import { C, T } from '../theme/tokens';

const useOn = () => useConfig(s => (s.cfg.features as any).prefsBackup === true);
/** The way in, in Control Room. Only while the admin has it on. */
export function SettingsBackupRow({ navigation }: any) {
  return useOn() ? <Row icon="lock" title={$t("app.screens.SettingsBackup.back_up_my_settings", "Back up my settings")} sub={$t("app.screens.SettingsBackup.a_locked_file_you_keep_looks_text_size_t", "A locked file you keep: looks, text size, tabs and favourites")} onPress={() => navigation.navigate('SettingsBackup')} /> : null;
}
export function SettingsBackup() {
  const on = useOn(); const { toast, show } = useToast(); const [busy, setBusy] = useState('');
  const [p1, setP1] = useState(''); const [p2, setP2] = useState(''); const [pass, setPass] = useState('');
  const [got, setGot] = useState<Prefs | null>(null); const mine = useRef<Scope>(scope());
  if (!on) return <Screen><Header title={$t("app.screens.SettingsBackup.back_up_my_settings", "Back up my settings")} /><NotReady always feature="Settings backup" why="LoopVib hasn't turned this on yet." /></Screen>;
  const run = async (words: string, f: () => Promise<void>) => {
    setBusy(words); await new Promise(r => setTimeout(r, 30));   // let the words show: locking keeps the phone busy for a few seconds
    try { await f(); } catch (e: any) { if (!/cancel/i.test(e?.message ?? '')) show(e?.message ?? $t('app.screens.SettingsBackup.that_didn_t_work_please_try_ag', 'That didn’t work. Please try again.'), 'err'); } finally { setBusy(''); }
  };
  const save = () => {
    if (p1.length < MIN_PASS) return show($t('app.screens.SettingsBackup.too_short', 'Use a passphrase of at least {n} characters').replace('{n}', String(MIN_PASS)), 'err');
    if (p1 !== p2) return show($t('app.screens.SettingsBackup.the_two_passphrases_are_differ', 'The two passphrases are different'), 'err');
    run($t('app.screens.SettingsBackup.locking', 'Locking the file…'), async () => {
      const text = await makePrefsFile(p1); const dir = await Directory.pickDirectoryAsync();
      dir.createFile(`loopvib-settings-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-')}.vlsettings`, 'application/octet-stream').write(text);
      setP1(''); setP2(''); show($t('app.screens.SettingsBackup.saved_keep_your_passphrase_saf', 'Saved. Keep your passphrase safe: we can’t recover it.'));
    });
  };
  const open = () => run($t('app.screens.SettingsBackup.opening', 'Opening the file…'), async () => {
    const r = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true, type: '*/*' }); if (r.canceled) return;
    const s = scope(); const p = await openPrefsFile(await new File(r.assets[0].uri).text(), pass); mine.current = s; setGot(p); setPass('');
  });
  const phone = Platform.OS !== 'web';
  return (
    <Screen>
      <Header title={$t("app.screens.SettingsBackup.back_up_my_settings", "Back up my settings")} sub={$t("app.screens.SettingsBackup.a_locked_file_you_keep_vibeloop_never_ge", "A locked file you keep. LoopVib never gets it.")} />
      {!phone ? <Card><Text style={T.body}>{$t("app.screens.SettingsBackup.settings_backup_works_in_the_phone_app", "Settings backup works in the phone app.")}</Text></Card> : got ? <Card>
        <Text style={T.h3}>{$t("app.screens.SettingsBackup.your_saved_settings", "Your saved settings")}</Text><Text style={T.small}>{date(got.madeAt)}</Text>
        <Text style={[T.small, { marginVertical: 8 }]}>{$t("app.screens.SettingsBackup.your_looks_text_size_motion_tabs_and_upl", "Your looks, text size, motion, tabs and upload quality change to the saved ones. Saved favourites are added to yours. The app restarts once.")}</Text>
        <Btn title={busy || $t('app.screens.SettingsBackup.use_these', 'Use these settings')} disabled={!!busy} onPress={() => run($t('app.screens.SettingsBackup.applying', 'Applying…'), () => applyPrefs(got, mine.current))} />
        <Btn kind="ghost" title={$t("app.screens.SettingsBackup.not_now", "Not now")} disabled={!!busy} onPress={() => setGot(null)} style={{ marginTop: 8 }} />
      </Card> : <>
        <Card style={{ marginBottom: 12 }}>
          <Text style={T.h3}>{$t("app.screens.SettingsBackup.save_my_settings", "Save my settings")}</Text>
          <Text style={[T.small, { marginVertical: 8 }]}>{$t("app.screens.SettingsBackup.includes_your_looks_text_size_motion_tab", "Includes your looks, text size, motion, tabs, upload quality and favourites. Never your chats, contacts, photos or sign-in.")}</Text>
          <Field label={$t("app.screens.SettingsBackup.passphrase", "Passphrase")} value={p1} onChangeText={setP1} secureTextEntry autoCapitalize="none" />
          <Field label={$t("app.screens.SettingsBackup.passphrase_again", "Passphrase again")} value={p2} onChangeText={setP2} secureTextEntry autoCapitalize="none" />
          <Text style={[T.small, { color: C.inkSoft, marginBottom: 8 }]}>{$t("app.screens.SettingsBackup.if_you_forget_the_passphrase_nobody_can_", "If you forget the passphrase, nobody can open the file, not even LoopVib.")}</Text>
          <Btn title={busy || $t('app.screens.SettingsBackup.save_where', 'Save and choose where')} disabled={!!busy || !p1} onPress={save} />
        </Card>
        <Card>
          <Text style={T.h3}>{$t("app.screens.SettingsBackup.use_a_saved_file", "Use a saved file")}</Text>
          <Field label={$t("app.screens.SettingsBackup.its_passphrase", "Its passphrase")} value={pass} onChangeText={setPass} secureTextEntry autoCapitalize="none" />
          <Btn kind="ghost" title={$t("app.screens.SettingsBackup.choose_the_file", "Choose the file")} disabled={!!busy || !pass} onPress={open} />
        </Card>
      </>}
      {toast}
    </Screen>
  );
}
