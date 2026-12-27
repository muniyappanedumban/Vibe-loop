// Creator PRD tools (API backend/app/routes_creator_tools.py, switch creatorTools): your caption habits, best posting
// times, repeated-idea check, watermark, prompt and lesson templates, cited research and removal requests — all from
// your own data with plain rules, no AI.
import { arrows } from '../lib/rtlRules';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, LoadError, LoadState, Row, useToast } from '../components/UI';
import { call } from '../lib/api';
import { LearnRows } from './CreatorLearn';
import { showIsoDate, toIsoDate } from '../lib/whenField';

const off = (e: any) => (e?.status === 404 ? 'This isn’t switched on yet.' : e?.message ?? 'Something went wrong');

export function CreatorTools({ navigation }: any) {
  const [cs, setCs] = useState<any>(null); const [bt, setBt] = useState<any>(null); const [lc, setLc] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const [idea, setIdea] = useState(''); const [hits, setHits] = useState<any[] | null>(null);
  const [wm, setWm] = useState<any>(null); const [edu, setEdu] = useState<any[]>([]); const [nx, setNx] = useState<string[]>([]); const [fans, setFans] = useState<any[]>([]); const [gaps, setGaps] = useState<any[]>([]); const { toast, show } = useToast();
  const read = () => { setErr(null);
    call<any>('GET', '/me/caption-style').then(setCs).catch(e => setErr(off(e)));
    call<any>('GET', '/me/best-times').then(setBt).catch(() => {}); call<any>('GET', '/me/loop-conversion').then(setLc).catch(() => {});
    call<any>('GET', '/me/watermark').then(setWm).catch(() => {}); call<any>('GET', '/creator/templates/education').then(r => setEdu(r.items)).catch(() => {});
    call<any>('GET', '/me/next-experiments').then(r => setNx(r.items)).catch(() => {}); call<any>('GET', '/me/top-fans').then(r => setFans(r.items)).catch(() => {}); call<any>('GET', '/me/content-gaps').then(r => setGaps(r.gaps)).catch(() => {});
  };
  useEffect(read, []);
  const check = () => call<any>('POST', '/me/idea-check', { text: idea }).then(r => setHits(r.repeats)).catch(e => show(off(e), 'err'));
  const saveWm = (p: any) => call<any>('PUT', '/me/watermark', { ...wm, ...p }).then(r => { setWm(r); show('Watermark saved'); }).catch(e => show(off(e), 'err'));
  if (err) return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorTools.creator_tools", "Creator tools")} /><LoadError msg={err} onRetry={read} /></Screen></View>;
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.CreatorTools.creator_tools", "Creator tools")} sub={$t("app.screens.CreatorTools.patterns_from_your_own_drops_rules_not_g", "Patterns from your own Drops — rules, not guesses")} />
    {nx.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>{$t("app.screens.CreatorTools.try_next", "Try next")}</Text>{nx.map((t, i) => <Text key={i} style={[T.body, { marginTop: 4 }]}>• {t}</Text>)}</Card> : null}
    {cs?.drops ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>{$t("app.screens.CreatorTools.your_caption_style", "Your caption style")}</Text>
      <Text style={T.small}>{$t("app.screens.CreatorTools.median", "Median")} {cs.medianChars} {$t("app.screens.CreatorTools.characters", "characters ·")} {cs.avgWords} {$t("app.screens.CreatorTools.words", "words ·")} {Math.round(cs.withEmoji * 100)}% with emoji · {cs.avgHashtags} {$t("app.screens.CreatorTools.hashtags_on_average", "hashtags on average (")}{cs.drops} {$t("app.screens.CreatorTools.drops", "Drops)")}</Text></Card> : null}
    {bt?.slots?.some((x: any) => x.avgEngagement > 0) ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>{$t("app.screens.CreatorTools.when_your_drops_do_best_ist", "When your Drops do best (IST)")}</Text>
      {bt.slots.filter((x: any) => x.avgEngagement > 0).map((s: any) => <Row key={s.day + s.hour} icon="clock" title={`${s.day} ${String(s.hour).padStart(2, '0')}:00`} sub={`${s.avgEngagement} avg engagement · ${s.drops} posts`} />)}
      <Text style={[T.small, { marginTop: 4 }]}>{bt.caveat}</Text></Card> : null}
    <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.CreatorTools.have_i_done_this_idea_before", "Have I done this idea before?")}</Text>
      <Field value={idea} onChangeText={setIdea} placeholder={$t("app.screens.CreatorTools.describe_the_idea_in_a_few_words", "Describe the idea in a few words")} maxLength={300} />
      <Btn small title={$t("app.screens.CreatorTools.check", "Check")} disabled={idea.trim().length < 5} onPress={check} style={{ marginTop: 6, alignSelf: 'flex-start' }} />
      {hits ? (hits.length ? hits.map(h => <Row key={h.postId} icon="undo" title={h.text} sub={`${Math.round(h.similarity * 100)}% similar`} onPress={() => navigation.navigate('PostDetail', { id: h.postId })} />) : <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.CreatorTools.looks_fresh_nothing_close_in_your_past_d", "Looks fresh — nothing close in your past Drops.")}</Text>) : null}</Card>
    {wm ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.CreatorTools.watermark_position", "Watermark position")}</Text>
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{([['tl', 'Top left'], ['tr', 'Top right'], ['bl', 'Bottom left'], ['br', 'Bottom right']] as const).map(([k, l]) => <Chip key={k} label={l} active={wm.corner === k} onPress={() => saveWm({ corner: k })} />)}</View></Card> : null}
    {lc && lc.loops ? <Card style={{ marginBottom: 10 }}><Row icon="loops" title={$t("app.screens.CreatorTools.loop_public", "Loop → public")} sub={`${lc.released} of ${lc.loops} Loops released${lc.rate != null ? ` · ${Math.round(lc.rate * 100)}%` : ''}`} /></Card> : null}
    {edu.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>{$t("app.screens.CreatorTools.lesson_structures", "Lesson structures")}</Text>
      {edu.map(e => <Row key={e.key} icon="book" title={e.title} sub={arrows(e.steps.join(' → '))} />)}</Card> : null}
    {fans.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>{$t("app.screens.CreatorTools.closest_fans", "Closest fans")}</Text>{fans.slice(0, 5).map(f => <Row key={f.handle} icon="heart" title={f.name} sub={`${f.handle} · strength ${f.strength}`} />)}</Card> : null}
    {gaps.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>{$t("app.screens.CreatorTools.topics_you_ve_drifted_from", "Topics you've drifted from")}</Text>{gaps.slice(0, 5).map(g => <Row key={g.tag} icon="clock" title={`#${g.tag}`} sub={`${g.drops} posts · last ${g.daysSince} days ago`} />)}</Card> : null}
    <Card><Row icon="film" title={$t("app.screens.CreatorTools.planning", "Planning")} sub={$t("app.screens.CreatorTools.series_outlines_reviews", "Series, outlines and reviews")} onPress={() => navigation.navigate('CreatorPlan')} />
      <LearnRows navigation={navigation} />
      <Row icon="flag" title={$t("app.screens.CreatorTools.removal_requests", "Removal requests")} sub={$t("app.screens.CreatorTools.people_asking_you_to_take_a_drop_down", "People asking you to take a Drop down")} onPress={() => navigation.navigate('RemovalRequests')} />
      <Row icon="book" title={$t("app.screens.CreatorTools.research_notes", "Research notes")} sub={$t("app.screens.CreatorTools.claims_with_a_source_and_date", "Claims with a source and date")} onPress={() => navigation.navigate('ResearchNotes')} /></Card>
  </Screen>{toast}</View>);
}

export function RemovalRequests() {
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); return call<any>('GET', '/me/removal-requests').then(r => setRows(r.items)).catch(e => setErr(off(e))); };
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  const decide = (id: string, status: 'removed' | 'kept') => call('POST', `/me/removal-requests/${id}`, { status }).then(() => { show(status === 'removed' ? 'Post taken down' : 'Kept up — they were told'); load(); }).catch(e => show(off(e), 'err'));
  return (<View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorTools.removal_requests", "Removal requests")} />
    {err ? <LoadError msg={err} onRetry={load} /> : rows ? (rows.length ? rows.map(r => <Card key={r.id} style={{ marginBottom: 8 }}>
      <Text style={T.h3}>{r.from?.name ?? 'Someone'} · {r.reason.replace(/_/g, ' ')}</Text>{r.note ? <Text style={T.body}>{r.note}</Text> : null}
      {r.status === 'open' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="danger" title={$t("app.screens.CreatorTools.take_it_down", "Take it down")} onPress={() => decide(r.id, 'removed')} /><Btn small kind="ghost" title={$t("app.screens.CreatorTools.keep_it", "Keep it")} onPress={() => decide(r.id, 'kept')} /></View>
        : <Text style={[T.small, { marginTop: 6 }]}>{r.status === 'removed' ? 'Taken down' : 'Kept'}</Text>}</Card>) : <Text style={T.small}>{$t("app.screens.CreatorTools.no_requests", "No requests.")}</Text>) : <LoadState loading />}
  </Screen>{toast}</View>);
}

export function ResearchNotes() {
  const [rows, setRows] = useState<any[] | null>(null); const [f, setF] = useState({ claim: '', sourceUrl: '', sourceDate: '' }); const [no, setNo] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setNo(null); return call<any>('GET', '/me/research').then(r => setRows(r.items)).catch(e => setNo(off(e))); };
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  const add = () => { const sourceDate = toIsoDate(f.sourceDate); if (!sourceDate) return show('Write the date as DD-MM-YYYY, for example 24-12-2026', 'err');
    return call('POST', '/me/research', { ...f, sourceDate }).then(() => { setF({ claim: '', sourceUrl: '', sourceDate: '' }); load(); }).catch(e => show(e.message, 'err')); };
  return (<View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorTools.research_notes", "Research notes")} sub={$t("app.screens.CreatorTools.every_claim_needs_a_source_and_a_date", "Every claim needs a source and a date")} />
    <Card style={{ marginBottom: 10 }}>
      <Field value={f.claim} onChangeText={claim => setF({ ...f, claim })} placeholder={$t("app.screens.CreatorTools.the_claim", "The claim")} maxLength={500} multiline />
      <Field value={f.sourceUrl} onChangeText={sourceUrl => setF({ ...f, sourceUrl })} placeholder={$t("app.screens.CreatorTools.https_source", "https://source")} autoCapitalize="none" />
      <Field value={f.sourceDate} onChangeText={sourceDate => setF({ ...f, sourceDate })} placeholder={$t("app.screens.CreatorTools.source_date_dd_mm_yyyy", "Source date DD-MM-YYYY")} maxLength={10} />
      <Btn small title={$t("app.screens.CreatorTools.save", "Save")} onPress={add} style={{ marginTop: 6, alignSelf: 'flex-start' }} /></Card>
    {no || !rows ? <LoadState loading={!no} err={no} onRetry={load} /> : null}
    {rows?.slice().reverse().map(r => <Card key={r.id} style={{ marginBottom: 8 }}><Text style={T.body}>{r.claim}</Text><Text style={T.small}>{r.sourceUrl} · {showIsoDate(r.sourceDate)}</Text><Btn small kind="ghost" title={$t("app.screens.CreatorTools.delete", "Delete")} onPress={() => call('DELETE', `/me/research/${r.id}`).then(load).catch(e => show(off(e), 'err'))} style={{ alignSelf: 'flex-start', marginTop: 6 }} /></Card>)}
  </Screen>{toast}</View>);
}
