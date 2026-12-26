import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Linking } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { CCard, CBtn, ct, when } from './ui';
import { LoadState } from '../components/UI';
import { ChatIcon } from './ChatIcon';
import { CC } from './theme';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig, useLimit } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { S } from '../theme/tokens';
import { TownFile, fileProblem, fileSizeLabel, canRemoveFile } from '../lib/townFiles';
import { mediaKindOf } from '../lib/mediaFile';
import { useMediaViewer } from './media';

/** L1246 Town file library (features.townFiles, OFF): members share documents into the Hood; open, remove your own (owner and admins: any). */
export function TownFilesCard({ tid, role, show }: { tid: string; role: string | null; show: (m: string, err?: boolean) => void }) {
  const { open: openMedia, viewer } = useMediaViewer();
  const on = useConfig(x => (x.cfg.features as any).townFiles === true);
  const maxMb = useLimit('townFileMaxMb', 25);
  const [items, setItems] = useState<TownFile[]>([]); const [got, setGot] = useState(false), [err, setErr] = useState<string | null>(null); const [next, setNext] = useState<number | null>(null); const [any, setAny] = useState(false); const [busy, setBusy] = useState(false);
  const load = (before?: number) => call<any>('GET', `/towns/${tid}/files${before ? `?before=${before}` : ''}`)
    .then(r => { setItems(h => (before ? [...h, ...r.items.filter((x: TownFile) => !h.some(y => y.id === x.id))] : r.items)); setNext(r.next); setAny(r.canRemoveAny); setGot(true); setErr(null); }).catch(e => (before ? show(e.message, true) : setErr(e.message)));
  useEffect(() => { setItems([]); setNext(null); setGot(false); setErr(null); if (on && role) load(); }, [on, tid, role]);
  if (!on || !role) return null;
  const share = async () => {
    const r = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true }); const a = r.assets?.[0]; if (r.canceled || !a) return;
    const why = fileProblem({ name: a.name, size: a.size }, maxMb);
    if (why) return show(why === 'type' ? $t('app.chat.TownFiles.bad_type', 'This type of file can’t be shared here') : $t('app.chat.TownFiles.too_big', 'Files must be {n} MB or smaller').replace('{n}', String(maxMb)), true);
    setBusy(true);
    try { const up = await uploadMedia(a.uri, a.mimeType ?? 'application/octet-stream', a.name); await call('POST', `/towns/${tid}/files`, { url: up.url, name: a.name }); await load(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); }
  };
  // a picture or video opens in the app's own viewer (owner order 7 Dec); other files still open outside
  const open = (f: TownFile) => call<{ url: string }>('GET', `/towns/${tid}/files/${f.id}`).then(r => { const u = r.url.startsWith('/') ? useSession.getState().apiUrl + r.url : r.url; const mk = mediaKindOf(f.name); return mk ? openMedia({ uri: r.url, kind: mk }) : Linking.openURL(u);  /* media: the raw address, as the bubbles use it */ }).catch(e => show(e.message, true));
  return (<>
    <CCard style={{ marginBottom: S.md, gap: S.sm }}>
      <Text style={ct.h3}>{$t('app.chat.TownFiles.title', 'Files')}</Text>
      {err || !got ? <LoadState loading={!err} err={err} onRetry={() => { setErr(null); load(); }} /> : !items.length ? <Text style={ct.small}>{$t('app.chat.TownFiles.empty', 'No files shared yet.')}</Text> : null}
      {items.map(f => (
        <View key={f.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
          <Pressable style={{ flex: 1 }} accessibilityRole="button" accessibilityLabel={$t('app.chat.TownFiles.open', 'Open {name}').replace('{name}', f.name)} onPress={() => open(f)}>
            <Text style={{ fontWeight: '700', color: CC.ink }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{f.name}</Text>
            <Text style={ct.small}>{`${fileSizeLabel(f.size || 0)} · ${f.by?.name ?? ''} · ${when(f.at)}`}</Text>
          </Pressable>
          {canRemoveFile(f, any) ? <Pressable accessibilityRole="button" accessibilityLabel={$t('app.chat.TownFiles.remove', 'Remove file')} hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} onPress={() => call('DELETE', `/towns/${tid}/files/${f.id}`).then(() => setItems(h => h.filter(x => x.id !== f.id))).catch(e => show(e.message, true))}><ChatIcon name="close" size={14} color={CC.inkSoft} /></Pressable> : null}
        </View>))}
      {next ? <CBtn small kind="ghost" title={$t('app.chat.TownMedia.more', 'Show more')} onPress={() => load(next)} /> : null}
      <CBtn small disabled={busy} title={$t('app.chat.TownFiles.share', 'Share a file')} onPress={share} />
    </CCard>
    {viewer}</>
  );
}
