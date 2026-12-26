import { sayWith } from '../../lib/sayWith';
import { vfs, vsp } from '../../theme/tokens';
import { t as $t } from '../../lib/config';
import { date, dateTime } from '../../lib/locale';
// Hush · Back up chats (EM-12-060): a passphrase-locked file saved where YOU choose (phone storage, Files, your own cloud
// drive). LoopVib never receives the file or the passphrase. Open a backup here to read it on any phone.
import React, { useState, useEffect } from 'react';
import { View, Text, Platform } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { Directory, File } from 'expo-file-system';
import { CScreen, CHeader, CCard, CBtn, CInput, CNotReady, useCToast } from '../ui';
import { CC } from '../theme';
import { BringChatRow } from './OldChats';
import { useChat, chat, Conv } from '../useChat';
import { usePart } from '../PartEnd';
import { useFeature } from '../../lib/config';
import { Ev } from '../../lib/motionEvent';
import { collect, lock, unlock, Backup, handName, MIN_PASS } from '../backup';
import { AutoPrefs, loadPrefs, savePrefs, setPass, listAuto, runAuto } from '../autoBackup';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useVault, useVaultView } from '../vault';
import { backupVaultText, opens, shownChat } from '../../lib/vaultRules';

// CAT10K M044.A02/A03/A09: last backup (when, how many chats, where you said you saved it) and an optional monthly
// reminder — all on this phone. We can't see the file, so "status" is what this phone did, not a check of the file.
const LAST = 'vl.chatBackup.last'; const REMIND = 'vl.chatBackup.remindDays';
type Last = { at: number; chats: number };
export async function backupDue(): Promise<boolean> {
  const [l, d] = await Promise.all([AsyncStorage.getItem(LAST), AsyncStorage.getItem(REMIND)]);
  const days = Number(d || 0); if (!days) return false;
  const at = l ? (JSON.parse(l) as Last).at : 0; return Date.now() - at > days * 86400_000;
}

/** Automatic daily backup on this phone (features.chatAutoBackup, OFF). Restore = open one of these files with the saved passphrase. */
function AutoCard({ convs, p1, p2, onOpen, show }: { convs: Conv[]; p1: string; p2: string; onOpen: (uri: string) => void; show: (t: string, bad?: boolean) => void }) {
  const on = useFeature('chatAutoBackup'); const msgs = useChat(s => s.msgs); const ready = useChat(s => s.parts.convs === true);
  const [p, setP] = useState<AutoPrefs | null>(null); const [files, setFiles] = useState(listAuto()); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on) loadPrefs().then(setP); }, [on]);
  if (!on || !p || Platform.OS === 'web') return null;
  const put = (n: AutoPrefs) => { setP(n); savePrefs(n).catch(() => {}); };
  const turnOn = async () => {
    if (p1.length < MIN_PASS || p1 !== p2) return show(`Type the same passphrase twice below (at least ${MIN_PASS} characters) first`, true);
    await setPass(p1); put({ ...p, on: true, lastAt: 0 }); show('Daily backup is on. The passphrase is kept in this phone’s secure store.');
  };
  const now = async () => {
    setBusy(true); try { const r = await runAuto(convs, msgs, true); setFiles(listAuto()); loadPrefs().then(setP);
      show(r === 'made' ? 'Backed up' : r === 'wait-wifi' ? 'Waiting for Wi-Fi' : r === 'offline' ? 'No connection' : r === 'empty' ? 'No chats could be read, so nothing was saved' : 'Turn it on first', r !== 'made'); }
    catch (e: any) { show(e?.message ?? $t('app.chat.screens.ChatBackup.backup_failed', 'Backup failed'), true); } finally { setBusy(false); }
  };
  return <CCard style={{ marginBottom: 12 }}>
    <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>{$t("app.chat.screens.ChatBackup.daily_backup_on_this_phone", "Daily backup on this phone")}</Text>
    <Text style={{ color: CC.inkSoft, fontSize: vfs(12), marginBottom: 8 }}>{p.on ? (p.lastAt ? `Last: ${dateTime(p.lastAt)}${p.lastNote ? ` · ${p.lastNote}` : ''}` : p.lastNote ?? $t('app.chat.screens.ChatBackup.first_backup_when_hush_next_op', 'First backup when Hush next opens')) : 'Off. Kept in the app’s own folder; the newest 7 stay. Uninstalling the app removes them.'}</Text>
    {p.on ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <CBtn small kind={p.wifiOnly ? 'aqua' : 'ghost'} title={p.wifiOnly ? 'Wi-Fi only: on' : 'Wi-Fi only: off'} onPress={() => put({ ...p, wifiOnly: !p.wifiOnly })} />
        <CBtn small kind={p.media ? 'aqua' : 'ghost'} title={p.media ? 'Include media: on' : 'Include media: off'} onPress={() => put({ ...p, media: !p.media })} />
        <CBtn small kind="ghost" title={busy ? 'Backing up…' : 'Back up now'} disabled={busy || !ready} onPress={now} />
        <CBtn small kind="ghost" title={$t("app.chat.screens.ChatBackup.turn_off", "Turn off")} onPress={() => { put({ ...p, on: false }); setPass(null).catch(() => {}); }} />
      </View>
      {files.slice(0, 7).map(f => <CBtn key={f.uri} small kind="ghost" title={`Open ${f.name.replace(/^auto-|\.vlbackup$/g, '')}`} onPress={() => onOpen(f.uri)} />)}
    </> : <CBtn small title={$t("app.chat.screens.ChatBackup.turn_on_daily_backup", "Turn on daily backup")} onPress={turnOn} />}
  </CCard>;
}

export function ChatBackup({ navigation }: any) {
  const on = useFeature('chatBackup'); const read = usePart('convs'), ready = read.got, loadErr = read.no;      // the whole list from the server: the copy on this phone may miss chats
  useEffect(() => { if (on) chat.ensure(); }, [on]);   // opened straight from Settings, before Hush: without its chats this page saved an empty file
  const all = useChat(s => s.convs); const vault = useVaultView(); const convs = all.filter(c => shownChat(vault, c.id) || (vault.ready && opens(vault, c.id))); const { toast, show } = useCToast();
  const hasPin = useVault(s => !!s.saved?.pin); const vaultText = backupVaultText(vault, hasPin);
  const [p1, setP1] = useState(''); const [p2, setP2] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const [last, setLast] = useState<Last | null>(null); const [remind, setRemind] = useState(0); const [made, setMade] = useState(0); const [missed, setMissed] = useState(0);
  useEffect(() => { AsyncStorage.getItem(LAST).then(v => v && setLast(JSON.parse(v))).catch(() => {}); AsyncStorage.getItem(REMIND).then(v => setRemind(Number(v || 0))).catch(() => {}); }, []);
  const setReminder = (d: number) => { setRemind(d); AsyncStorage.setItem(REMIND, String(d)).catch(() => {}); };
  const [openPass, setOpenPass] = useState(''); const [opened, setOpened] = useState<Backup | null>(null); const [view, setView] = useState<string | null>(null);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.ChatBackup.back_up_chats", "Back up chats")} /><CNotReady what="Chat backup is switched off" why="LoopVib hasn't turned this on yet." /></CScreen>;

  const make = async () => {
    if (p1.length < MIN_PASS) return show(`Use a passphrase of at least ${MIN_PASS} characters`, true);
    if (p1 !== p2) return show($t('app.chat.screens.ChatBackup.the_two_passphrases_are_differ', 'The two passphrases are different'), true);
    try {
      setBusy('Reading your chats…');
      if (!convs.length) throw new Error('There are no chats to back up yet.');
      const data = await collect(convs, (d, t) => setBusy(`Reading chats ${d}/${t}…`));
      if (!data.convs.length) throw new Error('Your chats could not be read. Check your connection and try again.');
      setBusy('Locking the file…');
      const text = await lock(data, p1, x => setBusy(`Locking the file… ${Math.round(x * 100)}%`));
      setBusy('Choose where to save it…');
      const dir = await Directory.pickDirectoryAsync();
      const f = dir.createFile(handName(new Date()), 'application/octet-stream'); f.write(text);
      const l = { at: Date.now(), chats: data.convs.length }; setLast(l); setMissed(data.missed ?? 0); AsyncStorage.setItem(LAST, JSON.stringify(l)).catch(() => {});
      setMade(n => n + 1); setP1(''); setP2(''); show(`Saved ${data.convs.length} ${data.convs.length === 1 ? 'chat' : 'chats'}. ${data.missed ? `${data.missed} could not be read in full, so make another backup later. ` : ''}Keep your passphrase safe — we can't recover it.`, !!data.missed);
    } catch (e: any) { if (!/cancel/i.test(e?.message ?? '')) show(e?.message ?? $t('app.chat.screens.ChatBackup.backup_failed', 'Backup failed'), true); } finally { setBusy(null); }
  };
  const open = async () => {
    const r = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true, type: '*/*' }); if (r.canceled) return;
    try { setBusy('Unlocking…'); await new Promise(x => setTimeout(x, 30)); const txt = await new File(r.assets[0].uri).text(); setOpened(await unlock(txt, openPass, x => setBusy(`Unlocking… ${Math.round(x * 100)}%`))); setOpenPass(''); }
    catch (e: any) { show(e?.message ?? $t('app.chat.screens.ChatBackup.could_not_open_the_backup', 'Could not open the backup'), true); } finally { setBusy(null); }
  };
  const openAuto = async (uri: string) => {
    try { setBusy('Unlocking…'); const pass = await require('expo-secure-store').getItemAsync('vl_chatbackup_auto_pass'); if (!pass) throw new Error('The saved passphrase is gone. Open it below with your passphrase.');
      setOpened(await unlock(await new File(uri).text(), pass, x => setBusy(`Unlocking… ${Math.round(x * 100)}%`))); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.ChatBackup.could_not_open_the_backup', 'Could not open the backup'), true); } finally { setBusy(null); }
  };
  const conv = opened?.convs.find(c => c.id === view);

  return (
    <CScreen>
      <CHeader title={$t("app.chat.screens.ChatBackup.back_up_chats", "Back up chats")} sub={$t("app.chat.screens.ChatBackup.a_locked_file_you_keep_not_stored_by_vib", "A locked file you keep — not stored by LoopVib")} />
      {!opened ? <>
        <CCard style={{ marginBottom: 12 }}>
          <Ev motionKey="hush.backup_done" kind="pop" when={made > 0} trigger={made}><Ev motionKey="hush.backup_partial" kind="wobble" when={missed > 0} trigger={missed > 0 ? made : 0}><Text style={{ color: CC.ink, fontWeight: '700' }}>{last ? `Last backup ${date(last.at)} · ${last.chats} ${last.chats === 1 ? 'chat' : 'chats'}` : 'No backup made on this phone yet'}</Text></Ev></Ev>
          <Text style={{ color: CC.inkSoft, fontSize: vfs(12) }}>{$t("app.chat.screens.ChatBackup.saved_where_you_chose_vibeloop_can_t_see", "Saved where you chose — LoopVib can't see or check the file.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{[[0, 'No reminder'], [7, 'Remind weekly'], [30, 'Remind monthly']].map(([d, l]) =>
            <CBtn key={d} small kind={remind === d ? 'aqua' : 'ghost'} title={String(l)} onPress={() => setReminder(Number(d))} />)}</View>
        </CCard>
        <AutoCard convs={convs} p1={p1} p2={p2} onOpen={openAuto} show={show} />
        <CCard style={{ marginBottom: 12 }}>
          <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>{$t("app.chat.screens.ChatBackup.make_a_backup", "Make a backup")}</Text>
          <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>{$t("app.chat.screens.ChatBackup.includes_the_text_of_your_chats_as_this_", "Includes the text of your chats as this phone shows them, with who sent what and when. Photos, videos and voice notes are listed by name only. View-once messages and Zaps are never included.")}</Text>
          {vaultText ? <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>{vaultText}</Text> : null}
          <CInput label={$t("app.chat.screens.ChatBackup.passphrase", "Passphrase")} value={p1} onChangeText={setP1} secureTextEntry autoCapitalize="none" />
          <CInput label={$t("app.chat.screens.ChatBackup.passphrase_again", "Passphrase again")} value={p2} onChangeText={setP2} secureTextEntry autoCapitalize="none" />
          <Text style={{ color: CC.inkSoft, fontSize: vfs(12), marginBottom: 8 }}>{$t("app.chat.screens.ChatBackup.if_you_forget_the_passphrase_nobody_can_", "If you forget the passphrase, nobody can open the file — not even LoopVib.")}</Text>
          <Ev motionKey="hush.backup_progress" kind="pop" when={!!busy && busy !== 'Unlocking…'} trigger={busy?.replace(/\d+/g, '')}><CBtn title={busy ?? (ready ? 'Make backup and choose where to save' : loadErr ?? $t('app.chat.screens.ChatBackup.loading_your_chats', 'Loading your chats…'))} disabled={!!busy || !ready || (vault.on && !vault.ready)} onPress={make} /></Ev>
          {loadErr ? <CBtn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={read.again} style={{ marginTop: 8 }} /> : null}
        </CCard>
        <CCard>
          <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>{$t("app.chat.screens.ChatBackup.open_a_backup", "Open a backup")}</Text>
          <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>{$t("app.chat.screens.ChatBackup.before_you_open_one_1_have_the_vlbackup_", "Before you open one: 1) have the .vlbackup file on this phone (or in Files / your drive), 2) know the passphrase you chose — we can't reset it, 3) opening only shows the chats to read here; it doesn't change your current chats.")}</Text>
          <CInput label={$t("app.chat.screens.ChatBackup.passphrase", "Passphrase")} value={openPass} onChangeText={setOpenPass} secureTextEntry autoCapitalize="none" />
          <CBtn kind="ghost" title={$t("app.chat.screens.ChatBackup.choose_backup_file", "Choose backup file")} disabled={!!busy || !openPass} onPress={open} />
        </CCard>
        <BringChatRow navigation={navigation} />
        {Platform.OS === 'web' ? <Text style={{ color: CC.inkSoft, marginTop: 8 }}>{$t("app.chat.screens.ChatBackup.saving_a_backup_works_in_the_phone_app", "Saving a backup works in the phone app.")}</Text> : null}
      </> : conv ? <>
        <CBtn small kind="ghost" title={$t("app.chat.screens.ChatBackup.back_to_chats_in_this_backup", "Back to chats in this backup")} onPress={() => setView(null)} />
        <Text style={{ color: CC.ink, fontWeight: '700', marginVertical: 8 }}>{conv.title}</Text>
        {conv.messages.map((m, i) => <View key={i} style={{ marginBottom: 6, alignSelf: m.from === 'me' ? 'flex-end' : 'flex-start', maxWidth: '85%', backgroundColor: m.from === 'me' ? CC.tealSoft : CC.surface, borderRadius: 12, padding: vsp(8) }}>
          {m.from !== 'me' ? <Text style={{ color: CC.inkSoft, fontSize: vfs(11) }}>{m.from}</Text> : null}
          <Text style={{ color: CC.ink }}>{m.text}</Text><Text style={{ color: CC.inkSoft, fontSize: vfs(10) }}>{dateTime(m.at)}</Text></View>)}
      </> : <>
        <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>{sayWith($t('app.chat.screens.ChatBackup.backup_from', "Backup from {x}"), dateTime(opened.madeAt))} · read only</Text>
        {opened.convs.map(c => <CCard key={c.id} style={{ marginBottom: 6 }} onPress={() => setView(c.id)}><Text style={{ color: CC.ink, fontWeight: '700' }}>{c.title}</Text><Text style={{ color: CC.inkSoft }}>{c.messages.length} {c.messages.length === 1 ? $t("app.chat.screens.ChatBackup.message", "message") : $t("app.chat.screens.ChatBackup.messages", "messages")}</Text></CCard>)}
        <CBtn kind="ghost" title={$t("app.chat.screens.ChatBackup.close_backup", "Close backup")} onPress={() => setOpened(null)} />
      </>}
      {toast}
    </CScreen>
  );
}

/** Chat list nudge when the reminder you set is due. Tap opens the backup screen; nothing is sent anywhere. */
export function BackupNudge({ navigation }: { navigation: any }) {
  const on = useFeature('chatBackup'); const [due, setDue] = useState(false);
  useEffect(() => { if (on) backupDue().then(setDue).catch(() => {}); }, [on]);
  const autoOn = useFeature('chatAutoBackup'); const ready = useChat(s => s.parts.convs === true); const vault = useVaultView();   // the vault's hidden chats stay out, as in the manual backup
  useEffect(() => { if (on && autoOn && ready && Platform.OS !== 'web') runAuto(useChat.getState().convs.filter(c => shownChat(vault, c.id)), useChat.getState().msgs).catch(() => {}); }, [on, autoOn, ready]);   // daily, when Hush opens
  if (!on || !due) return null;
  return <CCard style={{ marginBottom: 8 }} onPress={() => navigation.navigate('ChatBackup')}><Text style={{ color: CC.ink, fontWeight: '700' }}>{$t("app.chat.screens.ChatBackup.time_to_back_up_your_chats", "Time to back up your chats")}</Text><Text style={{ color: CC.inkSoft }}>{$t("app.chat.screens.ChatBackup.you_asked_for_a_reminder_tap_to_make_a_n", "You asked for a reminder. Tap to make a new backup.")}</Text></CCard>;
}
