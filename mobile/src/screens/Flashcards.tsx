// CAT10K M084 (vibeloop4): private flashcards with spaced repetition, progress and a daily revision reminder.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Field, Btn, Segmented, Toggle, useToast } from '../components/UI';
import { call } from '../lib/api';
import { FormErrors } from '../components/FormErrors';
import { Confetti } from '../components/Confetti';

export function Flashcards() {
  const { toast, show } = useToast();
  const [tab, setTab] = useState<'review' | 'add' | 'progress'>('review'); const [due, setDue] = useState<any[] | null>(null); const [flip, setFlip] = useState(false);
  const [front, setFront] = useState(''); const [back, setBack] = useState(''); const [subject, setSubject] = useState('');
  const [formErr, setFormErr] = useState<any>(null); const [party, setParty] = useState(0);
  const [prog, setProg] = useState<any>(null); const [rem, setRem] = useState<any>(null);
  const load = () => { call<any>('GET', '/me/flashcards?due=true').then(r => setDue(r.items)).catch(e => show(e.message, 'err'));
    call<any>('GET', '/me/study-progress').then(setProg).catch(() => {}); call<any>('GET', '/me/study-reminder').then(setRem).catch(() => {}); };
  useEffect(load, []);
  const grade = (result: string) => { const c = due![0]; setFlip(false); const last = due!.length === 1; call('POST', `/me/flashcards/${c.id}/review`, { result }).then(() => { if (last && result !== 'again') setParty(Date.now()); load(); }).catch(e => show(e.message, 'err')); };
  const add = () => call('POST', '/me/flashcards', { front, back, subject: subject || 'General' }).then(() => { setFront(''); setBack(''); setFormErr(null); show('Card added'); load(); }).catch(e => setFormErr(e));
  const c = due?.[0];
  return <Screen>
    <Header title="Flashcards" sub={due ? `${due.length} due now` : undefined} />
    <Segmented options={[{ key: 'review', label: 'Review' }, { key: 'add', label: 'Add' }, { key: 'progress', label: 'Progress' }]} value={tab} onChange={setTab as any} />
    {tab === 'review' ? (!due ? <Text style={T.small}>Loading…</Text> : !c ? <Text style={[T.small, { marginTop: 12 }]}>Nothing due — nice work.</Text> :
      <Card style={{ marginTop: 12, minHeight: 180 }} onPress={() => setFlip(!flip)}>
        <Text style={T.small}>{c.subject} · tap to {flip ? 'see question' : 'show answer'}</Text>
        <Text style={[T.h2 ?? T.h3, { marginTop: 10 }]}>{flip ? c.back : c.front}</Text>
        {flip ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 14 }}>
          <Btn small kind="ghost" title="Again" onPress={() => grade('again')} /><Btn small title="Good" onPress={() => grade('good')} /><Btn small kind="ghost" title="Easy" onPress={() => grade('easy')} /></View> : null}
      </Card>) : null}
    {tab === 'add' ? <Card style={{ marginTop: 12 }}>
      <FormErrors error={formErr} />
      <Field label="Question" value={front} onChangeText={setFront} maxLength={500} multiline />
      <Field label="Answer" value={back} onChangeText={setBack} maxLength={2000} multiline />
      <Field label="Subject" value={subject} onChangeText={setSubject} maxLength={40} />
      <Btn title="Add card" disabled={!front.trim() || !back.trim()} onPress={add} /></Card> : null}
    {tab === 'progress' ? <>
      {prog ? <Card style={{ marginTop: 12 }}><Text style={T.body}>{prog.cards} cards · {prog.mastered} mastered · {prog.reviewedThisWeek} reviews this week</Text>
        <Text style={T.small}>By stage: {prog.byBox.join(' · ')}</Text></Card> : null}
      {rem ? <Card style={{ marginTop: 10 }}><Toggle label="Daily revision reminder" value={rem.on} onChange={v => call<any>('PUT', '/me/study-reminder', { on: v, hourLocal: rem.hourLocal }).then(setRem).catch(e => show(e.message, 'err'))} />
        {rem.on ? <Segmented options={[{ key: '7', label: '7 am' }, { key: '13', label: '1 pm' }, { key: '19', label: '7 pm' }, { key: '21', label: '9 pm' }]} value={String(rem.hourLocal)}
          onChange={(v: any) => call<any>('PUT', '/me/study-reminder', { on: true, hourLocal: Number(v) }).then(setRem).catch(e => show(e.message, 'err'))} /> : null}</Card> : null}
    </> : null}
    <Confetti fire={party} />
    {toast}
  </Screen>;
}
