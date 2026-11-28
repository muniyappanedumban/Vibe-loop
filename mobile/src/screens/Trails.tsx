// V2 F003 LoopTrail + F011 Skill Journey (vlq #349): ordered lists of a creator's own Drops with resume and completion.
// Skill journeys show progress only — never a certificate. OFF (features.loopTrails / skillJourney) = no new trails or progress.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Segmented, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { useSocial } from '../store/useSocial';
import { PostCard } from './Social';

type Trail = { id: string; kind: 'trail' | 'skill'; title: string; about: string; category: string; count: number; mine: boolean; note: string | null;
  owner: { id: string; name: string } | null; progress: { position: number; done: number; completed: boolean } | null; items?: any[]; doneIds?: string[] };
export const useTrailsOn = () => { const trail = useConfig(s => s.cfg.features.loopTrails === true); const skill = useConfig(s => s.cfg.features.skillJourney === true); return { trail, skill }; };
const NAME = { trail: 'Trails', skill: 'Skill journeys' } as const;

export function Trails({ navigation, route }: any) {
  const on = useTrailsOn(); const [kind, setKind] = useState<'trail' | 'skill'>(route?.params?.kind ?? (on.trail ? 'trail' : 'skill'));
  const [tab, setTab] = useState<'browse' | 'mine'>('browse'); const [list, setList] = useState<Trail[] | null>(null); const { toast, show } = useToast();
  const load = useCallback(() => { setList(null); call<Trail[]>('GET', tab === 'mine' ? `/me/trails?kind=${kind}` : `/trails?kind=${kind}${route?.params?.ownerId ? `&ownerId=${route.params.ownerId}` : ''}`)
    .then(setList).catch(e => { setList([]); show(e.message, 'err'); }); }, [kind, tab]);
  useEffect(load, [load]);
  return (
    <Screen>
      <Header title={NAME[kind]} sub={kind === 'skill' ? 'Learn step by step — progress only, not a certificate' : 'Creator-picked Drops, in order'} right={on[kind] ? <Btn small kind="ghost" title="New" icon="plus" onPress={() => navigation.navigate('TrailNew', { kind })} /> : undefined} />
      {on.trail && on.skill ? <Segmented options={[{ key: 'trail', label: 'Trails' }, { key: 'skill', label: 'Skills' }]} value={kind} onChange={(k: any) => setKind(k)} /> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginVertical: S.md }}><Chip label="Browse" active={tab === 'browse'} onPress={() => setTab('browse')} /><Chip label="Continue" active={tab === 'mine'} onPress={() => setTab('mine')} /></View>
      {list === null ? <Text style={T.small}>Loading…</Text> : !list.length ? <Card><Text style={T.body}>{tab === 'mine' ? 'Nothing started yet.' : 'No trails yet.'}</Text></Card> : list.map(t => (
        <Card key={t.id} style={{ marginBottom: 10 }} onPress={() => navigation.navigate('TrailView', { id: t.id })}>
          <Text style={T.h3}>{t.title}</Text>
          <Text style={T.small}>{t.owner?.name}{t.category ? ` · ${t.category}` : ''} · {t.count} Drops</Text>
          {t.progress ? <View style={{ height: 6, borderRadius: 3, backgroundColor: C.track, marginTop: 8, overflow: 'hidden' }}><View style={{ width: `${Math.min(100, (t.progress.done / Math.max(1, t.count)) * 100)}%`, height: 6, backgroundColor: t.progress.completed ? C.lime : C.violet }} /></View> : null}
          {t.progress?.completed ? <Text style={[T.small, { marginTop: 4 }]}>Completed ✓</Text> : null}
        </Card>))}
      {toast}
    </Screen>
  );
}

export function TrailView({ navigation, route }: any) {
  const id: string = route?.params?.id; const [t, setT] = useState<Trail | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = useCallback(() => { call<Trail>('GET', `/trails/${id}`).then(setT).catch(e => setErr(e.message)); }, [id]);
  useEffect(load, [load]);
  const step = (pid: string, i: number) => call<Trail>('POST', `/trails/${id}/progress`, { postId: pid, position: i }).then(r => { setT(x => x ? { ...x, progress: r.progress, doneIds: [...new Set([...(x.doneIds ?? []), pid])] } : x); if (r.progress?.completed && !t?.progress?.completed) show('Completed ✓'); }).catch(e => show(e.message, 'err'));
  return (
    <Screen>
      <Header title={t?.title ?? 'Trail'} sub={t ? `${t.owner?.name} · ${t.count} Drops${t.note ? ` · ${t.note}` : ''}` : undefined} />
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : !t ? <Text style={T.small}>Loading…</Text> : (<>
        {t.about ? <Text style={[T.body, { marginBottom: S.md }]}>{t.about}</Text> : null}
        {(t.items ?? []).map((p, i) => { const done = t.doneIds?.includes(p.id);
          return <View key={p.id} style={{ marginBottom: 6 }}>
            <Text style={[T.tiny, { marginBottom: 4 }]}>STEP {i + 1}{done ? ' · DONE ✓' : ''}{t.progress?.position === i && !done ? ' · RESUME HERE' : ''}</Text>
            <PostCard p={p} navigation={navigation} />
            {!done && !t.mine ? <Btn small kind="ghost" title="Mark as watched" onPress={() => step(p.id, i)} style={{ marginBottom: 10 }} /> : null}
          </View>; })}
      </>)}
      {toast}
    </Screen>
  );
}

export function TrailNew({ navigation, route }: any) {
  const kind: 'trail' | 'skill' = route?.params?.kind ?? 'trail'; const posts = useSocial(s => s.posts); const mine = React.useMemo(() => posts.filter(p => p.by === 'me'), [posts]);
  const [title, setTitle] = useState(''); const [about, setAbout] = useState(''); const [cat, setCat] = useState(''); const [pick, setPick] = useState<string[]>([]);
  const [cats, setCats] = useState<string[]>(['Cooking', 'Coding', 'Music', 'Language', 'Fitness', 'Art', 'Finance', 'Photography']); const { toast, show } = useToast();
  const save = () => call<Trail>('POST', '/trails', { kind, title, about, category: cat, items: pick }).then(t => navigation.replace('TrailView', { id: t.id })).catch(e => {
    show(e.message, 'err'); const m = /Pick a category: (.+)$/.exec(e.message ?? ''); if (m) setCats(m[1].split(', ')); });
  return (
    <Screen>
      <Header title={kind === 'skill' ? 'New skill journey' : 'New trail'} sub="Pick your own public Drops in the order to watch" />
      <Field label="Title" value={title} onChangeText={setTitle} maxLength={80} />
      <Field label="About (optional)" value={about} onChangeText={setAbout} maxLength={300} multiline />
      {kind === 'skill' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{cats.map(c => <Chip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</View> : null}
      <Text style={[T.tiny, { marginBottom: 6 }]}>DROPS · TAP IN ORDER</Text>
      {mine.map(p => { const n = pick.indexOf(p.id); return (
        <Pressable key={p.id} onPress={() => setPick(n >= 0 ? pick.filter(x => x !== p.id) : [...pick, p.id])} style={{ flexDirection: 'row', gap: 10, paddingVertical: 10, alignItems: 'center' }}>
          <Text style={{ width: 24, fontWeight: '700', color: C.violet }}>{n >= 0 ? n + 1 : '○'}</Text><Text style={{ flex: 1 }} numberOfLines={1}>{p.text || p.id}</Text></Pressable>); })}
      <Btn title="Save" disabled={title.trim().length < 3 || pick.length < 2} onPress={save} style={{ marginTop: S.md }} />
      {toast}
    </Screen>
  );
}
