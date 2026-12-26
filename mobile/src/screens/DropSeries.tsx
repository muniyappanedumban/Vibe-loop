/* Gap L850 creator series (tab vibeloop6): a creator's named lists of their own Drops. Viewers see only the Drops they may see (the
   server asks can_see for each), so a series of members-only Drops shows to members only. features.dropSeries, strict OFF (the route is
   wrapped in needs() in App.tsx). Server: backend/app/drop_series.py. route.params.cid = whose series; none = my own, with editing. */
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { call, online, useSession } from '../lib/api';
import { flash } from '../lib/flash';
import { t as $t } from '../lib/config';
import { Btn, Card, Chip, Field, Header, Screen, LoadState } from '../components/UI';
import { S, T } from '../theme/tokens';
import { dateTime } from '../lib/locale';
import { count } from '../lib/plural';
import { HandyRow } from '../handy/Row';

type Series = { id: string; title: string; count: number };
type Drop = { id: string; text?: string; kind?: string; at?: number; mediaKind?: string };

export function DropSeries({ route, navigation }: any) {
  const me = useSession(s => s.activeId) ?? ''; const cid: string = route?.params?.cid ?? me; const mine = cid === me;
  const [list, setList] = useState<Series[] | null>(null); const [open, setOpen] = useState<{ id: string; title: string; posts: Drop[] } | null>(null);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const [title, setTitle] = useState(''); const [mineDrops, setMineDrops] = useState<Drop[]>([]); const [pick, setPick] = useState<string[]>([]); const [editing, setEditing] = useState<string | null>(null);
  const load = () => { if (!online()) return; setErr(null); const no = (e: any) => setErr(e?.message ?? $t('app.screens.DropSeries.load_failed', "Couldn't load the series."));
    call<{ items: Series[] }>('GET', `/creators/${encodeURIComponent(cid)}/series`).then(r => setList(r.items)).catch(no);
    if (mine) call<{ items: Drop[] }>('GET', `/users/${encodeURIComponent(me)}/posts`).then(r => setMineDrops(r.items ?? [])).catch(no); };
  useEffect(load, [cid]);
  const show = (sid: string) => call<any>('GET', `/creators/${encodeURIComponent(cid)}/series/${sid}`).then(setOpen).catch((e: any) => setMsg(e?.message ?? $t('app.screens.DropSeries.open_failed', "Couldn't open it.")));
  const save = () => { setBusy(true); setMsg(null);
    const body = { title: title.trim(), postIds: pick };
    (editing ? call('PUT', `/me/drop-series/${editing}`, body) : call('POST', '/me/drop-series', body))
      .then(() => { setTitle(''); setPick([]); setEditing(null); setMsg($t('app.screens.DropSeries.saved', 'Series saved')); load(); })
      .catch((e: any) => setMsg(e?.message ?? $t('app.screens.DropSeries.not_saved', 'That didn’t save. Try again.'))).finally(() => setBusy(false)); };
  const remove = (sid: string) => { setBusy(true); call('DELETE', `/me/drop-series/${sid}`).then(() => { setOpen(null); load(); }).catch((e: any) => flash(e?.message || $t('app.ux6.not_removed', 'Not removed. Try again.'), 'err')).finally(() => setBusy(false)); };
  // without words: what it is and the day, so two photos aren't both called "photo"
  const label = (d: Drop) => (d.text ?? '').trim().slice(0, 40) || [d.mediaKind === 'video' || d.kind === 'motion' ? $t('app.screens.DropSeries.video', 'Video') : d.kind === 'thought' ? $t('app.screens.DropSeries.post', 'Post') : $t('app.screens.DropSeries.photo', 'Photo'), d.at ? dateTime(new Date(d.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : ''].filter(Boolean).join(' · ');
  /** The posts it has now come first: saving a new title must not empty it. */
  const edit = (s: Series) => { setBusy(true); setMsg(null); call<{ posts: Drop[] }>('GET', `/creators/${encodeURIComponent(cid)}/series/${s.id}`).then(r => { setPick(r.posts.map(x => x.id)); setTitle(s.title); setEditing(s.id); setMineDrops(l => [...r.posts.filter(x => !l.some(y => y.id === x.id)), ...l]); })
    .catch((e: any) => setMsg(e?.message ?? $t('app.screens.DropSeries.open_failed', "Couldn't open it."))).finally(() => setBusy(false)); };
  if (open) return <Screen>
    <Header title={open.title} sub={$t('app.screens.DropSeries.series', 'Series')} />
    <Btn small kind="ghost" title={$t('app.screens.DropSeries.back', 'All series')} onPress={() => setOpen(null)} />
    {open.posts.map(p => <Pressable key={p.id} onPress={() => navigation.navigate('PostDetail', { id: p.id })} accessibilityRole="button">
      <Card style={{ marginTop: S.sm }}><Text style={T.body}>{label(p)}</Text></Card></Pressable>)}
    {mine ? <Btn small kind="ghost" title={$t('app.screens.DropSeries.delete', 'Delete series')} disabled={busy} style={{ marginTop: S.md }} onPress={() => remove(open.id)} /> : null}
  </Screen>;
  return <Screen>
    <Header title={$t('app.screens.DropSeries.title', 'Series')} sub={mine ? $t('app.screens.DropSeries.sub_mine', 'Put your Drops in order. Members-only Drops show to your members only.') : undefined} />
    {err || !list?.length ? <LoadState loading={!list && !err} err={err} onRetry={load} offline={!online()} empty={$t('app.screens.DropSeries.none', 'No series yet.')} /> : null}
    {(list ?? []).map(s => <Card key={s.id} style={{ marginTop: S.sm }}>
      <Pressable onPress={() => show(s.id)} accessibilityRole="button"><Text style={T.h3}>{s.title}</Text><Text style={T.small}>{count(s.count, $t("app.screens.DropSeries.post_one", "post"), $t("app.screens.DropSeries.post_other", "posts"))}</Text></Pressable>
      {mine ? <Btn small kind="ghost" title={$t('app.screens.DropSeries.edit', 'Edit')} disabled={busy} onPress={() => edit(s)} style={{ marginTop: S.xs }} /> : null}
    </Card>)}
    {mine ? <Card style={{ marginTop: S.md }}>
      <Text style={T.h3}>{editing ? $t('app.screens.DropSeries.edit_title', 'Edit series') : $t('app.screens.DropSeries.new', 'New series')}</Text>
      <Field label={$t('app.screens.DropSeries.name', 'Title')} value={title} onChangeText={setTitle} maxLength={60} />
      <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.screens.DropSeries.pick', 'Tap Drops in the order you want them')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4 }}>{mineDrops.map(d => <Chip key={d.id} label={`${pick.includes(d.id) ? `${pick.indexOf(d.id) + 1}. ` : ''}${label(d)}`} active={pick.includes(d.id)}
        onPress={() => setPick(p => (p.includes(d.id) ? p.filter(x => x !== d.id) : p.length >= 50 ? p : [...p, d.id]))} />)}</View>
      <Btn title={$t('app.screens.DropSeries.save', 'Save series')} disabled={busy || !title.trim()} onPress={save} style={{ marginTop: S.sm }} />
    </Card> : null}
    {msg ? <Text style={[T.small, { marginTop: S.sm }]}>{msg}</Text> : null}<HandyRow sec="video" ids={['series-gap', 'story-order', 'drop-off-finder', 'caption-timing']} navigation={navigation} />
  </Screen>;
}
