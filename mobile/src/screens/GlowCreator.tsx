// Glow gaps batch 3 (tab vibeloop7; server backend/app/glow_creator.py and routes_creator_tools.py): media kit, per-Loop rules, the
// "worth your time?" question, private contact notes, spoken-word search, and the Memory screen's numbers from the server.
// Each reads its own switch with === true.
import { withParams } from '../components/RouteGuard';
import { noGreen } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, T, S } from '../theme/tokens';
import { Screen, Header, Card, Field, Btn, Row, Toggle, Chip, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { useSwitch } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { countWord } from '../lib/glowGaps';
import { MoodTimelineCard } from '../components/MoodTimelineCard';   // L1648

const Off = () => <Card><Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text></Card>;

/** L1548 */
export function MediaKit() {
  const on = useSwitch('mediaKit'); const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<any>('GET', '/me/media-kit').then(setD).catch(e => setErr(e?.message ?? 'Error')); }, [on]);
  return <Screen><Header title={$t("app.screens.GlowCreator.media_kit", "Media kit")} sub={$t("app.screens.GlowCreator.media_kit_sub", "Your own numbers to share with brands")} />
    <MoodTimelineCard />
    {!on ? <Off /> : err ? <Text style={T.small}>{err}</Text> : d ? <Mo motionKey="glow.r72_profile_creator_reach_bars_grow">
      <Card style={{ marginBottom: S.md }}>
        <Text style={T.h3}>{d.name} {d.handle}</Text>
        <Text style={T.body}>{countWord(d.followers, $t("app.screens.GlowCreator.follower", "follower"), $t("app.screens.GlowCreator.followers", "followers"))}</Text>
        <Text style={T.body}>{countWord(d.drops30, $t("app.screens.GlowCreator.drop", "Drop"), $t("app.screens.GlowCreator.drops", "Drops"))} · {countWord(d.views30, $t("app.glowGaps.view", "view"), $t("app.glowGaps.views", "views"))} {$t("app.screens.GlowCreator.in_30_days", "in 30 days")}</Text>
        {d.link ? <Text style={T.small}>{d.link}</Text> : null}
      </Card>
      {(d.top ?? []).map((p: any) => <Card key={p.id} style={{ marginBottom: S.sm }}><Text style={T.body} numberOfLines={2}>{p.text || p.kind}</Text>
        <Text style={T.small}>{countWord(p.views, $t("app.glowGaps.view", "view"), $t("app.glowGaps.views", "views"))}</Text></Card>)}
      <Text style={T.small}>{d.note}</Text>
    </Mo> : null}</Screen>;
}

/** L1618: the creator sets them; members read them. */
function LoopRulesPage({ route }: any) {
  const on = useSwitch('loopRules'); const id: string = route?.params?.loopId ?? ''; const mine = route?.params?.mine === true;
  const [d, setD] = useState<{ note: string; anonymous: boolean; textRequired: boolean } | null>(null); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (on && id) call<any>('GET', `/loops/${id}/rules`).then(setD).catch(e => setMsg(e?.message ?? 'Error')); }, [on, id]);
  const save = () => d && call<any>('PUT', `/loops/${id}/rules`, d).then(r => { setD(r); setMsg($t("app.screens.GlowCreator.saved", "Saved")); }).catch(e => setMsg(e?.message ?? 'Error'));
  return <Screen><Header title={$t("app.screens.GlowCreator.loop_rules", "Rules of this Loop")} />
    {!on ? <Off /> : d ? <Card>
      {mine ? <Field value={d.note} onChangeText={note => setD({ ...d, note })} placeholder={$t("app.screens.GlowCreator.rules_note", "A note for members")} maxLength={500} multiline /> : <Text style={T.body}>{d.note || $t("app.screens.GlowCreator.no_note", "No note.")}</Text>}
      <Row icon="lock" title={$t("app.screens.GlowCreator.allow_anonymous", "Reactions may be anonymous")} right={<Toggle value={d.anonymous} onChange={v => mine && setD({ ...d, anonymous: v })} label={$t("app.screens.GlowCreator.allow_anonymous", "Reactions may be anonymous")} />} />
      <Row icon="chat" title={$t("app.screens.GlowCreator.text_required", "A few words with each reaction")} right={<Toggle value={d.textRequired} onChange={v => mine && setD({ ...d, textRequired: v })} label={$t("app.screens.GlowCreator.text_required", "A few words with each reaction")} />} />
      {mine ? <Btn title={$t("app.screens.GlowCreator.save", "Save")} onPress={save} style={{ marginTop: S.sm }} /> : null}
      {msg ? <Text style={T.small}>{msg}</Text> : null}
    </Card> : msg ? <Text style={T.small}>{msg}</Text> : null}</Screen>;
}

/** L1542: asked under a Drop that is not one's own. */
export function WorthAsk({ postId, mine }: { postId: string; mine: boolean }) {
  const on = useSwitch('viewerSurvey'); const [done, setDone] = useState(false);
  if (!on || mine) return null;
  if (done) return <Text style={[T.small, { margin: S.sm }]}>{$t("app.screens.GlowCreator.thanks", "Thanks. This helps what you see next.")}</Text>;
  const answer = (yes: boolean) => call('POST', `/posts/${postId}/worth`, { yes }).then(() => setDone(true)).catch(() => setDone(true));
  return <Card style={{ marginTop: S.sm }}><Text style={T.body}>{$t("app.screens.GlowCreator.worth_q", "Was this worth your time?")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginTop: S.xs }}>
      <Chip label={$t("app.screens.GlowCreator.yes", "Yes")} onPress={() => answer(true)} /><Chip label={$t("app.screens.GlowCreator.no", "No")} onPress={() => answer(false)} />
    </View></Card>;
}

/** L1699: only the writer ever sees it. */
function ContactNotePage({ route }: any) {
  const on = useSwitch('contactNotes'); const uid: string = route?.params?.userId ?? ''; const name: string = route?.params?.name ?? '';
  const [d, setD] = useState<{ nick: string; note: string; color: string | null } | null>(null); const [msg, setMsg] = useState<string | null>(null); const [bad, setBad] = useState<string | null>(null);
  // The form opens only when the note was read: Save on an empty form deletes the note.
  const load = useCallback(() => { setD(null); setBad(null); if (on && uid) call<any>('GET', `/me/contacts/${uid}/note`).then(setD).catch((e: any) => setBad(e?.message ?? 'Error')); }, [on, uid]); useEffect(load, [load]);
  const empty = !d?.nick.trim() && !d?.note.trim() && !d?.color;
  const save = () => (empty ? call('DELETE', `/me/contacts/${uid}/note`).then(() => setD({ nick: '', note: '', color: null })) : call<any>('PUT', `/me/contacts/${uid}/note`, d).then(setD))
    .then(() => setMsg(empty ? $t("app.screens.GlowCreator.cleared", "Cleared") : $t("app.screens.GlowCreator.saved", "Saved"))).catch(e => setMsg(e?.message ?? 'Error'));
  const COLORS = [C.violet, C.tangerine, noGreen('#0EA5A0'), C.lime, C.pink];
  return <Screen><Header title={name || $t("app.screens.GlowCreator.contact", "Contact")} sub={$t("app.screens.GlowCreator.contact_sub", "Only you see this")} />
    {!on ? <Off /> : !d ? <LoadState loading={!bad && !!uid} err={bad} onRetry={load} /> : <Card>
      <Field value={d.nick} onChangeText={nick => setD({ ...d, nick })} placeholder={$t("app.screens.GlowCreator.nickname", "Nickname")} maxLength={40} />
      <Field value={d.note} onChangeText={note => setD({ ...d, note })} placeholder={$t("app.screens.GlowCreator.note", "Note")} maxLength={500} multiline />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginVertical: S.sm }}>{COLORS.map(c => <Chip key={c} label={c === d.color ? '*' : ' '} color={c} active={c === d.color} onPress={() => setD({ ...d, color: c === d.color ? null : c })} />)}</View>
      <Btn title={$t("app.screens.GlowCreator.save", "Save")} onPress={save} />
      {msg ? <Text style={T.small}>{msg}</Text> : null}
    </Card>}</Screen>;
}

/** L1592 */
export function SpokenSearch({ navigation }: any) {
  const on = useSwitch('spokenSearch'); const [q, setQ] = useState(''); const [items, setItems] = useState<any[] | null>(null); const [bad, setBad] = useState<string | null>(null);
  const go = () => { setBad(null); return call<any>('GET', `/glow/spoken?q=${encodeURIComponent(q.trim())}`).then(r => setItems(r.items)).catch((e: any) => { setItems(null); setBad(e?.message ?? 'Error'); }); };
  return <Screen><Header title={$t("app.screens.GlowCreator.spoken_title", "Search what was said")} sub={$t("app.screens.GlowCreator.spoken_sub", "Words spoken in videos, from their captions")} />
    {!on ? <Off /> : <>
      <Field value={q} onChangeText={setQ} placeholder={$t("app.screens.GlowCreator.spoken_q", "Words")} maxLength={60} />
      <Btn title={$t("app.screens.GlowLists.search", "Search")} disabled={q.trim().length < 3} onPress={go} style={{ marginVertical: S.sm }} />
      {(items ?? []).map(p => <Card key={p.id} style={{ marginBottom: S.sm }}><Text style={T.body} onPress={() => navigation.navigate('PostDetail', { id: p.id })} numberOfLines={2}>{p.text || $t("app.screens.GlowLists.a_drop", "A Drop")}</Text></Card>)}
      {bad ? <LoadState err={bad} onRetry={go} /> : items && !items.length ? <LoadState empty={$t("app.screens.GlowLists.no_drops", "Nothing here yet.")} /> : null}
    </>}</Screen>;
}

/** L1643: the Memory screen's server part (creator tools: what worked, when). */
export function ServerMemory() {
  const on = useSwitch('creatorTools'); const [f, setF] = useState<any[] | null>(null); const [t, setT] = useState<any[] | null>(null);
  useEffect(() => { if (!on) return; call<any>('GET', '/me/proven-formats').then(r => setF(r.formats ?? [])).catch(() => setF([])); call<any>('GET', '/me/best-times').then(r => setT(r.slots ?? [])).catch(() => setT([])); }, [on]);
  if (!on || (!f?.length && !t?.length)) return null;
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.screens.GlowCreator.from_your_drops", "From your Drops")}</Text>
    {(f ?? []).slice(0, 3).map(x => <Text key={x.format} style={T.small}>{x.format}: {x.avgEngagement}</Text>)}
    {(t ?? []).slice(0, 3).map(x => <Text key={`${x.day}${x.hour}`} style={T.small}>{x.day} {x.hour}:00 · {x.avgEngagement}</Text>)}
  </Card>;
}

/** Entry points with their own switch: a profile's "more" menu, a Loop's page. */
export function ContactNoteRow({ userId, name, navigation }: { userId: string; name: string; navigation: any }) {
  const on = useSwitch('contactNotes');
  return on ? <Row icon="text" title={$t("app.screens.GlowCreator.nickname_and_note", "Nickname and note")} sub={$t("app.screens.GlowCreator.contact_sub", "Only you see this")} onPress={() => navigation.navigate('ContactNote', { userId, name })} /> : null;
}
export function LoopRulesLink({ loopId, mine, navigation }: { loopId: string; mine: boolean; navigation: any }) {
  const on = useSwitch('loopRules');
  return on ? <Btn kind="ghost" icon="shield" title={$t("app.screens.GlowCreator.loop_rules", "Rules of this Loop")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('LoopRules', { loopId, mine })} /> : null;
}

/** L1055: when the creator's audience is active (server audience_hours.py on refs/keep/vl9tab-search-all, features.audienceHours OFF). India time. */
export function ActiveHoursCard() {
  const on = useSwitch('audienceHours'); const [d, setD] = useState<any>(null);
  useEffect(() => { if (on) call<any>('GET', '/me/insights/active-hours').then(setD).catch(() => setD(null)); }, [on]);
  if (!on || !d) return null;
  const hours: number[] = Array.isArray(d.hours) ? d.hours : []; const top = Math.max(1, ...hours);
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.screens.GlowCreator.active_hours", "Active hours")}</Text>
    {!d.enough ? <Text style={T.small}>{$t("app.screens.GlowCreator.not_enough_activity", "Not enough activity yet")}</Text> : <Mo motionKey="glow.r72_profile_creator_reach_bars_grow">
      {hours.map((v, h) => <View key={h} style={{ flexDirection: 'row', alignItems: 'center', marginVertical: 1 }} accessibilityLabel={`${h}:00 ${v}%`}>
        <Text style={[T.small, { width: 40 }]}>{`${h}:00`}</Text>
        <View style={{ height: 8, borderRadius: 4, width: `${Math.max(2, (v / top) * 70)}%`, backgroundColor: h === d.best ? C.violet : C.violetSoft }} />
        <Text style={[T.small, { marginLeft: 6 }]}>{h === d.best ? `${v}% · ${$t("app.screens.GlowCreator.best_hour", "best")}` : `${v}%`}</Text>
      </View>)}
      <Text style={T.small}>{$t("app.screens.GlowCreator.active_hours_note", "Share of your audience active in each hour, India time, last 28 days")}</Text>
    </Mo>}
  </Card>;
}
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const LoopRules = withParams(LoopRulesPage, ['loopId'], 'Rules of this Loop');
export const ContactNote = withParams(ContactNotePage, ['userId'], 'Contact');
