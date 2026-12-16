// Guides of the shop: the list, one film, its small question (server: shop_guides.py; switch shopGuides, OFF).
// Route: ShopGuides { side: 'store' | 'driver' | 'buyer', store?: the store's id, must?: true when a step asked for them }
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { Btn, Card, Header, LoadState, Screen, Section, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { saveFile } from '../lib/savePng';
import { C, R, S, T } from '../theme/tokens';
import { GuideFilm, GuidePicture } from './GuideFilm';
import { after, mixed, mustLeft, type Guide, type Side } from './guideRules';
import { Off, failed, useLoad } from './storeKit';

const K = 'app.shop.guide.';

/** The question after a film. A must-see one needs the right answer; in the others a wrong one is only put right. */
function Question({ g, busy, onAnswer, onAgain }: { g: Guide; busy: boolean; onAnswer: (n: number) => void; onAgain: () => void }) {
  const [said, setSaid] = useState<number | null>(null); const wrong = said != null && said !== 0;
  return <Card><Text style={[T.h2, { marginBottom: S.md }]} accessibilityRole="header">{g.ask}</Text>
    {mixed(g.id, g.answers.length).map(n => { const shown = said != null && (n === 0 ? !g.must || said === 0 : n === said); return <Pressable key={n} accessibilityRole="radio" accessibilityState={{ selected: said === n, disabled: said != null }} disabled={busy || said != null} onPress={() => { setSaid(n); if (n === 0 || !g.must) onAnswer(n); }}
      style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 52, padding: S.md, marginBottom: S.sm, borderRadius: R.lg, borderWidth: shown ? 2 : 1, borderColor: shown ? (n === 0 ? C.violet : C.danger) : C.line }}>
      <Text style={[T.body, { flex: 1 }]}>{g.answers[n]}</Text>{shown ? <Icon name={n === 0 ? 'check' : 'close'} size={18} color={n === 0 ? C.violet : C.danger} /> : null}</Pressable>; })}
    {wrong && g.must ? <><Text style={[T.body, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{$t(K + 'not_quite', 'Not quite. Look at it once more, then answer again.')}</Text><Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'again', 'See it again')} onPress={onAgain} /></> : null}</Card>;
}

export function ShopGuides({ navigation, route }: any) {
  const p = route?.params ?? {}, side: Side = p.side === 'store' || p.side === 'driver' ? p.side : 'buyer', store = side === 'store' && p.store ? String(p.store) : '';
  const shop = useSwitch('shop'), part = useSwitch('shopGuides'), on = shop && part; const { toast, show } = useToast();
  const l = useLoad(on ? () => call<{ guides: Guide[] }>('GET', `/shop/guides?side=${side}${store ? `&store=${encodeURIComponent(store)}` : ''}`).then(r => r.guides) : null, [on, side, store]);
  const [id, setId] = useState<string | null>(null), [step, setStep] = useState<'film' | 'ask' | 'done'>('film'), [busy, setBusy] = useState(false), [round, setRound] = useState(0);
  const gs = l.v ?? [], g = gs.find(x => x.id === id) ?? null, left = mustLeft(gs), title = $t(K + 'title', 'Guides');
  const start = (x: string) => { setId(x); setStep('film'); setRound(r => r + 1); };
  const save = async (answer: number | null) => { if (!g || busy) return; setBusy(true); try { await call('POST', `/shop/guides/${encodeURIComponent(g.id)}/seen`, { answer }); l.set(gs.map(x => (x.id === g.id ? { ...x, seen: true } : x))); setStep('done'); } catch (e) { show(failed(e), 'err'); setStep('film'); setRound(r => r + 1); } setBusy(false); };
  const video = async () => { if (!g || busy) return; setBusy(true); try { const v = await call<{ mp4: string }>('POST', `/shop/guides/${encodeURIComponent(g.id)}/film`, {}, 200000); if (await saveFile(v.mp4, `guide-${g.scene}`, 'mp4', 'video/mp4')) show($t(K + 'video_saved', 'Video saved')); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  if (!on) return <Off title={title} />;
  if (g) { const then = after(gs, g.id), must = g.must && !g.seen;
    return <View style={{ flex: 1 }}><Screen><Header title={g.title} sub={must ? $t(K + 'must', 'Please see it to the end') : undefined} right={<Btn small kind="ghost" title={$t(K + 'all', 'All guides')} onPress={() => setId(null)} />} />
      {step === 'film' ? <GuideFilm key={`${g.id}.${round}`} g={g} held={must} onEnd={() => (g.ask && g.answers.length > 1 ? setStep('ask') : save(null))} /> : null}
      {step !== 'film' && g.ask && g.answers.length > 1 ? <Question key={`${g.id}.${round}`} g={g} busy={busy} onAnswer={save} onAgain={() => start(g.id)} /> : null}
      {step === 'done' ? <View style={{ gap: S.sm, marginTop: S.lg }}>{then ? <Btn title={$t(K + 'next_guide', 'Next: {name}').replace('{name}', then.title)} onPress={() => start(then.id)} /> : null}
        {p.must && !left.length ? <Btn title={$t(K + 'go_on', 'Go on')} onPress={() => navigation.goBack()} /> : null}<Btn kind="ghost" title={$t(K + 'see_again', 'See it again')} onPress={() => start(g.id)} /><Btn kind="ghost" icon="download" title={busy ? $t(K + 'making', 'Making the video…') : $t(K + 'save_video', 'Save as a video')} disabled={busy} onPress={video} /></View> : null}
    </Screen>{toast}</View>; }
  const line = (x: Guide) => <Card key={x.id} style={{ marginBottom: S.sm }} onPress={() => start(x.id)}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><GuidePicture g={x} /><View style={{ flex: 1 }}><Text style={T.h3}>{x.title}</Text>
    <Text style={T.small}>{[$t(K + 'secs', '{n} seconds').replace('{n}', String(x.seconds)), x.seen ? $t(K + 'seen', 'Seen') : ''].filter(Boolean).join(', ')}</Text></View><Icon name={x.seen ? 'check' : 'play'} size={20} color={C.violet} /></View></Card>;
  const rest = gs.filter(x => !left.includes(x));
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={side === 'store' ? $t(K + 'for_store', 'For my store') : side === 'driver' ? $t(K + 'for_driver', 'For delivery people') : $t(K + 'for_buyer', 'How shopping works')} />
    {!l.v || l.err ? <LoadState loading={!l.v && !l.err} err={l.err} onRetry={l.load} offline={!online()} /> : null}
    {l.v && !gs.length ? <Text style={T.body}>{$t(K + 'none', 'No guides yet. Ask in Help when something is not clear.')}</Text> : null}
    {left.length ? <Section title={$t(K + 'first', 'See these first')}>{left.map(line)}</Section> : p.must && gs.length ? <Card style={{ marginBottom: S.md }}><Text style={[T.body, { marginBottom: S.sm }]}>{$t(K + 'all_seen', 'You have seen what you need.')}</Text><Btn title={$t(K + 'go_on', 'Go on')} onPress={() => navigation.goBack()} /></Card> : null}
    {rest.length ? (left.length ? <Section title={$t(K + 'more', 'More guides')}>{rest.map(line)}</Section> : <>{rest.map(line)}</>) : null}
  </Screen>{toast}</View>;
}
