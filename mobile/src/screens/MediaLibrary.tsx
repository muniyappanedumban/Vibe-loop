// R179 Media Library (features.mediaLibrary, OFF; the route is opt-in in lib/sectionSwitches.ts): what you made, received in chats,
// saved and downloaded, in one place, filtered by photos / videos / documents, with an in-app preview (pictures here, videos in the
// one player). Server: GET /me/media-library (created, received), /me/library/saved (saved Drops); downloads are this phone's list.
// Plain styling: restyled to the approved prototype.
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { useShallow } from 'zustand/react/shallow';
import { FlatList, Image, Pressable, Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { Header, Screen, Chip, Btn, LoadState } from '../components/UI';
import { Icon } from '../components/Icon';
import { MediaPlayer } from '../components/MediaPlayer';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { showUrl } from '../lib/showUrl';
import { picture } from '../lib/picture';
import { useDownloads, queueOf, downloads } from '../lib/downloads';
import { sectionOn } from '../lib/sectionSwitches';
import { titleOf, type Item } from '../lib/playing';
import { play } from '../lib/playingNow';
import { useNavigation } from '@react-navigation/native';
import { MoreButton, useLater } from '../components/ShowMore';
import { onlyNew } from '../lib/nextPart';
import { C, S, T } from '../theme/tokens';

type Section = 'created' | 'received' | 'saved' | 'downloads';
type Kind = 'all' | 'image' | 'video' | 'file';
type Media = { id: string; url: string; kind: string; name?: string | null; from?: string };

const abs = (u: string) => (u.startsWith('/') ? useSession.getState().apiUrl + u : u);
const pic = (u: string, side: number) => ({ uri: picture(showUrl(u) ?? u, side) });      // the address that opens for this person (`view` in the answer); a picture needs {uri}

/** A video or sound in the player that stays while other pages are used; false = that player is off, or this is a picture or a document. */
const asItem = (m: Media): Item => ({ key: 'lib:' + m.id, uri: abs(m.url), title: titleOf(m.name ?? '') || $t("app.screens.MediaLibrary.videos", "Videos"), kind: m.kind === 'audio' ? 'audio' : 'video' });
const playable = (m: Media) => !!m.url && (m.kind === 'video' || m.kind === 'audio');
const playOne = (m: Media, list: Media[]) => playable(m) && play(asItem(m), list.filter(playable).map(asItem));

/** One file, shown inside the app: a picture here, a video or sound in the one player. Also for a file this phone downloaded. */
export function MediaPreview({ open, title, onClose }: { open: Media | null; title: string; onClose: () => void }) {
  const playerOn = useConfig(c => (c.cfg.features as any).inAppPlayer === true);
  return <MoModal visible={!!open} animationType="slide" onRequestClose={onClose}>
    <Screen><Header title={open?.name ?? title} />
      {(open?.kind === 'video' || open?.kind === 'audio') && playerOn ? <MediaPlayer source={{ uri: abs(open.url) }} onClose={onClose} />
        : open?.kind === 'image' ? <Image source={pic(open.url, 430)} style={{ width: '100%', aspectRatio: 1 }} resizeMode="contain" />
        : <Text style={T.small}>{$t("app.screens.MediaLibrary.no_preview", "No preview for this file here.")}</Text>}
      {open?.from ? <Text style={T.small}>{$t("app.screens.MediaLibrary.from", "From")} @{open.from}</Text> : null}
      <Btn kind="ghost" title={$t("app.screens.MediaLibrary.close", "Close")} onPress={onClose} />
    </Screen>
  </MoModal>;
}

export function MediaLibrary() {
  const [section, setSection] = useState<Section>('created'); const [kind, setKind] = useState<Kind>('all');
  const [first, setFirst] = useState<{ path: string; r: any } | null>(null); const later = useLater(first?.path ?? null, first?.r); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(true); const [again, setAgain] = useState(0); const [open, setOpen] = useState<Media | null>(null);
  const navigation = useNavigation<any>(); const manage = useConfig(c => sectionOn('Downloads', c.cfg.features as any));
  const dl = useDownloads(useShallow(s => queueOf(s).items.filter(i => i.state === 'done')));
  useEffect(() => {
    setMsg(''); setFirst(null); setBusy(true);
    if (section === 'downloads') { downloads.resume(); return; }
    const k = kind === 'all' ? '' : `&kind=${kind}`;
    const path = section === 'saved' ? '/me/library/saved' : `/me/media-library?section=${section}${k}`;
    let live = true; call<any>('GET', path).then(r => { if (live) { setFirst({ path, r }); setBusy(false); } }, (e: any) => { if (live) { setMsg(e.message ?? ''); setBusy(false); } });
    return () => { live = false; };
  }, [section, kind, again]);
  const lines = (r: any): Media[] => (section === 'saved' ? (r?.items ?? []).filter((p: any) => p.mediaUrl).map((p: any) => ({ id: p.id, url: p.mediaUrl, kind: p.mediaKind === 'video' ? 'video' : 'image' })) : r?.items ?? []);
  const start = first ? lines(first.r) : []; const items = [...start, ...onlyNew(start, later.answers.flatMap(lines))];
  const shown = section === 'downloads' ? dl.map(d => ({ id: d.id, url: d.localUri ?? '', kind: d.kind === 'document' ? 'file' : d.kind, name: d.name })) : items;
  const list = kind === 'all' ? shown : shown.filter(m => m.kind === kind);
  const label: Record<Section, string> = { created: $t("app.screens.MediaLibrary.created", "Made by you"), received: $t("app.screens.MediaLibrary.received", "Received"), saved: $t("app.screens.MediaLibrary.saved", "Saved"), downloads: $t("app.screens.MediaLibrary.downloads", "Downloads") };
  const kinds: Record<Kind, string> = { all: $t("app.screens.MediaLibrary.all", "All"), image: $t("app.screens.MediaLibrary.photos", "Photos"), video: $t("app.screens.MediaLibrary.videos", "Videos"), file: $t("app.screens.MediaLibrary.documents", "Documents") };
  return <Screen><Header title={$t("app.screens.MediaLibrary.title", "Media library")} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{(Object.keys(label) as Section[]).map(s => <Chip key={s} label={label[s]} active={section === s} onPress={() => setSection(s)} />)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{(Object.keys(kinds) as Kind[]).map(k => <Chip key={k} label={kinds[k]} active={kind === k} onPress={() => setKind(k)} />)}</View>
    {section === 'downloads' && manage ? <Btn small kind="ghost" title={$t("app.screens.MediaLibrary.manage", "Manage downloads")} onPress={() => navigation.navigate('Downloads')} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : null}
    {msg || (busy && section !== 'downloads') ? <LoadState loading={!msg} err={msg || null} onRetry={() => setAgain(n => n + 1)} /> : null}
    <FlatList data={list} keyExtractor={m => m.id} numColumns={3} style={{ marginTop: S.md }} columnWrapperStyle={{ gap: S.xs }} contentContainerStyle={{ gap: S.xs, paddingBottom: S.xl }}
      ListFooterComponent={section === 'downloads' ? undefined : <MoreButton of={later} />}
      ListFooterComponent={section === 'downloads' ? null : <MoreButton of={later} />}
      ListEmptyComponent={msg || (busy && section !== 'downloads') ? undefined : <Text style={T.small}>{$t("app.screens.MediaLibrary.empty", "Nothing here yet.")}</Text>}
      renderItem={({ item: m }) => <Pressable onPress={() => { if (!playOne(m, list)) setOpen(m); }} style={{ flex: 1 / 3, aspectRatio: 1, backgroundColor: C.line, borderRadius: 8, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' }}
        accessibilityRole="button" accessibilityLabel={m.name ?? kinds[m.kind as Kind] ?? m.kind}>
        {m.kind === 'image' ? <Image source={pic(m.url, 130)} style={{ width: '100%', height: '100%' }} /> : m.kind === 'video' ? <Icon name="play" size={28} color={C.ink} /> : <View style={{ alignItems: 'center', gap: 4, padding: vsp(4) }}><Icon name={m.kind === 'audio' ? 'music' : 'book'} size={22} color={C.ink} /><Text style={T.small} numberOfLines={2}>{m.name ?? (m.kind === 'audio' ? $t("app.screens.MediaLibrary.sound", "Sound") : '')}</Text></View>}
      </Pressable>} />
    <MediaPreview open={open} title={label[section]} onClose={() => setOpen(null)} />
  </Screen>;
}
