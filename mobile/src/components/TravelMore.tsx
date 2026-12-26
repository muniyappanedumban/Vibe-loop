// Travel ideas of 21 Dec (vibeloop8; travelPhrases, travelGems, travelReelPlan, all OFF): a language card per state typed by our team,
// hidden gems from our own map, and trip stops from the words of a post. Each shows only when admin and the person have it on.
import React, { useState } from 'react';
import { t as $t } from '../lib/config';
import { T } from '../theme/tokens';
import { Btn, Card, Field, Row, Section, useToast } from './UI';
import { call } from '../lib/api';
import { mapLink, useTravelOn } from '../lib/travel';
import { Linking, Text } from 'react-native';
import { myPlace } from '../screens/Travel';

type Place = { id: string; name: string; kind: string; lat: number; lng: number; about?: string };

export function TravelMore() {
  const phr = useTravelOn('travelPhrases', 'glow'), gem = useTravelOn('travelGems', 'glow'), reel = useTravelOn('travelReelPlan', 'glow'); const { toast: toastEl, show: toast } = useToast();
  const [state, setState] = useState(''); const [words, setWords] = useState<{ en: string; local: string; say: string }[] | null>(null);
  const [gems, setGems] = useState<Place[] | null>(null); const [text, setText] = useState(''); const [stops, setStops] = useState<Place[] | null>(null);
  const err = (e: any) => toast(e?.message ?? 'Not loaded', 'err');
  if (!phr && !gem && !reel) return null;
  return <>
    {toastEl}
    {phr ? <Section title={$t('app.components.TravelMore.phrases', 'Language card')}><Card>
      <Field label={$t('app.components.TravelMore.state', 'State')} value={state} onChangeText={setState} maxLength={40} placeholder={$t("app.components.TravelMore.tamil_nadu", "Tamil Nadu")} />
      <Btn small title={$t('app.components.TravelMore.show', 'Show words')} disabled={!state.trim()} onPress={() => call<any>('GET', `/travel/phrases/${encodeURIComponent(state.trim())}`).then(r => setWords(r.phrases)).catch(err)} />
      {words?.length === 0 ? <Text style={T.small}>{$t('app.components.TravelMore.none', 'No words for this state yet.')}</Text> : null}
      {words?.map((w, i) => <Row key={i} icon="globe" title={`${w.en} — ${w.local}`} sub={w.say} />)}</Card></Section> : null}
    {gem ? <Section title={$t('app.components.TravelMore.gems', 'Hidden gems near you')}><Card>
      <Btn small title={$t('app.components.TravelMore.find', 'Find near me')} onPress={async () => { const at = await myPlace(); if (!at) return toast($t('app.components.TravelMore.noplace', 'Allow your place to find gems'), 'err'); call<any>('GET', `/travel/gems?lat=${at.lat}&lng=${at.lng}`).then(r => setGems(r.gems)).catch(err); }} />
      {gems?.length === 0 ? <Text style={T.small}>{$t('app.components.TravelMore.nogems', 'Nothing hidden near you yet.')}</Text> : null}
      {gems?.map(g => <Row key={g.id} icon="flag" title={g.name} sub={g.about} onPress={() => Linking.openURL(mapLink(g.lat, g.lng))} />)}</Card></Section> : null}
    {reel ? <Section title={$t('app.components.TravelMore.reel', 'Plan from a post')}><Card>
      <Field label={$t('app.components.TravelMore.paste', 'Paste the words of a post')} value={text} onChangeText={setText} maxLength={4000} multiline />
      <Btn small title={$t('app.components.TravelMore.stops', 'Find the stops')} disabled={!text.trim()} onPress={() => call<any>('POST', '/travel/plan-from-post', { text }).then(r => setStops(r.stops)).catch(err)} />
      {stops?.length === 0 ? <Text style={T.small}>{$t('app.components.TravelMore.nostops', 'No places of our map in these words.')}</Text> : null}
      {stops?.map((s, i) => <Row key={s.id} icon="compass" title={`${i + 1}. ${s.name}`} sub={s.kind} onPress={() => Linking.openURL(mapLink(s.lat, s.lng))} />)}</Card></Section> : null}
  </>;
}
