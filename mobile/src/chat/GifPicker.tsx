// GIF picker (EM-12-017): your own GIFs plus the moderated shared pack — all uploaded by people on LoopVib, no outside
// GIF service. "Add" uploads a GIF/WebP/PNG to your GIFs; tick "offer to everyone" to send it for review.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Image, Pressable, ScrollView, TextInput } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { CC } from './theme';
import { CChip } from './ui';
import { call, useSession } from '../lib/api';
import { useNewest } from '../lib/newest';
import { uploadMedia } from '../lib/uploads';

type Gif = { id: string; url: string; tags: string[]; shared?: string | null };
export function GifPicker({ onPick, onClose }: { onPick: (url: string) => void; onClose: () => void }) {
  const [q, setQ] = useState(''); const [d, setD] = useState<{ mine: Gif[]; shared: Gif[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  const [share, setShare] = useState(false); const [busy, setBusy] = useState(false);
  const ask = useNewest(); const load = () => ask(call<any>('GET', `/gifs?q=${encodeURIComponent(q)}`), r => { setD(r); setErr(null); }, e => setErr(e.message));
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [q]);
  const add = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ['image/gif', 'image/webp', 'image/png'], copyToCacheDirectory: true }); if (r.canceled) return;
    const f = r.assets[0]; setBusy(true); setErr(null);
    try { const up = await uploadMedia(f.uri, f.mimeType ?? 'image/gif', f.name); await call('POST', '/gifs', { url: up.url, tags: q.split(/\s+/).filter(Boolean), share }); await load(); }
    catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  const base = useSession.getState().apiUrl;
  const grid = (list: Gif[]) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{list.map(g =>
    <Pressable key={g.id} onPress={() => onPick(g.url)} accessibilityRole="button" accessibilityLabel={`Send GIF ${g.tags.join(' ') || ''}`}>
      <Image source={{ uri: base + g.url }} style={{ width: 92, height: 92, borderRadius: 10, backgroundColor: CC.line }} />{g.shared === 'pending' ? <Text style={{ fontSize: vfs(10), color: CC.inkSoft }}>{$t("app.chat.GifPicker.in_review", "In review")}</Text> : null}</Pressable>)}</View>;
  return (
    <View style={{ maxHeight: 360, padding: vsp(10), backgroundColor: CC.surface, borderRadius: 16, margin: 8 }}>
      <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', marginBottom: 8 }}>
        <TextInput value={q} onChangeText={setQ} placeholder={$t("app.chat.GifPicker.search_gifs_by_tag", "Search GIFs by tag")} placeholderTextColor={CC.inkSoft} style={{ flex: 1, color: CC.ink, padding: vsp(8), borderRadius: 10, backgroundColor: CC.bg }} />
        <CChip label={$t("app.chat.GifPicker.close", "Close")} onPress={onClose} />
      </View>
      <ScrollView>
        {err ? <Text style={{ color: CC.inkSoft, marginBottom: 6 }}>{err}</Text> : null}
        <Text style={{ color: CC.ink, fontWeight: '700', marginBottom: 4 }}>{$t("app.chat.GifPicker.your_gifs", "Your GIFs")}</Text>
        {d?.mine.length ? grid(d.mine) : <Text style={{ color: CC.inkSoft }}>{$t("app.chat.GifPicker.none_yet_add_one_below", "None yet — add one below.")}</Text>}
        {d?.shared.length ? <><Text style={{ color: CC.ink, fontWeight: '700', marginVertical: 4 }}>{$t("app.chat.GifPicker.shared_by_people_on_vibeloop", "Shared by people on LoopVib")}</Text>{grid(d.shared)}</> : null}
        <View style={{ flexDirection: 'row', gap: 6, marginTop: 10, flexWrap: 'wrap' }}>
          <CChip icon="plus" label={busy ? 'Adding…' : 'Add a GIF'} onPress={busy ? undefined : add} />
          <CChip label={$t("app.chat.GifPicker.offer_to_everyone_reviewed_first", "Offer to everyone (reviewed first)")} icon={share ? 'check' : undefined} active={share} onPress={() => setShare(!share)} />
        </View>
      </ScrollView>
    </View>
  );
}
