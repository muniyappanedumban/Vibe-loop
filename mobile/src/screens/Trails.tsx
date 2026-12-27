// LoopTrail and Skill Journey (audit B/59; server: glow_trails.py): a creator's own Drops in order, with where you left off.
// Skill journeys show progress only, never a certificate. Switches: features.loopTrails / features.skillJourney (off).
import { t as $t } from '../lib/config';
import { linkInk } from '../lib/linkInk';
import { nextStep } from '../lib/nextStep';
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, Segmented, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { toggle } from '../lib/glowFinds';
import { useGet } from '../lib/useGet';
import type { Post } from '../store/useSocial';
import { PostCard } from './Social';
import { useWatch } from './useWatch';
import { count } from '../lib/plural';

type Kind = 'trail' | 'skill';
type Trail = { id: string; kind: Kind; title: string; about: string; category: string; count: number; mine: boolean; note: string | null; owner: { id: string; name: string } | null;
  progress: { position: number; done: number; completed: boolean } | null; items?: Post[]; doneIds?: string[] };

export function Trails({ navigation, route }: any) {
  const f = useConfig(s => s.cfg.features as any); const on = { trail: f.loopTrails === true, skill: f.skillJourney === true };
  const [kind, setKind] = useState<Kind>(route?.params?.kind ?? (on.trail ? 'trail' : 'skill')); const [mine, setMine] = useState(false);
  const { d, err, load } = useGet<Trail[]>(mine ? `/me/trails?kind=${kind}` : `/trails?kind=${kind}`);
  React.useEffect(() => navigation?.addListener?.('focus', load), [navigation, load]);   // progress made in a trail shows on the way back
  return <Screen onRefresh={load}>
    <Header title={kind === 'skill' ? 'Skill journeys' : 'Trails'} sub={kind === 'skill' ? 'Step by step. Progress only, not a certificate' : 'Posts to watch in order'} right={on[kind] ? <Btn small kind="ghost" title={$t("app.screens.Trails.new", "New")} icon="plus" onPress={() => navigation.navigate('TrailNew', { kind })} /> : undefined} />
    {on.trail && on.skill ? <Segmented options={[{ key: 'trail', label: 'Trails' }, { key: 'skill', label: 'Skills' }]} value={kind} onChange={setKind} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.md }}><Chip label={$t("app.screens.Trails.all", "All")} active={!mine} onPress={() => setMine(false)} /><Chip label={$t("app.screens.Trails.started", "Started")} active={mine} onPress={() => setMine(true)} /></View>
    {d?.map(t => <Card key={t.id} style={{ marginBottom: S.md }} onPress={() => navigation.navigate('TrailView', { id: t.id })}>
      <Text style={T.h3}>{t.title}</Text><Text style={T.small}>{[t.owner?.name, t.category, count(t.count, $t("app.screens.Trails.post_one", "post"), $t("app.screens.Trails.post_other", "posts"))].filter(Boolean).join(' · ')}</Text>
      {t.progress ? <><View style={{ height: 6, borderRadius: 3, backgroundColor: C.track, marginVertical: S.sm, overflow: 'hidden' }}><View style={{ width: `${Math.min(100, (100 * t.progress.done) / Math.max(1, t.count))}%`, height: 6, backgroundColor: C.violet }} /></View>
        <Text style={T.small}>{t.progress.completed ? 'Completed' : `${t.progress.done} of ${t.count} watched`}</Text></> : null}</Card>)}
    {!d?.length ? <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? (mine ? 'Nothing started yet.' : 'None yet.') : null} action={mine ? $t('app.next.all', 'Show all') : undefined} onAction={() => setMine(false)} /> : null}
  </Screen>;
}

export function TrailView({ navigation, route }: any) {
  const id = encodeURIComponent(route?.params?.id ?? ''); const { d: t, setD, err, load } = useGet<Trail>(`/trails/${id}`); const { toast, show } = useToast(); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false);
  const items = t?.items ?? []; const w = useWatch(navigation, { list: items, more: false, loading: false, failed: false, loadMore: () => {} });
  const on = useConfig(s => t ? (s.cfg.features as any)[t.kind === 'skill' ? 'skillJourney' : 'loopTrails'] === true : false);
  const step = async (postId: string) => { if (busy) return; setBusy(true);   // no position: the server knows the Drop's place, also when this person can't see every Drop
    try { const r = await call<Trail>('POST', `/trails/${id}/progress`, { postId }); if (r.progress?.completed && !t?.progress?.completed) show('Completed'); setD(x => x && { ...x, progress: r.progress, doneIds: [...new Set([...(x.doneIds ?? []), postId])] }); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const next = items.find(p => !t?.doneIds?.includes(p.id))?.id;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    {w.view}
    <Header title={t?.title ?? 'Trail'} sub={t ? [t.owner?.name, count(t.count, $t("app.screens.Trails.post_one", "post"), $t("app.screens.Trails.post_other", "posts")), t.note].filter(Boolean).join(' · ') : undefined} />
    {t?.about ? <Text style={[T.body, { marginBottom: S.md }]}>{t.about}</Text> : null}
    {items.map((p, i) => { const done = !!t?.doneIds?.includes(p.id); return <View key={p.id} style={{ marginBottom: S.md }}>
      <Text style={[T.tiny, { marginBottom: 4 }]}>{`STEP ${i + 1}${done ? ' · WATCHED' : p.id === next && t?.progress ? ' · CONTINUE HERE' : ''}`}</Text>
      <PostCard p={p} navigation={navigation} active={!w.open} onWatch={w.onWatch} onHide={w.onHide} />
      {on && !done && !t?.mine ? <Btn small kind="ghost" icon="check" title={$t("app.screens.Trails.mark_as_watched", "Mark as watched")} disabled={busy} onPress={() => step(p.id)} /> : null}</View>; })}
    {!t ? <LoadState loading={!err} err={err} onRetry={load} /> : !items.length ? <LoadState empty="These posts can't be shown any more." /> : null}
    {t?.mine ? <Btn small kind="ghost" icon="trash" title={sure ? 'Tap again to remove' : 'Remove'} onPress={() => (sure ? call('DELETE', `/trails/${id}`).then(() => navigation.goBack()).catch((e: any) => show(e.message, 'err')) : setSure(true))} /> : null}
  </Screen>{toast}</View>;
}

export function TrailNew({ navigation, route }: any) {
  const kind: Kind = route?.params?.kind === 'skill' ? 'skill' : 'trail'; const me = useSession(s => s.activeId); const own = useGet<{ items: Post[] }>(me ? `/users/${me}/posts` : null);
  const drops = (own.d?.items ?? []).filter(p => (p.audience ?? 'public') === 'public'); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState(''); const [about, setAbout] = useState(''); const [cat, setCat] = useState(''); const [pick, setPick] = useState<string[]>([]);
  const [cats, setCats] = useState(['Cooking', 'Coding', 'Music', 'Language', 'Fitness', 'Art', 'Finance', 'Photography']);   // staff can change them: the server's answer names the ones it takes
  const save = async () => { if (busy) return; setBusy(true);
    try { const t = await call<Trail>('POST', '/trails', { kind, title, about, category: kind === 'skill' ? cat : '', items: pick }); navigation.replace('TrailView', { id: t.id }); }
    catch (e: any) { const m = /^Pick a category: (.+)$/.exec(e.message ?? ''); if (m) { setCats(m[1].split(', ')); setCat(''); } show(e.message, 'err'); setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={kind === 'skill' ? 'New skill journey' : 'New trail'} sub={$t("app.screens.Trails.your_own_public_drops_in_the_order_to_wa", "Your own public Drops, in the order to watch")} />
    <Field label={$t("app.screens.Trails.title", "Title")} value={title} onChangeText={setTitle} maxLength={80} />
    <Field label={$t("app.screens.Trails.about_optional", "About (optional)")} value={about} onChangeText={setAbout} maxLength={300} multiline />
    {kind === 'skill' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{cats.map(c => <Chip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</View> : null}
    <Text style={T.small}>{$t("app.screens.Trails.tap_your_drops_in_order", "Tap your Drops in order.")}</Text>
    {drops.map(p => { const n = pick.indexOf(p.id); return <Pressable key={p.id} accessibilityRole="checkbox" accessibilityState={{ checked: n >= 0 }} onPress={() => setPick(toggle(pick, p.id))} style={{ flexDirection: 'row', gap: 10, minHeight: 44, alignItems: 'center' }}>
      <Text style={{ width: 28, fontWeight: '700', color: linkInk() }}>{n >= 0 ? n + 1 : '–'}</Text><Text style={[T.body, { flex: 1 }]} numberOfLines={1}>{p.text || 'Post'}</Text></Pressable>; })}
    {!drops.length ? <LoadState loading={!own.d && !own.err} err={own.err} onRetry={own.load} empty={own.d ? 'You have no public posts yet.' : null} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} /> : null}
    <Btn title={$t("app.screens.Trails.save", "Save")} disabled={busy || !title.trim() || !pick.length || (kind === 'skill' && !cat)} onPress={save} style={{ marginTop: S.md }} />
  </Screen>{toast}</View>;
}
