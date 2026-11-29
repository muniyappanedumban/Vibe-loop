// Hush · Back up chats (EM-12-060): a passphrase-locked file saved where YOU choose (phone storage, Files, your own cloud
// drive). VibeLoop never receives the file or the passphrase. Open a backup here to read it on any phone.
import React, { useState, useEffect } from 'react';
import { View, Text, Platform } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { Directory, File } from 'expo-file-system';
import { CScreen, CHeader, CCard, CBtn, CInput, CNotReady, useCToast } from '../ui';
import { CC } from '../theme';
import { useChat } from '../useChat';
import { useFeature } from '../../lib/config';
import { collect, lock, unlock, Backup, MIN_PASS } from '../backup';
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

export function ChatBackup({ navigation }: any) {
  const on = useFeature('chatBackup'); const all = useChat(s => s.convs); const vault = useVaultView(); const convs = all.filter(c => shownChat(vault, c.id) || (vault.ready && opens(vault, c.id))); const { toast, show } = useCToast();
  const hasPin = useVault(s => !!s.saved?.pin); const vaultText = backupVaultText(vault, hasPin);
  const [p1, setP1] = useState(''); const [p2, setP2] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const [last, setLast] = useState<Last | null>(null); const [remind, setRemind] = useState(0);
  useEffect(() => { AsyncStorage.getItem(LAST).then(v => v && setLast(JSON.parse(v))).catch(() => {}); AsyncStorage.getItem(REMIND).then(v => setRemind(Number(v || 0))).catch(() => {}); }, []);
  const setReminder = (d: number) => { setRemind(d); AsyncStorage.setItem(REMIND, String(d)).catch(() => {}); };
  const [openPass, setOpenPass] = useState(''); const [opened, setOpened] = useState<Backup | null>(null); const [view, setView] = useState<string | null>(null);
  if (!on) return <CScreen><CHeader title="Back up chats" /><CNotReady what="Chat backup is switched off" why="VibeLoop hasn't turned this on yet." /></CScreen>;

  const make = async () => {
    if (p1.length < MIN_PASS) return show(`Use a passphrase of at least ${MIN_PASS} characters`, true);
    if (p1 !== p2) return show('The two passphrases are different', true);
    try {
      setBusy('Reading your chats…');
      const data = await collect(convs, (d, t) => setBusy(`Reading chats ${d}/${t}…`));
      setBusy('Locking the file… (a few seconds)');
      const text = await lock(data, p1);
      setBusy('Choose where to save it…');
      const dir = await Directory.pickDirectoryAsync();
      const f = dir.createFile(`hush-backup-${new Date().toISOString().slice(0, 10)}.vlbackup`, 'application/octet-stream'); f.write(text);
      const l = { at: Date.now(), chats: data.convs.length }; setLast(l); AsyncStorage.setItem(LAST, JSON.stringify(l)).catch(() => {});
      setP1(''); setP2(''); show(`Saved ${data.convs.length} chats. Keep your passphrase safe — we can't recover it.`);
    } catch (e: any) { if (!/cancel/i.test(e?.message ?? '')) show(e?.message ?? 'Backup failed', true); } finally { setBusy(null); }
  };
  const open = async () => {
    const r = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true, type: '*/*' }); if (r.canceled) return;
    try { setBusy('Unlocking…'); await new Promise(x => setTimeout(x, 30)); const txt = await new File(r.assets[0].uri).text(); setOpened(await unlock(txt, openPass)); setOpenPass(''); }
    catch (e: any) { show(e?.message ?? 'Could not open the backup', true); } finally { setBusy(null); }
  };
  const conv = opened?.convs.find(c => c.id === view);

  return (
    <CScreen>
      <CHeader title="Back up chats" sub="A locked file you keep — not stored by VibeLoop" />
      {!opened ? <>
        <CCard style={{ marginBottom: 12 }}>
          <Text style={{ color: CC.ink, fontWeight: '700' }}>{last ? `Last backup ${new Date(last.at).toLocaleDateString()} · ${last.chats} chats` : 'No backup made on this phone yet'}</Text>
          <Text style={{ color: CC.inkSoft, fontSize: 12 }}>Saved where you chose — VibeLoop can't see or check the file.</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{[[0, 'No reminder'], [7, 'Remind weekly'], [30, 'Remind monthly']].map(([d, l]) =>
            <CBtn key={d} small kind={remind === d ? 'aqua' : 'ghost'} title={String(l)} onPress={() => setReminder(Number(d))} />)}</View>
        </CCard>
        <CCard style={{ marginBottom: 12 }}>
          <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>Make a backup</Text>
          <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>Includes the text of your chats as this phone shows them, with who sent what and when. Photos, videos and voice notes are listed by name only. View-once messages and Zaps are never included.</Text>
          {vaultText ? <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>{vaultText}</Text> : null}
          <CInput label="Passphrase" value={p1} onChangeText={setP1} secureTextEntry autoCapitalize="none" />
          <CInput label="Passphrase again" value={p2} onChangeText={setP2} secureTextEntry autoCapitalize="none" />
          <Text style={{ color: CC.inkSoft, fontSize: 12, marginBottom: 8 }}>If you forget the passphrase, nobody can open the file — not even VibeLoop.</Text>
          <CBtn title={busy ?? 'Make backup and choose where to save'} disabled={!!busy || (vault.on && !vault.ready)} onPress={make} />
        </CCard>
        <CCard>
          <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>Open a backup</Text>
          <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>Before you open one: 1) have the .vlbackup file on this phone (or in Files / your drive), 2) know the passphrase you chose — we can't reset it, 3) opening only shows the chats to read here; it doesn't change your current chats.</Text>
          <CInput label="Passphrase" value={openPass} onChangeText={setOpenPass} secureTextEntry autoCapitalize="none" />
          <CBtn kind="ghost" title="Choose backup file" disabled={!!busy || !openPass} onPress={open} />
        </CCard>
        {Platform.OS === 'web' ? <Text style={{ color: CC.inkSoft, marginTop: 8 }}>Saving a backup works in the phone app.</Text> : null}
      </> : conv ? <>
        <CBtn small kind="ghost" title="Back to chats in this backup" onPress={() => setView(null)} />
        <Text style={{ color: CC.ink, fontWeight: '700', marginVertical: 8 }}>{conv.title}</Text>
        {conv.messages.map((m, i) => <View key={i} style={{ marginBottom: 6, alignSelf: m.from === 'me' ? 'flex-end' : 'flex-start', maxWidth: '85%', backgroundColor: m.from === 'me' ? CC.tealSoft : CC.surface, borderRadius: 12, padding: 8 }}>
          {m.from !== 'me' ? <Text style={{ color: CC.inkSoft, fontSize: 11 }}>{m.from}</Text> : null}
          <Text style={{ color: CC.ink }}>{m.text}</Text><Text style={{ color: CC.inkSoft, fontSize: 10 }}>{new Date(m.at).toLocaleString()}</Text></View>)}
      </> : <>
        <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>Backup from {new Date(opened.madeAt).toLocaleString()} · read only</Text>
        {opened.convs.map(c => <CCard key={c.id} style={{ marginBottom: 6 }} onPress={() => setView(c.id)}><Text style={{ color: CC.ink, fontWeight: '700' }}>{c.title}</Text><Text style={{ color: CC.inkSoft }}>{c.messages.length} messages</Text></CCard>)}
        <CBtn kind="ghost" title="Close backup" onPress={() => setOpened(null)} />
      </>}
      {toast}
    </CScreen>
  );
}

/** Chat list nudge when the reminder you set is due. Tap opens the backup screen; nothing is sent anywhere. */
export function BackupNudge({ navigation }: { navigation: any }) {
  const on = useFeature('chatBackup'); const [due, setDue] = useState(false);
  useEffect(() => { if (on) backupDue().then(setDue).catch(() => {}); }, [on]);
  if (!on || !due) return null;
  return <CCard style={{ marginBottom: 8 }} onPress={() => navigation.navigate('ChatBackup')}><Text style={{ color: CC.ink, fontWeight: '700' }}>Time to back up your chats</Text><Text style={{ color: CC.inkSoft }}>You asked for a reminder. Tap to make a new backup.</Text></CCard>;
}
