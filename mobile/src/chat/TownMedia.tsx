import React, { useEffect, useState } from 'react';
import { SmallPic } from '../components/SmallPic';
import { View, Text, Pressable } from 'react-native';
import { CCard, CBtn, ct } from './ui';
import { LoadState } from '../components/UI';
import { CC } from './theme';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { S } from '../theme/tokens';
import { TownMediaItem, mergeMedia, canSetCover, canRemoveMedia, isShareableMedia } from '../lib/townMedia';

/** L120 (features.townMedia, OFF): the Hood's cover picture, set by its owner and admins. */
export function TownCover({ tid, role, show }: { tid: string; role: string | null; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).townMedia === true);
  const [url, setUrl] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<{ url: string | null }>('GET', `/towns/${tid}/cover`).then(r => setUrl(r.url)).catch(() => setUrl(null));
  useEffect(() => { if (on) load(); }, [on, tid]);
  if (!on) return null;
  const pick = async () => { const m = await pickMedia('gallery', 'images'); if (!m) return; setBusy(true);
    try { const up = await uploadMedia(m.uri, m.mime, m.name); const r = await call<{ url: string | null }>('PUT', `/towns/${tid}/cover`, { url: up.url }); setUrl(r.url); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const admin = canSetCover(role);
  if (!url && !admin) return null;
  return (
    <View style={{ marginBottom: S.md }}>
      {url ? <SmallPic uri={showUrl(url)!} side={140} style={{ width: '100%', height: 140, borderRadius: 16 }} accessibilityLabel={$t('app.chat.TownMedia.cover', 'Hood cover picture')} /> : null}
      {admin ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>
        <CBtn small kind="ghost" disabled={busy} title={url ? $t('app.chat.TownMedia.change_cover', 'Change cover') : $t('app.chat.TownMedia.add_cover', 'Add a cover picture')} onPress={pick} />
        {url ? <CBtn small kind="ghost" title={$t('app.chat.TownMedia.remove_cover', 'Remove cover')} onPress={() => call('DELETE', `/towns/${tid}/cover`).then(() => setUrl(null)).catch(e => show(e.message, true))} /> : null}
      </View> : null}
    </View>
  );
}

/** L120 (features.townMedia, OFF): photos and videos shared into the Hood, newest first, paged. */
export function TownMediaTab({ tid, role, show }: { tid: string; role: string | null; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).townMedia === true);
  const [items, setItems] = useState<TownMediaItem[]>([]); const [got, setGot] = useState(false), [err, setErr] = useState<string | null>(null); const [next, setNext] = useState<number | null>(null); const [any, setAny] = useState(false); const [busy, setBusy] = useState(false);
  const load = (before?: number) => call<any>('GET', `/towns/${tid}/media${before ? `?before=${before}` : ''}`)
    .then(r => { setItems(h => (before ? mergeMedia(h, r.items) : r.items)); setNext(r.next); setAny(r.canRemoveAny); setGot(true); setErr(null); }).catch(e => (before ? show(e.message, true) : setErr(e.message)));
  useEffect(() => { setItems([]); setNext(null); setGot(false); setErr(null); if (on && role) load(); }, [on, tid, role]);
  if (!on || !role) return null;
  const share = async () => { const m = await pickMedia('gallery', 'all'); if (!m) return; if (!isShareableMedia(m.kind)) return show($t('app.chat.TownMedia.only', 'Only photos and videos'), true); setBusy(true);
    try { const up = await uploadMedia(m.uri, m.mime, m.name); await call('POST', `/towns/${tid}/media`, { url: up.url }); await load(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  return (
    <CCard style={{ marginBottom: S.md, gap: S.sm }}>
      <Text style={ct.h3}>{$t('app.chat.TownMedia.title', 'Media')}</Text>
      {err || !got ? <LoadState loading={!err} err={err} onRetry={() => { setErr(null); load(); }} /> : !items.length ? <Text style={ct.small}>{$t('app.chat.TownMedia.empty', 'No photos or videos yet.')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 4 }}>
        {items.map(it => (
          <Pressable key={it.id} accessibilityRole="imagebutton" accessibilityLabel={it.caption || (it.kind === 'video' ? $t('app.chat.TownMedia.video', 'Video') : $t('app.chat.TownMedia.photo', 'Photo'))}
            onLongPress={canRemoveMedia(it, any) ? () => call('DELETE', `/towns/${tid}/media/${it.id}`).then(() => setItems(h => h.filter(x => x.id !== it.id))).catch(e => show(e.message, true)) : undefined}>
            {it.kind === 'video' ? <View style={{ width: 96, height: 96, borderRadius: 8, backgroundColor: CC.ink, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '700' }}>{$t('app.chat.TownMedia.video', 'Video')}</Text></View>
              : <SmallPic uri={showUrl(it.url)!} side={96} style={{ width: 96, height: 96, borderRadius: 8 }} />}
          </Pressable>))}
      </View>
      {next ? <CBtn small kind="ghost" title={$t('app.chat.TownMedia.more', 'Show more')} onPress={() => load(next)} /> : null}
      <CBtn small disabled={busy} title={$t('app.chat.TownMedia.share', 'Share a photo or video')} onPress={share} />
    </CCard>
  );
}
