// Your algorithm (features.myAlgorithm, OFF; owner 13 Dec): topics to see more or less of in Glow's For you and Flicks, with the person's own on/off.
// An addition: switched off, or with nothing chosen, the feed is ranked as always. Server: GET/PUT/DELETE /me/algorithm.
import { vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadError, Row, Screen, Section, ToggleRow, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { saver } from '../lib/saver';
import { Lx } from '../lib/lexicon';
import { byId, count, find, pick, room, type Picks, type Topic } from '../lib/algoTopics';

type Algo = Picks & { on: boolean; topics: Topic[]; suggested: string[]; watched: string[]; maxTopics: number };
const SHOWN = 8;

/** The door to this page: nothing while the switch is off. */
export function MyAlgorithmRow({ navigation }: any) {
  return useSwitch('myAlgorithm') ? <Row icon="spark" tint={C.violet} title={$t("app.screens.MyAlgorithm.title", "Your algorithm")} sub={$t("app.screens.MyAlgorithm.row_sub", "Choose topics to see more or less of")} onPress={() => navigation.navigate('MyAlgorithm')} /> : null;
}

export function MyAlgorithm({ navigation }: any) {
  const { toast, show } = useToast(); const [a, setA] = useState<Algo | null>(null); const [err, setErr] = useState<string | null>(null); const [q, setQ] = useState(''); const [all, setAll] = useState(false); const [busy, setBusy] = useState(false);
  const get = () => call<Algo>('GET', '/me/algorithm');
  const load = () => { if (!online()) { setErr($t("app.screens.MyAlgorithm.sign_in", "Sign in to choose your topics.")); return; } setErr(null); get().then(setA).catch(e => setErr(e.message)); };
  useEffect(load, []);
  const keep = useRef(saver<Algo>({ set: setA, load: get, fail: e => show(e.message, 'err'), busy: setBusy })).current;
  if (!a) return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.MyAlgorithm.title", "Your algorithm")} />{err ? <LoadError msg={err} onRetry={load} /> : <SkeletonCard media={false} />}</Screen></View>;
  const mine: Picks = { more: a.more, less: a.less }; const n = count(mine);
  const set = (t: Topic, to: 'more' | 'less') => {
    if (!room(mine, t.id, a.maxTopics)) return show($t("app.screens.MyAlgorithm.full", "That is the most you can choose. Take one out first."), 'err');
    keep(() => call<Algo>('PUT', '/me/algorithm', pick(mine, t.id, to)));
  };
  const line = (t: Topic) => (
    <View key={t.id} style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, minHeight: 52, paddingVertical: vsp(4) }}>
      <Text style={[T.body, { flex: 1, minWidth: 110 }]}>{t.name}</Text>
      {(['more', 'less'] as const).map(k => <Chip key={k} label={k === 'more' ? $t("app.screens.MyAlgorithm.more", "More") : $t("app.screens.MyAlgorithm.less", "Less")} active={a[k].includes(t.id)} onPress={() => set(t, k)} />)}
    </View>);
  const block = (title: string, xs: Topic[], none?: string) => xs.length || none ? <Section title={title}><Card>{xs.length ? xs.map(line) : <Text style={T.small}>{none}</Text>}</Card></Section> : null;
  const chosen = new Set([...a.more, ...a.less]); const found = find(a.topics, q); const rest = a.topics.filter(t => !chosen.has(t.id) && !a.suggested.includes(t.id) && !a.watched.includes(t.id));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.MyAlgorithm.title", "Your algorithm")} sub={$t("app.screens.MyAlgorithm.sub", "More of what you like. Less of what you don't like.")} />
      <Card>
        <ToggleRow label={$t("app.screens.MyAlgorithm.use", "Use my topics")} value={a.on} onChange={v => keep(() => call<Algo>('PUT', '/me/algorithm', { on: v }))} />
        <Text style={T.small}><Lx s={a.on ? $t("app.screens.MyAlgorithm.on_note", "Your topics move posts up or down in For you and Flicks. Nothing is hidden.") : $t("app.screens.MyAlgorithm.off_note", "Off. Your feed is sorted the usual way, and your topics are kept.")} /></Text>
      </Card>
      <View style={{ height: S.md }} />
      <Field value={q} onChangeText={setQ} placeholder={$t("app.screens.MyAlgorithm.search", "Search topics")} maxLength={40} accessibilityLabel={$t("app.screens.MyAlgorithm.search", "Search topics")} />
      {q.trim() ? block($t("app.screens.MyAlgorithm.results", "Topics"), found, $t("app.screens.MyAlgorithm.none", "No topic with that name.")) : (<>
        {block($t("app.screens.MyAlgorithm.see_more", "See more of"), byId(a.topics, a.more), n ? undefined : $t("app.screens.MyAlgorithm.empty", "Nothing chosen yet. Your feed is sorted the usual way."))}
        {block($t("app.screens.MyAlgorithm.see_less", "See less of"), byId(a.topics, a.less))}
        {block($t("app.screens.MyAlgorithm.watched", "What you watch most"), byId(a.topics, a.watched).filter(t => !chosen.has(t.id)))}
        {block($t("app.screens.MyAlgorithm.suggested", "Suggested topics"), byId(a.topics, a.suggested).filter(t => !chosen.has(t.id) && !a.watched.includes(t.id)))}
        {block($t("app.screens.MyAlgorithm.all", "All topics"), all ? rest : rest.slice(0, SHOWN))}
        {!all && rest.length > SHOWN ? <Btn small kind="ghost" title={$t("app.screens.MyAlgorithm.see_all", "See all")} onPress={() => setAll(true)} /> : null}
        {n ? <Btn kind="ghost" title={$t("app.screens.MyAlgorithm.clear", "Clear my topics")} disabled={busy} style={{ marginTop: S.md }} onPress={() => { keep(() => call<Algo>('DELETE', '/me/algorithm')); }} /> : null}
      </>)}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.MyAlgorithm.private", "Only you see this. Your topics are not used for ads.")}</Text>
    </Screen>{toast}</View>
  );
}
