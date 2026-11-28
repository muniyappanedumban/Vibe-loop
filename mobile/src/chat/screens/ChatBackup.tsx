// Hush · Back up chats (EM-12-060): a passphrase-locked file saved where YOU choose (phone storage, Files, your own cloud
// drive). VibeLoop never receives the file or the passphrase. Open a backup here to read it on any phone.
import React, { useState } from 'react';
import { View, Text, Platform } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { Directory, File } from 'expo-file-system';
import { CScreen, CHeader, CCard, CBtn, CInput, CNotReady, useCToast } from '../ui';
import { CC } from '../theme';
import { useChat } from '../useChat';
import { useFeature } from '../../lib/config';
import { collect, lock, unlock, Backup } from '../backup';

export function ChatBackup({ navigation }: any) {
  const on = useFeature('chatBackup'); const convs = useChat(s => s.convs); const { toast, show } = useCToast();
  const [p1, setP1] = useState(''); const [p2, setP2] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const [openPass, setOpenPass] = useState(''); const [opened, setOpened] = useState<Backup | null>(null); const [view, setView] = useState<string | null>(null);
  if (!on) return <CScreen><CHeader title="Back up chats" /><CNotReady what="Chat backup is switched off" why="VibeLoop hasn't turned this on yet." /></CScreen>;

  const make = async () => {
    if (p1.length < 8) return show('Use a passphrase of at least 8 characters', true);
    if (p1 !== p2) return show('The two passphrases are different', true);
    try {
      setBusy('Reading your chats…');
      const data = await collect(convs, (d, t) => setBusy(`Reading chats ${d}/${t}…`));
      setBusy('Locking the file…'); await new Promise(r => setTimeout(r, 30));
      const text = lock(data, p1);
      setBusy('Choose where to save it…');
      const dir = await Directory.pickDirectoryAsync();
      const f = dir.createFile(`hush-backup-${new Date().toISOString().slice(0, 10)}.vlbackup`, 'application/octet-stream'); f.write(text);
      setP1(''); setP2(''); show(`Saved ${data.convs.length} chats. Keep your passphrase safe — we can't recover it.`);
    } catch (e: any) { if (!/cancel/i.test(e?.message ?? '')) show(e?.message ?? 'Backup failed', true); } finally { setBusy(null); }
  };
  const open = async () => {
    const r = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true, type: '*/*' }); if (r.canceled) return;
    try { setBusy('Unlocking…'); await new Promise(x => setTimeout(x, 30)); const txt = await new File(r.assets[0].uri).text(); setOpened(unlock(txt, openPass)); setOpenPass(''); }
    catch (e: any) { show(e?.message ?? 'Could not open the backup', true); } finally { setBusy(null); }
  };
  const conv = opened?.convs.find(c => c.id === view);

  return (
    <CScreen>
      <CHeader title="Back up chats" sub="A locked file you keep — not stored by VibeLoop" />
      {!opened ? <>
        <CCard style={{ marginBottom: 12 }}>
          <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>Make a backup</Text>
          <Text style={{ color: CC.inkSoft, marginBottom: 8 }}>Includes the text of your chats as this phone shows them, with who sent what and when. Photos, videos and voice notes are listed by name only. View-once messages and Zaps are never included.</Text>
          <CInput label="Passphrase" value={p1} onChangeText={setP1} secureTextEntry autoCapitalize="none" />
          <CInput label="Passphrase again" value={p2} onChangeText={setP2} secureTextEntry autoCapitalize="none" />
          <Text style={{ color: CC.inkSoft, fontSize: 12, marginBottom: 8 }}>If you forget the passphrase, nobody can open the file — not even VibeLoop.</Text>
          <CBtn title={busy ?? 'Make backup and choose where to save'} disabled={!!busy} onPress={make} />
        </CCard>
        <CCard>
          <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 6 }}>Open a backup</Text>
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
