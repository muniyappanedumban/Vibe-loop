// R186 Learn Route screens in the app: categories → listings (search, free/paid) → details with Navigate / Open course.
// Every call is decided on the server (learnRoute + learnRouteMobile and the part switches); a closed one shows "not available".
import React, { useCallback, useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Screen, Tag } from '../components/UI';
import { ApiError, call } from '../lib/api';
import { t as $t } from '../lib/config';
import { actions, listingsPath, PRICE_WORD, type LrCategory, type LrListing } from './learnRouteModel';

function useGet<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) return; setErr(null); call<T>('GET', path).then(setData).catch((e: unknown) =>
    setErr(e instanceof ApiError && e.status === 404 ? $t("app.learn.LearnRoute.not_available", "Learn Route isn’t available here yet.") : e instanceof ApiError ? e.message : $t("app.learn.LearnRoute.offline", "Couldn’t load. Check your connection."))); }, [path]);
  useEffect(load, [load]);
  return { data, err, load };
}

const Note = ({ text }: { text: string }) => <Card><Text style={T.body}>{text}</Text></Card>;

export function LearnRouteHome({ navigation }: any) {
  const q = useGet<{ items: LrCategory[] }>('/learn-route/categories');
  return <Screen>
    <Header title={$t("app.learn.LearnRoute.title", "Learn Route")} sub={$t("app.learn.LearnRoute.sub", "Find a place or a course to learn")} />
    {q.err ? <Note text={q.err} /> : !q.data ? null : !q.data.items.length ? <Note text={$t("app.learn.LearnRoute.none", "Nothing here yet.")} /> :
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {q.data.items.map(c => <Chip key={c.id} label={c.name} onPress={() => navigation.navigate('LearnRouteList', { id: c.id, name: c.name })} />)}
      </View>}
  </Screen>;
}

export function LearnRouteList({ navigation, route }: any) {
  const { id, name } = route?.params ?? {};
  const [text, setText] = useState(''); const [q, setQ] = useState(''); const [price, setPrice] = useState<'' | LrListing['price']>('');
  const r = useGet<{ items: LrListing[] }>(id ? listingsPath(id, q, price) : null);
  return <Screen>
    <Header title={name ?? $t("app.learn.LearnRoute.title", "Learn Route")} />
    <Field label={$t("app.learn.LearnRoute.search", "Search")} value={text} onChangeText={setText} onSubmitEditing={() => setQ(text)} returnKeyType="search" />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>
      {(['', 'free', 'paid'] as const).map(p => <Chip key={p || 'all'} label={p ? PRICE_WORD[p] : $t("app.learn.LearnRoute.all", "All")} active={price === p} onPress={() => setPrice(p)} />)}
    </View>
    {r.err ? <Note text={r.err} /> : !r.data ? null : !r.data.items.length ? <Note text={$t("app.learn.LearnRoute.nothing_found", "Nothing found.")} /> :
      r.data.items.map(l => <Card key={l.id} onPress={() => navigation.navigate('LearnRouteDetail', { id: l.id })}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, alignItems: 'center' }}>
          <Text style={[T.h3, { flexShrink: 1 }]}>{l.name}</Text><Tag label={PRICE_WORD[l.price]} />{l.featured ? <Tag label={$t("app.learn.LearnRoute.featured", "Featured")} /> : null}
        </View>
        {l.summary ? <Text style={T.small}>{l.summary}</Text> : null}
        {l.kind === 'physical' && l.address ? <Text style={T.small}>{l.address}</Text> : null}
      </Card>)}
  </Screen>;
}

export function LearnRouteDetail({ route }: any) {
  const r = useGet<LrListing>(route?.params?.id ? `/learn-route/listings/${encodeURIComponent(route.params.id)}` : null);
  const l = r.data;
  const word = { navigate: $t("app.learn.LearnRoute.navigate", "Navigate"), app: $t("app.learn.LearnRoute.open_app", "Open in the app"), open: $t("app.learn.LearnRoute.open_course", "Open course") };
  return <Screen>
    <Header title={l?.name ?? $t("app.learn.LearnRoute.title", "Learn Route")} />
    {r.err ? <Note text={r.err} /> : !l ? null : <Card>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}><Tag label={PRICE_WORD[l.price]} />{l.priceText ? <Tag label={l.priceText} /> : null}</View>
      {l.description ? <Text style={[T.body, { marginTop: S.sm }]}>{l.description}</Text> : null}
      {l.address ? <Text style={[T.small, { marginTop: S.sm }]}>{l.address}</Text> : null}
      {l.languages.length ? <Text style={T.small}>{l.languages.join(' · ')}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
        {actions(l).map(a => <Btn key={a.kind} small kind={a.kind === 'navigate' ? 'prism' : 'ghost'} title={word[a.kind]} onPress={() => { Linking.openURL(a.url).catch(() => a.kind === 'app' && l.open ? Linking.openURL(l.open) : undefined); }} />)}
      </View>
    </Card>}
  </Screen>;
}
