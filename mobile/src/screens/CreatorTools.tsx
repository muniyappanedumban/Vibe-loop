// Creator PRD tools (API backend/app/routes_creator_tools.py, switch creatorTools): your caption habits, best posting
// times, repeated-idea check, watermark, prompt and lesson templates, cited research and removal requests — all from
// your own data with plain rules, no AI.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useRefreshable } from '../lib/refreshScope';

const off = (e: any) => (e?.status === 404 ? 'This isn’t switched on yet.' : e?.message ?? 'Something went wrong');

export function CreatorTools({ navigation }: any) {
  const [cs, setCs] = useState<any>(null); const [bt, setBt] = useState<any>(null); const [lc, setLc] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const [idea, setIdea] = useState(''); const [hits, setHits] = useState<any[] | null>(null);
  const [wm, setWm] = useState<any>(null); const [edu, setEdu] = useState<any[]>([]); const [nx, setNx] = useState<string[]>([]); const [fans, setFans] = useState<any[]>([]); const [gaps, setGaps] = useState<any[]>([]); const { toast, show } = useToast();
  const load = () => {
    const main = call<any>('GET', '/me/caption-style').then(r => { setCs(r); setErr(null); });
    const rest = [call<any>('GET', '/me/best-times').then(setBt), call<any>('GET', '/me/loop-conversion').then(setLc), call<any>('GET', '/me/watermark').then(setWm),
      call<any>('GET', '/creator/templates/education').then(r => setEdu(r.items)), call<any>('GET', '/me/next-experiments').then(r => setNx(r.items)),
      call<any>('GET', '/me/top-fans').then(r => setFans(r.items)), call<any>('GET', '/me/content-gaps').then(r => setGaps(r.gaps))];
    return { main, rest };
  };
  useEffect(() => { const { main, rest } = load(); main.catch(e => setErr(off(e))); rest.forEach(p => p.catch(() => {})); }, []);
  // A card that is switched off (403, 404) isn't a failed refresh; anything else is, and what was shown stays.
  const pull = async () => { const { main, rest } = load(); const all = await Promise.allSettled([main, ...rest]); const bad = all.find((r): r is PromiseRejectedResult => r.status === 'rejected' && ![403, 404].includes(r.reason?.status)); if (bad) throw bad.reason; };
  const check = () => call<any>('POST', '/me/idea-check', { text: idea }).then(r => setHits(r.repeats)).catch(e => show(off(e), 'err'));
  const saveWm = (p: any) => call<any>('PUT', '/me/watermark', { ...wm, ...p }).then(r => { setWm(r); show('Watermark saved'); }).catch(e => show(off(e), 'err'));
  if (err) return <View style={{ flex: 1 }}><Screen onRefresh={pull}><Header title="Creator tools" /><Card><Text style={T.small}>{err}</Text></Card></Screen></View>;
  return (<View style={{ flex: 1 }}><Screen onRefresh={pull}>
    <Header title="Creator tools" sub="Patterns from your own Drops — rules, not guesses" />
    {nx.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>Try next</Text>{nx.map((t, i) => <Text key={i} style={[T.body, { marginTop: 4 }]}>• {t}</Text>)}</Card> : null}
    {cs?.drops ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>Your caption style</Text>
      <Text style={T.small}>Median {cs.medianChars} characters · {cs.avgWords} words · {Math.round(cs.withEmoji * 100)}% with emoji · {cs.avgHashtags} hashtags on average ({cs.drops} Drops)</Text></Card> : null}
    {bt?.slots?.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>When your Drops do best (IST)</Text>
      {bt.slots.map((s: any) => <Row key={s.day + s.hour} icon="clock" title={`${s.day} ${String(s.hour).padStart(2, '0')}:00`} sub={`${s.avgEngagement} avg engagement · ${s.drops} Drops`} />)}
      <Text style={[T.small, { marginTop: 4 }]}>{bt.caveat}</Text></Card> : null}
    <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 6 }]}>Have I done this idea before?</Text>
      <Field value={idea} onChangeText={setIdea} placeholder="Describe the idea in a few words" maxLength={300} />
      <Btn small title="Check" disabled={idea.trim().length < 5} onPress={check} style={{ marginTop: 6, alignSelf: 'flex-start' }} />
      {hits ? (hits.length ? hits.map(h => <Row key={h.postId} icon="undo" title={h.text} sub={`${Math.round(h.similarity * 100)}% similar`} onPress={() => navigation.navigate('PostDetail', { id: h.postId })} />) : <Text style={[T.small, { marginTop: 6 }]}>Looks fresh — nothing close in your past Drops.</Text>) : null}</Card>
    {wm ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 6 }]}>Watermark position</Text>
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{([['tl', 'Top left'], ['tr', 'Top right'], ['bl', 'Bottom left'], ['br', 'Bottom right']] as const).map(([k, l]) => <Chip key={k} label={l} active={wm.corner === k} onPress={() => saveWm({ corner: k })} />)}</View></Card> : null}
    {lc && lc.loops ? <Card style={{ marginBottom: 10 }}><Row icon="loops" title="Loop → public" sub={`${lc.released} of ${lc.loops} Loops released${lc.rate != null ? ` · ${Math.round(lc.rate * 100)}%` : ''}`} /></Card> : null}
    {edu.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>Lesson structures</Text>
      {edu.map(e => <Row key={e.key} icon="book" title={e.title} sub={e.steps.join(' → ')} />)}</Card> : null}
    {fans.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>Closest fans</Text>{fans.slice(0, 5).map(f => <Row key={f.handle} icon="heart" title={f.name} sub={`${f.handle} · strength ${f.strength}`} />)}</Card> : null}
    {gaps.length ? <Card style={{ marginBottom: 10 }}><Text style={[T.h3, { marginBottom: 4 }]}>Topics you've drifted from</Text>{gaps.slice(0, 5).map(g => <Row key={g.tag} icon="clock" title={`#${g.tag}`} sub={`${g.drops} Drops · last ${g.daysSince} days ago`} />)}</Card> : null}
    <Card><Row icon="flag" title="Removal requests" sub="People asking you to take a Drop down" onPress={() => navigation.navigate('RemovalRequests')} />
      <Row icon="book" title="Research notes" sub="Claims with a source and date" onPress={() => navigation.navigate('ResearchNotes')} /></Card>
  </Screen>{toast}</View>);
}

export function RemovalRequests() {
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const fetchData = () => call<any>('GET', '/me/removal-requests').then(r => setRows(r.items));
  useRefreshable(() => fetchData().then(() => setErr(null)), rows != null);
  const load = () => fetchData().catch(e => setErr(off(e)));
  useEffect(() => { load(); }, []);
  const decide = (id: string, status: 'removed' | 'kept') => call('POST', `/me/removal-requests/${id}`, { status }).then(() => { show(status === 'removed' ? 'Drop taken down' : 'Kept up — they were told'); load(); }).catch(e => show(off(e), 'err'));
  return (<View style={{ flex: 1 }}><Screen><Header title="Removal requests" />
    {err ? <Card><Text style={T.small}>{err}</Text></Card> : rows ? (rows.length ? rows.map(r => <Card key={r.id} style={{ marginBottom: 8 }}>
      <Text style={T.h3}>{r.from?.name ?? 'Someone'} · {r.reason.replace(/_/g, ' ')}</Text>{r.note ? <Text style={T.body}>{r.note}</Text> : null}
      {r.status === 'open' ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}><Btn small kind="danger" title="Take it down" onPress={() => decide(r.id, 'removed')} /><Btn small kind="ghost" title="Keep it" onPress={() => decide(r.id, 'kept')} /></View>
        : <Text style={[T.small, { marginTop: 6 }]}>{r.status === 'removed' ? 'Taken down' : 'Kept'}</Text>}</Card>) : <Text style={T.small}>No requests.</Text>) : null}
  </Screen>{toast}</View>);
}

export function ResearchNotes() {
  const [rows, setRows] = useState<any[] | null>(null); const [f, setF] = useState({ claim: '', sourceUrl: '', sourceDate: '' }); const { toast, show } = useToast();
  const fetchData = () => call<any>('GET', '/me/research').then(r => setRows(r.items));
  useRefreshable(fetchData, rows != null);
  const load = () => fetchData().catch(e => show(off(e), 'err'));
  useEffect(() => { load(); }, []);
  const add = () => call('POST', '/me/research', f).then(() => { setF({ claim: '', sourceUrl: '', sourceDate: '' }); load(); }).catch(e => show(e.message, 'err'));
  return (<View style={{ flex: 1 }}><Screen><Header title="Research notes" sub="Every claim needs a source and a date" />
    <Card style={{ marginBottom: 10 }}>
      <Field value={f.claim} onChangeText={claim => setF({ ...f, claim })} placeholder="The claim" maxLength={500} multiline />
      <Field value={f.sourceUrl} onChangeText={sourceUrl => setF({ ...f, sourceUrl })} placeholder="https://source" autoCapitalize="none" />
      <Field value={f.sourceDate} onChangeText={sourceDate => setF({ ...f, sourceDate })} placeholder="Source date YYYY-MM-DD" maxLength={10} />
      <Btn small title="Save" onPress={add} style={{ marginTop: 6, alignSelf: 'flex-start' }} /></Card>
    {rows?.slice().reverse().map(r => <Card key={r.id} style={{ marginBottom: 8 }}><Text style={T.body}>{r.claim}</Text><Text style={T.small}>{r.sourceUrl} · {r.sourceDate}</Text></Card>)}
  </Screen>{toast}</View>);
}
