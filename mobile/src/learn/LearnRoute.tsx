// R186 Learn Route screens in the app: categories → listings (search, free/paid) → details with Navigate / Open course.
// Every call is decided on the server (learnRoute + learnRouteMobile and the part switches); a closed one shows "not available".
import { withParams } from '../components/RouteGuard';
import { OnMap } from '../components/OnMap';
import React, { useCallback, useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadError, LoadState, Screen, Tag, useToast } from '../components/UI';
import { ApiError, call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { flash } from '../lib/flash';
import { LANG_NAMES, t as $t } from '../lib/config';
import { hushShown } from '../lib/sides';
import { pickEvidence } from '../screens/pro/Pro';
import { saveFile } from '../lib/savePng';
import { actions, listingsPath, PRICE_WORD, routeLink, withoutStop, withStop, type LrCategory, type LrListing } from './learnRouteModel';
import { HandyRow } from '../handy/Row';

function useGet<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null); const [err, setErr] = useState<string | null>(null); const ask = useNewest();
  const load = useCallback(() => { if (!path) return; setErr(null); ask(call<T>('GET', path), setData, (e: unknown) =>
    setErr(e instanceof ApiError && e.status === 404 ? $t("app.learn.LearnRoute.not_available", "Learn Route isn’t available here yet.") : e instanceof ApiError ? e.message : $t("app.learn.LearnRoute.offline", "Couldn’t load. Check your connection."))); }, [path]);
  useEffect(load, [load]);
  return { data, err, load, wait: !!path && !data && !err };
}

const Note = ({ text }: { text: string }) => <Card><Text style={T.body}>{text}</Text></Card>;
/** A part with its own switch (saved, my route): a closed one answers 404 and simply isn't drawn. */
function usePart<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const load = useCallback(() => { call<T>('GET', path).then(setData).catch(() => setData(null)); }, [path]);
  useEffect(load, [load]);
  return { data, load };
}
type Plan = { stops: LrListing[]; route?: string };

export function LearnRouteHome({ navigation }: any) {
  const q = useGet<{ items: LrCategory[] }>('/learn-route/categories');
  return <Screen>
    <Header title={$t("app.learn.LearnRoute.title", "Learn Route")} sub={$t("app.learn.LearnRoute.sub", "Find a place or a course to learn")} />
    {q.err ? <LoadError msg={q.err} onRetry={q.load} /> : !q.data ? (q.wait ? <LoadState loading /> : null) : !q.data.items.length ? <Note text={$t("app.learn.LearnRoute.none", "Nothing here yet.")} /> :
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {q.data.items.map(c => <Chip key={c.id} label={c.name} onPress={() => navigation.navigate('LearnRouteList', { id: c.id, name: c.name })} />)}
      </View>}
    <SavedAndRoute navigation={navigation} />
    <MyCertificates navigation={navigation} />
    <HandyRow sec="work" ids={['75-attendance', 'marks-you-still-need', 'marks-for-each-hour', 'study-pairs']} navigation={navigation} />
  </Screen>;
}

function SavedAndRoute({ navigation }: any) {
  const saved = usePart<{ items: LrListing[] }>('/learn-route/saved'); const plan = usePart<Plan>('/learn-route/plan');
  useEffect(() => navigation?.addListener?.('focus', () => { saved.load(); plan.load(); }), [navigation, saved.load, plan.load]);
  const link = routeLink(plan.data);
  return <>
    {saved.data?.items.length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.learn.LearnRoute.saved", "Saved")}</Text>
      {saved.data.items.map(l => <Text key={l.id} style={[T.body, { marginTop: S.xs }]} onPress={() => navigation.navigate('LearnRouteDetail', { id: l.id })}>{l.name}</Text>)}</Card> : null}
    {plan.data?.stops.length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.learn.LearnRoute.my_route", "My route")}</Text>
      {plan.data.stops.map((l, i) => <Text key={l.id} style={[T.body, { marginTop: S.xs }]} onPress={() => navigation.navigate('LearnRouteDetail', { id: l.id })}>{i + 1}. {l.name}</Text>)}
      {link ? <Btn small kind="prism" title={$t("app.learn.LearnRoute.open_route", "Open the route in Maps")} onPress={() => { Linking.openURL(link).catch(() => undefined); }} style={{ marginTop: S.sm }} /> : null}</Card> : null}
  </>;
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
    {r.err ? <LoadError msg={r.err} onRetry={r.load} /> : !r.data ? (r.wait ? <LoadState loading /> : null) : !r.data.items.length ? <Note text={$t("app.learn.LearnRoute.nothing_found", "Nothing found.")} /> :
      r.data.items.map(l => <Card key={l.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('LearnRouteDetail', { id: l.id })}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, alignItems: 'center' }}>
          <Text style={[T.h3, { flexShrink: 1 }]}>{l.name}</Text><Tag label={PRICE_WORD[l.price]} />{l.featured ? <Tag label={$t("app.learn.LearnRoute.featured", "Featured")} /> : null}
        </View>
        {l.summary ? <Text style={T.small}>{l.summary}</Text> : null}
        {l.kind === 'physical' && l.address ? <Text style={T.small}>{l.address}</Text> : null}
      </Card>)}
  </Screen>;
}

/** Save, and add to My route: each shows only while its part is on (the server answers 404 otherwise). */
function KeepButtons({ l }: { l: LrListing }) {
  const saved = usePart<{ items: LrListing[] }>('/learn-route/saved'); const plan = usePart<Plan>('/learn-route/plan');
  const isSaved = !!saved.data?.items.some(x => x.id === l.id); const ids = plan.data?.stops.map(x => x.id) ?? []; const inPlan = ids.includes(l.id);
  return <>
    {saved.data ? <Btn small kind="ghost" title={isSaved ? $t("app.learn.LearnRoute.unsave", "Remove from saved") : $t("app.learn.LearnRoute.save", "Save")}
      onPress={() => { call(isSaved ? 'DELETE' : 'PUT', `/learn-route/saved/${encodeURIComponent(l.id)}`).then(saved.load).catch((e: any) => flash(e?.message || $t('app.ux6.not_saved', 'Not saved. Try again.'), 'err')); }} /> : null}
    {plan.data && l.kind === 'physical' ? <Btn small kind="ghost" title={inPlan ? $t("app.learn.LearnRoute.remove_stop", "Remove from my route") : $t("app.learn.LearnRoute.add_stop", "Add to my route")}
      onPress={() => { call('PUT', '/learn-route/plan', { stops: inPlan ? withoutStop(ids, l.id) : withStop(ids, l.id) }).then(plan.load).catch((e: any) => flash(e?.message || $t('app.ux6.not_saved', 'Not saved. Try again.'), 'err')); }} /> : null}
  </>;
}

type Cert = { id: string; course: string; status: 'waiting' | 'yes' | 'no' | 'back'; note: string; certificate?: string };
const K = 'app.learn.LearnRoute.';
function MyCertificates({ navigation }: any) {
  const { data, load } = usePart<{ items: Cert[] }>('/learn-route/certificates'); const got = (data?.items ?? []).filter(x => x.status === 'yes');
  useEffect(() => navigation?.addListener?.('focus', load), [navigation, load]);
  return got.length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t(K + 'certs', 'My certificates')}</Text>
    {got.map(x => <Text key={x.id} style={[T.body, { marginTop: S.xs }]} onPress={() => navigation.navigate('LearnRouteDetail', { id: x.id })}>{x.course}</Text>)}</Card> : null;
}

/** "I finished this course": proof, a check by a person, then a paper with a number (learnRouteCertificate; the server answers 404 while it is off). */
function Certificate({ l }: { l: LrListing }) {
  const { data, load } = usePart<{ items: Cert[] }>('/learn-route/certificates'); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [files, setFiles] = useState<string[]>([]);
  if (!data) return null;
  const c = data.items.find(x => x.id === l.id); const path = `/learn-route/listings/${encodeURIComponent(l.id)}/certificate`;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); load(); } catch (e) { show((e as Error).message, 'err'); } finally { setBusy(false); } };
  const add = () => run(async () => { const f = await pickEvidence(); if (f) setFiles(x => [...x, f]); });
  const save = () => run(async () => { const r = await call<{ pdf: string }>('GET', `/learn-route/certificates/${encodeURIComponent(l.id)}/pdf`); if (await saveFile(r.pdf, 'certificate', 'pdf', 'application/pdf')) show($t(K + 'cert_saved', 'Certificate saved')); });
  return <Card style={{ marginTop: S.sm }}>
    <Text style={T.h3}>{$t(K + 'cert', 'Certificate')}</Text>
    {c?.status === 'yes' ? <><Text style={[T.body, { marginTop: S.xs }]}>{$t(K + 'cert_yes', 'LoopVib saw your proof. Number:')} {c.certificate}</Text><Btn small kind="prism" title={$t(K + 'cert_save', 'Save the certificate')} disabled={busy} onPress={save} style={{ marginTop: S.sm }} /></>
      : c?.status === 'waiting' ? <><Text style={[T.body, { marginTop: S.xs }]}>{$t(K + 'cert_wait', 'Our team is looking at your proof.')}</Text><Btn small kind="ghost" title={$t(K + 'cert_back', 'Take it back')} disabled={busy} onPress={() => run(() => call('DELETE', path))} style={{ marginTop: S.sm }} /></>
      : <>{c?.note ? <Text style={[T.body, { marginTop: S.xs }]}>{c.note}</Text> : null}
        <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'cert_how', 'Finished this course? Add a photo or PDF that shows it. Only our team sees it. The course itself is given by its provider.')}</Text>
        {files.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'cert_files', 'Files added:')} {files.length}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
          <Btn small kind="ghost" title={$t(K + 'cert_add', 'Add a file')} disabled={busy || files.length >= 3} onPress={add} />
          <Btn small kind="prism" title={$t(K + 'cert_send', 'Send for a check')} disabled={busy || !files.length} onPress={() => run(async () => { await call('POST', path, { evidence: files }); setFiles([]); })} /></View></>}
    {toast}
  </Card>;
}

function LearnRouteDetailPage({ navigation, route }: any) {
  const r = useGet<LrListing>(route?.params?.id ? `/learn-route/listings/${encodeURIComponent(route.params.id)}` : null);
  const l = r.data;
  const word = { navigate: $t("app.learn.LearnRoute.navigate", "Navigate"), app: $t("app.learn.LearnRoute.open_app", "Open in the app"), open: $t("app.learn.LearnRoute.open_course", "Open course") };
  return <Screen>
    <Header title={l?.name ?? $t("app.learn.LearnRoute.title", "Learn Route")} />
    {r.err ? <LoadError msg={r.err} onRetry={r.load} /> : !l ? (r.wait ? <LoadState loading /> : null) : <Card>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}><Tag label={PRICE_WORD[l.price]} />{l.priceText ? <Tag label={l.priceText} /> : null}</View>
      {l.description ? <Text style={[T.body, { marginTop: S.sm }]}>{l.description}</Text> : null}
      {l.address ? <><Text style={[T.small, { marginTop: S.sm }]}>{l.address}</Text><OnMap place={l.address} /></> : null}
      {l.languages.length ? <Text style={T.small}>{l.languages.map(x => (LANG_NAMES as Record<string, string>)[x] ?? x).join(' · ')}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
        {actions(l).map(a => <Btn key={a.kind} small kind={a.kind === 'navigate' ? 'prism' : 'ghost'} title={word[a.kind]} onPress={() => { Linking.openURL(a.url).catch(() => a.kind === 'app' && l.open ? Linking.openURL(l.open) : undefined); }} />)}
        <KeepButtons l={l} />
        {l.share && hushShown() ? <Btn small kind="ghost" icon="send" title={$t("app.chat.screens.Chats.send_learn", "Send in Hush")} onPress={() => navigation.navigate('ShareToChat', { type: 'learn', id: l.id, title: l.name })} /> : null}
      </View>
    </Card>}
    {l ? <Certificate l={l} /> : null}
  </Screen>;
}
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const LearnRouteDetail = withParams(LearnRouteDetailPage, ['id'], 'Learn Route');
