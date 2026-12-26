// Continue watching (owner 16 Dec, M6; features.continueWatching, OFF): long videos I stopped in the middle, on the Watched page. Server: glow_library.py.
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { lensOf, loadConfig, t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { isGone } from '../lib/gone';
import { mediaUri } from '../lib/mediaUri';
import { pictureOf } from '../lib/uploads';
import { leftOf, partOf } from '../lib/playlist';
import { creator, useSocial, type Post } from '../store/useSocial';
import { Btn } from './UI';
import { Icon } from './Icon';
import { Media } from './Lens';
import { WatchFeed } from './WatchFeed';

const K = 'app.components.ContinueRow.';
type Stop = { post: Post; at: number; dur: number | null };
export function ContinueRow() {
  const blocked = useSocial(s => s.blocked); const [items, setItems] = useState<Stop[] | null>(null); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false); const [open, setOpen] = useState<string | null>(null);
  const load = useCallback(() => { if (!online()) return; const mine = scope(); call<{ items: Stop[] }>('GET', '/me/library/continue').then(r => { if (same(mine)) { setItems(r.items); setErr(''); } }).catch(e => { if (same(mine)) setErr(e?.message ?? $t(K + 'failed', "That didn't load. Try again.")); }); }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>) => { setBusy(true); setErr(''); try { await f(); } catch (e: any) { setErr(e?.message ?? $t(K + 'not_done', 'That did not work. Try again.')); } finally { setBusy(false); } };
  const forget = (id: string) => run(async () => { await call('DELETE', `/me/library/resume/${encodeURIComponent(id)}`); setItems(x => (x ?? []).filter(i => i.post.id !== id)); });
  const clear = () => run(async () => { await call('DELETE', '/me/library/resume'); setItems([]); });
  const off = () => run(async () => { await call('DELETE', '/me/library/resume'); await call('PUT', '/me/extensions/continueWatching', { on: false }); setItems([]); await loadConfig(); });
  const list = (items ?? []).filter(i => !isGone(blocked, i.post)); const now = list.find(i => i.post.id === open);
  return <View style={{ marginBottom: S.lg }}>
    <Text accessibilityRole="header" style={[T.h3, { color: C.ink, marginBottom: S.sm }]}>{$t(K + 'title', 'Continue watching')}</Text>
    {err ? <View><Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} /></View> : null}
    {items && !list.length ? <Text style={T.small}>{$t(K + 'none', 'Videos longer than a minute that you stop in the middle appear here.')}</Text> : null}
    {list.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>{list.map(i => { const who = creator(i.post.by, i.post.authors).name; const left = leftOf(i.at, i.dur);
      return <View key={i.post.id} style={{ width: 132 }}>
        <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'title', 'Continue watching')}: ${who}${i.post.text ? `, ${i.post.text}` : ''}`} onPress={() => setOpen(i.post.id)} style={{ height: 176, borderRadius: R.lg, overflow: 'hidden', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
          <Media uri={pictureOf(i.post)} hue={i.post.hue} lens={lensOf(i.post)} h={176} />
          {partOf(i.at, i.dur) !== null ? <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: 4, backgroundColor: 'rgba(0,0,0,0.45)' }}><View style={{ width: `${partOf(i.at, i.dur)! * 100}%`, height: 4, backgroundColor: C.violet }} /></View> : null}
        </Pressable>
        <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 44 }}><View style={{ flex: 1, minWidth: 0 }}><Text style={[T.small, { color: C.ink }]} numberOfLines={1}>{who}</Text>{left ? <Text style={T.small} numberOfLines={1}>{$t(K + 'left', '{m} min left').replace('{m}', String(left))}</Text> : null}</View>
          <Pressable disabled={busy} accessibilityRole="button" accessibilityLabel={$t(K + 'forget', 'Take away from this list')} onPress={() => forget(i.post.id)} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={16} color={C.ink} /></Pressable></View>
      </View>; })}</ScrollView> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{list.length ? <Btn small kind="ghost" disabled={busy} title={$t(K + 'clear', 'Clear this list')} onPress={clear} /> : null}<Btn small kind="ghost" disabled={busy} title={$t(K + 'off', 'Switch off for me')} onPress={off} /></View>
    {now ? <WatchFeed list="continue" posts={[now.post]} start={{ id: now.post.id, index: 0 }} more={false} loading={false} failed={false} loadMore={() => {}} abs={x => mediaUri(x)!} resumeNow who={p => ({ name: creator(p.by, p.authors).name })} onClose={() => { setOpen(null); load(); }} onOpen={() => setOpen(null)} /> : null}
  </View>;
}
