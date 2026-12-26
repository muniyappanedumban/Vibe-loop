// V7-CHAT: everything shared in one Hush chat — Photos & videos (grid + viewer), Files, Links. Newest first, pages back.
import { vfs } from '../../theme/tokens';
import { SmallPic } from '../../components/SmallPic';
import { confirm } from '../../lib/dialog';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { openLinkSafely } from '../../lib/linkSafety';
import React, { useEffect, useState } from 'react';
import { withVault } from '../../components/VaultGate';
import { Skeleton } from '../../lib/motion';
import { View, Text, Pressable, Linking, ActivityIndicator } from 'react-native';
import { useFeature, useSwitch } from '../../lib/config';
import { PhotoTunnel } from '../../components/engines/LiveReal';
import { TowerDoor } from '../../components/engines/live27/play';
import { photosOf } from '../../lib/liveReal';
import { Ev } from '../../lib/motionEvent';
import { CScreen, CHeader, CCard, CRow, CSegmented, CInput, ct, when } from '../ui';
import { useCatalogOn, itemId } from '../../lib/catalog10k';
import { Again } from '../Again';
import { CC } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { chat, useChat } from '../useChat';
import { absUrl, useMediaViewer } from '../media';
import { mediaKindOf } from '../../lib/mediaFile';

type Kind = 'media' | 'files' | 'links';
const size = (b?: number) => (!b ? '' : b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

const Page = ({ inside, children }: { inside: boolean; children: React.ReactNode }) => (inside ? <View>{children}</View> : <CScreen>{children}</CScreen>);
function ChatMediaScreen({ route, navigation }: any) {
  const repostOn = useFeature('hushToGlow');  // #368 owner's own Hush media → Glow (explicit, never automatic)
  const id: string = route?.params?.id; const title: string = route?.params?.title ?? $t('app.chat.screens.ChatMedia.chat', 'Chat');
  const inside = route?.params?.inside as Kind | undefined;      // shown inside a person's page (HushPerson): that page has the title and the tabs
  const [picked, setKind] = useState<Kind>('media'); const kind = inside ?? picked; const [items, setItems] = useState<any[]>([]); const [next, setNext] = useState<number | null>(null);
  const members = useChat(s => s.convs.find(c => c.id === id)?.members);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const { open, viewer } = useMediaViewer(); const tunnelOn = useSwitch('photoTunnel'), [fly, setFly] = useState(false); useEffect(() => setFly(false), [kind, id]); const shots = tunnelOn && kind === 'media' ? photosOf(items).map(p => ({ ...p, url: absUrl(p.url) })) : [];
  const load = (before?: number | null) => { setBusy(true); setErr(null);
    chat.convMedia(id, kind, before).then(r => { setItems(x => (before ? [...x, ...r.items] : r.items)); setNext(r.next); }).catch(e => setErr(e.message ?? $t('app.chat.screens.ChatMedia.could_not_load', 'Could not load'))).finally(() => setBusy(false)); };
  usePulled(() => load(null));
  useEffect(() => { setItems([]); setQ(''); load(null); }, [kind, id]);
  // CAT10K M052.A05: filter the loaded files by name (links by address). Loads more pages as you scroll, as before.
  const findOn = useCatalogOn(itemId(52, 5, 1), 'hush'); const [q, setQ] = useState('');
  const k = q.trim().toLowerCase();
  const shown = !k ? items : items.filter(x => kind === 'files' ? String(x.attachment?.name ?? '').toLowerCase().includes(k) : (x.links ?? []).some((l: string) => l.toLowerCase().includes(k)));
  return (
    <View style={inside ? undefined : { flex: 1 }}><Page inside={!!inside}>
      {inside ? null : <><CHeader title={$t("app.chat.screens.ChatMedia.media_files_links", "Media, files & links")} sub={title} />
      <Ev motionKey="hush.r72_hush_media_private_media_grid_segment" kind="slide" trigger={kind}><CSegmented options={[{ key: 'media', label: 'Media' }, { key: 'files', label: 'Files' }, { key: 'links', label: 'Links' }]} value={kind} onChange={setKind} style={{ marginBottom: 14 }} /></Ev></>}
      {err ? <Again text={err} onPress={() => load(items.length ? next : null)} /> : null}
      {findOn && kind !== 'media' ? <CInput placeholder={kind === 'files' ? 'Find a file by name' : 'Find a link'} value={q} onChangeText={setQ} accessibilityLabel={kind === 'files' ? 'Find a file by name' : 'Find a link'} /> : null}
      {shots.length >= 4 ? <Pressable onPress={() => setFly(x => !x)} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: CC.teal, fontWeight: '700' }}>{fly ? $t('app.chat.screens.ChatMedia.grid', 'Back to the grid') : $t('app.chat.screens.ChatMedia.fly', 'Fly through these photos')}</Text></Pressable> : null}
      {kind === 'media' ? <TowerDoor key={id} items={items} nameOf={u => (u === 'me' ? $t('app.chat.screens.ChatMedia.you', 'You') : members?.find(m => m.id === u)?.name ?? '')} /> : null}
      {fly && shots.length >= 4 ? <PhotoTunnel photos={shots} /> : kind === 'media' ? (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 4 }}>
          {items.map(x => { const a = x.attachment ?? {}; const vid = a.kind === 'video' || String(a.mime ?? '').startsWith('video/'); return (
            <Pressable key={x.id} onPress={() => open({ uri: absUrl(a.url), kind: vid ? 'video' : 'image', caption: x.caption || undefined })} onLongPress={x.from === 'me' && x.kind !== 'snap' && repostOn ? () => repostToGlow(navigation, a.url, vid ? 'video' : 'image') : undefined} accessibilityRole="button" accessibilityLabel={`${vid ? 'Video' : 'Photo'} from ${when(x.at)}`} style={{ width: '32.5%', aspectRatio: 1, borderRadius: 10, overflow: 'hidden', backgroundColor: '#0B1F24' }}>
              {vid ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="video" size={26} color="#fff" />{a.durationSec ? <Text style={{ color: '#fff', fontSize: vfs(11), fontWeight: '700', marginTop: 4 }}>{Math.round(a.durationSec)}s</Text> : null}</View>
                : <SmallPic uri={absUrl(a.url)} side={130} style={{ width: '100%', height: '100%' }} resizeMode="cover" />}
            </Pressable>); })}
        </View>
      ) : (
        <CCard>
          {shown.map(x => kind === 'files'
            ? <CRow key={x.id} icon="folder" title={x.attachment?.name ?? $t('app.chat.screens.ChatMedia.file', 'File')} sub={[size(x.attachment?.size), when(x.at), x.from === 'me' ? 'You' : null].filter(Boolean).join(' · ')} onPress={() => { const u = x.attachment?.url; if (!u) return; const mk = mediaKindOf(x.attachment?.name, x.attachment?.mime); if (mk) return open({ uri: u, kind: mk });  /* the raw address: the viewer shows it the way the bubble does */ Linking.openURL(absUrl(u)).catch(() => {}); }} />
            : x.links.map((l: string, i: number) => <CRow key={x.id + i} icon="link" title={l.replace(/^https?:\/\//, '').slice(0, 48)} sub={`${when(x.at)} · ${x.from === 'me' ? 'You' : 'Shared'}`} onPress={() => openLinkSafely(l)} />))}
          {!shown.length && !busy && !err ? <Text style={ct.small}>{k ? `Nothing matches “${q.trim()}” in what's loaded${next ? ' — tap Load older to look further back' : ''}.` : $t("app.chat.screens.ChatMedia.nothing_here_yet", "Nothing here yet.")}</Text> : null}
        </CCard>)}
      {kind === 'media' && !items.length && !busy && !err ? <Text style={[ct.small, { marginTop: 8 }]}>{$t("app.chat.screens.ChatMedia.photos_and_videos_you_share_in_this_chat", "Photos and videos you share in this chat show up here.")}</Text> : null}
      {busy ? <View style={{ flexDirection: 'row', gap: 4, marginTop: 4 }}>{[0, 1, 2].map(k => <Skeleton key={k} w="32.5%" h={110} r={10} />)}</View> : next ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => load(next)} style={{ marginTop: 14, alignSelf: 'center' }} accessibilityRole="button"><Text style={{ color: CC.teal, fontWeight: '700' }}>{$t("app.chat.screens.ChatMedia.load_older", "Load older")}</Text></Pressable> : null}
      <Text style={[ct.small, { marginTop: 16 }]}>{$t("app.chat.screens.ChatMedia.end_to_end_encrypted_messages_aren_t_lis", "End-to-end encrypted messages aren't listed here — only your devices can read them.")}</Text>
    </Page>{viewer}</View>
  );
}
export const ChatMedia = withVault('ChatMedia', ChatMediaScreen);

/** #368: your OWN photo/video from Hush becomes a public Glow Drop only when you confirm. Others' media can't be picked here
 *  (and the server refuses to make anyone else's chat file public). Snaps are never offered. */
function repostToGlow(navigation: any, url: string, kind: 'image' | 'video') {
  const go = () => navigation.navigate('NewPost', { fromHush: { url, kind } });
  const msg = 'This makes a public copy in Glow (and on the LoopVib website if public). The chat itself stays private.';
  confirm({ title: 'Post to Glow?', message: msg, ok: 'Continue' }).then(yes => { if (yes) go(); });
}
