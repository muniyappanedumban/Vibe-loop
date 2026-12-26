// Interactive Blink stickers: shown on a Blink in the viewer (answer once), and an editor for your own live Blinks.
import { many } from '../lib/plural';
import { Ev } from '../lib/motionEvent';
import { linkInk } from '../lib/linkInk';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useState } from 'react';
import { withParams } from './RouteGuard';
import { View, Text, Pressable, TextInput, StyleSheet, Linking } from 'react-native';
import { C, S, T, INK_ON_LIGHT } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, LoadError, Row, useToast } from './UI';
import { FieldRow } from './FieldRow';
import { call, online } from '../lib/api';
import { ago } from '../lib/util';
import { Mo } from '../lib/motionKit';
import { FlipClock, HypeSlider, LivePoll } from './engines/StoryParts';

type Kind = 'quiz' | 'poll' | 'slider' | 'question' | 'countdown' | 'link' | 'mention' | 'music';
type Sticker = { id: string; kind: Kind; config: any; answered: boolean; mine: any; responses: number; counts?: number[] | null; average?: number | null; reminders?: number };

const left = (ms: number) => { const s = Math.max(0, Math.floor((ms - Date.now()) / 1000)); const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60); return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m ${s % 60}s`; };

// R72 (vibeloop7): one motion per sticker kind, literal keys (OFF by default). mention plays on appear, the others when the viewer answers.
function StickerMo({ s, children }: { s: Sticker; children: React.ReactNode }) {
  const t = s.answered;
  if (s.kind === 'mention') return <Mo motionKey="glow.r72_blinks_stories_mention_sticker_wiggle">{children}</Mo>;
  if (s.kind === 'quiz') return <Mo motionKey="glow.r72_blinks_stories_quiz_sticker_reveal" trigger={t}>{children}</Mo>;
  if (s.kind === 'slider') return <Mo motionKey="glow.r72_blinks_stories_slider_sticker_fill" trigger={t}>{children}</Mo>;
  if (s.kind === 'question') return <Mo motionKey="glow.r72_blinks_stories_question_sticker_flip" trigger={t}>{children}</Mo>;
  if (s.kind === 'link') return <Mo motionKey="glow.r72_blinks_stories_link_sticker_lift" trigger={t}>{children}</Mo>;
  return <>{children}</>;
}

export function BlinkStickers({ sparkId, mine }: { sparkId: string; mine: boolean }) {
  const [items, setItems] = useState<Sticker[]>([]); const [err, setErr] = useState('');
  useEffect(() => { setItems([]); if (!online()) return; call<Sticker[]>('GET', `/sparks/${sparkId}/stickers`).then(setItems).catch(() => setItems([])); }, [sparkId]);
  const answer = async (s: Sticker, body: any) => {
    try { const r = await call<Sticker>('POST', `/stickers/${s.id}/answer`, body); setItems(x => x.map(y => (y.id === s.id ? r : y))); setErr(''); } catch (e: any) { setErr(e.message); }
  };
  if (!items.length) return null;
  return (
    <View style={{ gap: 10, marginTop: 14 }}>
      {items.map(s => <StickerMo key={s.id} s={s}><StickerCard s={s} on={sparkId} mine={mine} onAnswer={b => answer(s, b)} onCounts={counts => setItems(x => x.map(y => (y.id === s.id ? { ...y, counts, responses: counts[0] + counts[1] } : y)))} /></StickerMo>)}
      {err ? <Text style={st.err}>{err}</Text> : null}
    </View>
  );
}

function StickerCard({ s, on, mine, onAnswer, onCounts }: { s: Sticker; /** the story it is on */ on: string; mine: boolean; onAnswer: (b: any) => void; onCounts: (n: number[]) => void }) {
  const [text, setText] = useState(''); const [val, setVal] = useState(50); const [, tick] = useState(0);
  useEffect(() => { if (s.kind !== 'countdown') return; const t = setInterval(() => tick(n => n + 1), 1000); return () => clearInterval(t); }, [s.kind]);
  const can = !mine && !s.answered; const hype = useSwitch('hypeSlider'), flip = useSwitch('flipCountdown'), livePoll = useSwitch('pollLive');      // the social engines, 26 Dec (OFF)
  if (s.kind === 'poll') return <LivePoll id={on} sticker={s.id} live={livePoll} poll={{ q: s.config.prompt, a: s.config.options[0], b: s.config.options[1], va: s.counts?.[0] ?? 0, vb: s.counts?.[1] ?? 0 }} vote={s.mine ? (s.mine.option ? 'b' : 'a') : undefined} mine={mine} onVote={k => onAnswer({ option: k === 'a' ? 0 : 1 })} onCount={(va, vb) => onCounts([va, vb])} />;
  if (s.kind === 'slider' && hype) return <HypeSlider prompt={s.config.prompt} emoji={s.config.emoji} value={s.mine?.value ?? null} average={s.average} can={can} answers={s.responses} onSend={v => onAnswer({ value: v })} />;
  if (s.kind === 'music') return (   // R72 (features.musicSticker OFF): one of our own sounds; the bars are drawn, not the sound's levels
    <View accessibilityLabel={`Sound: ${s.config.title}`} style={{ alignSelf: 'center', flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: 'rgba(255,255,255,.92)', borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, marginVertical: 4 }}>
      <Mo motionKey="glow.r72_blinks_stories_music_sticker_bars"><View style={{ flexDirection: 'row', gap: 2, alignItems: 'flex-end', height: 14 }}>{[6, 12, 9, 14].map((h, k) => <View key={k} style={{ width: 3, height: h, borderRadius: 2, backgroundColor: '#111' }} />)}</View></Mo>
      <Text style={{ flexShrink: 1, fontWeight: '800', color: '#111' }}>♪ {String(s.config.title ?? '')}</Text>
    </View>);
  if (s.kind === 'mention') return (
    <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} onPress={() => { try { require('../../App').navRef?.navigate?.('CreatorProfile', { id: s.config.userId }); } catch {} }} accessibilityRole="button" accessibilityLabel={`Mentioned ${s.config.name}`}
      style={{ alignSelf: 'center', backgroundColor: 'rgba(255,255,255,.92)', borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, marginVertical: 4 }}>
      <Text style={{ fontWeight: '800', color: '#111' }}>@{String(s.config.handle ?? '').replace(/^@/, '')}</Text>
    </Pressable>);
  if (s.kind === 'quiz') {
    const total = (s.counts ?? []).reduce((a, b) => a + b, 0);
    return (
      <View style={st.card}>
        <Text style={st.q}>{s.config.prompt}</Text>
        {s.config.options.map((o: string, i: number) => {
          const chosen = s.mine?.option === i; const right = s.config.correct === i; const pct = s.counts && total ? Math.round((100 * s.counts[i]) / total) : null;
          return (
            <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} key={i} disabled={!can} onPress={() => onAnswer({ option: i })} style={[st.opt, chosen && { borderColor: right ? C.lime : C.danger }]} accessibilityRole="button" accessibilityLabel={`Answer ${o}`}>
              {pct != null ? <View style={[st.fill, { width: `${pct}%`, backgroundColor: right ? 'rgba(200,244,90,.5)' : C.violetSoft }]} /> : null}
              <Text style={{ fontWeight: '700', flex: 1, color: INK_ON_LIGHT }}>{o}{right && s.config.correct != null ? '  ✓' : ''}</Text>
              {pct != null ? <Text style={{ fontWeight: '700', color: INK_ON_LIGHT }}>{pct}%</Text> : null}
            </Pressable>
          );
        })}
      </View>
    );
  }
  if (s.kind === 'slider') {
    const steps = [0, 25, 50, 75, 100];
    return (
      <View style={st.card}>
        <Text style={st.q}>{s.config.prompt}</Text>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 6 }}>
          {steps.map(v => (
            <Pressable hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} accessibilityRole="button" key={v} disabled={!can} onPress={() => setVal(v)} accessibilityLabel={`${v} percent`} style={[st.emojiStep, val === v && can && { backgroundColor: C.violetSoft }]}>
              <Text style={{ fontSize: 14 + v / 6 }}>{s.config.emoji}</Text>
            </Pressable>
          ))}
        </View>
        {can ? <Btn small title={$t("app.components.BlinkStickers.send", "Send")} onPress={() => onAnswer({ value: val })} style={{ marginTop: 8 }} />
          : <Text style={st.meta}>{[s.average != null ? $t('app.components.BlinkStickers.average', 'Average {n}%').replace('{n}', String(s.average)) : '', s.mine ? $t('app.components.BlinkStickers.you_said', 'you {n}%').replace('{n}', String(s.mine.value)) : '', many(s.responses, $t('app.components.BlinkStickers.n_answers_1', '{n} answer'), $t('app.components.BlinkStickers.n_answers', '{n} answers'))].filter(Boolean).join(' · ')}</Text>}
      </View>
    );
  }
  if (s.kind === 'question') {
    return (
      <View style={st.card}>
        <Text style={st.q}>{s.config.prompt}</Text>
        {can ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}>
          <TextInput value={text} onChangeText={setText} placeholder={$t("app.components.BlinkStickers.type_your_answer", "Type your answer")} maxLength={280} style={st.input} placeholderTextColor="#A6A2BC" />
          <Btn small title={$t("app.components.BlinkStickers.send", "Send")} disabled={!text.trim()} onPress={() => onAnswer({ text })} />
        </View> : <Text style={st.meta}>{mine ? many(s.responses, $t('app.components.BlinkStickers.n_answers_1', '{n} answer'), $t('app.components.BlinkStickers.n_answers', '{n} answers')) : $t('app.components.BlinkStickers.answer_sent', 'Answer sent')}</Text>}
      </View>
    );
  }
  if (s.kind === 'countdown' && flip) return <FlipClock prompt={s.config.prompt} endsAt={s.config.endsAt} tint={s.config.tint}>{can ? <Btn small kind="ghost" icon="bell" title={$t("app.components.BlinkStickers.remind_me", "Remind me")} onPress={() => onAnswer({})} style={{ backgroundColor: '#fff' }} /> : <Text style={[st.meta, { color: '#fff' }]}>{(s.reminders === 1 ? $t('app.components.BlinkStickers.one_waiting', '1 person is waiting') : $t('app.components.BlinkStickers.waiting', '{n} people are waiting')).replace('{n}', String(s.reminders ?? 0))}{s.answered ? ` · ${$t('app.components.BlinkStickers.youre_in', "you're in")}` : ''}</Text>}</FlipClock>;
  if (s.kind === 'countdown') {
    return (
      <View style={st.card}>
        <Text style={st.q}>{s.config.prompt}</Text>
        <Ev motionKey="glow.blink_countdown" kind="pop" trigger={left(s.config.endsAt)}><Text style={[T.h2, { textAlign: 'center' }]}>{left(s.config.endsAt)}</Text></Ev>
        {can ? <Btn small kind="ghost" title={$t("app.components.BlinkStickers.remind_me", "Remind me")} onPress={() => onAnswer({})} /> : <Text style={st.meta}>{many(s.reminders ?? 0, $t('app.components.BlinkStickers.n_reminders_1', '{n} reminder'), $t('app.components.BlinkStickers.n_reminders', '{n} reminders'))}{s.answered ? ` · ${$t('app.components.BlinkStickers.you_in', 'you’re in')}` : ''}</Text>}
      </View>
    );
  }
  return (
    <Pressable style={[st.card, { alignItems: 'center' }]} onPress={() => { if (can) onAnswer({}); Linking.openURL(s.config.url).catch(() => {}); }} accessibilityRole="link">
      <Text style={{ fontWeight: '700', color: linkInk() }}>{s.config.label}</Text>
    </Pressable>
  );
}

// Editor: add stickers to one of your live Blinks, see responses.
const KINDS: Kind[] = ['poll', 'quiz', 'slider', 'question', 'countdown', 'link', 'mention', 'music'];
const kindName = (k: Kind) => { const K = 'app.components.BlinkStickers.kind_'; return ({ poll: $t(K + 'poll', 'Poll'), quiz: $t(K + 'quiz', 'Quiz'), slider: $t(K + 'slider', 'Slider'), question: $t(K + 'question', 'Question'), countdown: $t(K + 'countdown', 'Countdown'), link: $t(K + 'link', 'Link'), mention: $t(K + 'mention', 'Mention'), music: $t(K + 'music', 'Music') } as Record<Kind, string>)[k]; };
export const BlinkStickersEdit = withParams(BlinkStickersEditScreen, ['id'], 'Blink');
function BlinkStickersEditScreen({ route }: any) {
  const id: string = route?.params?.id; const { toast, show } = useToast();
  const [items, setItems] = useState<Sticker[]>([]); const [kind, setKind] = useState<Kind>('quiz'); const pollOn = useSwitch('pollLive');
  const [prompt, setPrompt] = useState(''); const [opts, setOpts] = useState(['', '']); const [correct, setCorrect] = useState(0);
  const [emoji, setEmoji] = useState('😍'); const [hours, setHours] = useState(24); const [url, setUrl] = useState('https://'); const [label, setLabel] = useState('');
  const flip = useSwitch('flipCountdown'); const [tint, setTint] = useState('Coral'); const [resp, setResp] = useState<Record<string, any[]>>({}); const [err, setErr] = useState('');
  const musicOn = useConfig(c => (c.cfg.features as any).musicSticker === true); const [soundId, setSoundId] = useState<string | null>(null); const [sounds, setSounds] = useState<{ id: string; title: string }[]>([]);   // R72, OFF
  const findSounds = (q: string) => call<{ items: any[] }>('GET', `/sounds?q=${encodeURIComponent(q)}`).then(r => setSounds(r.items.filter(x => x.source === 'original' && x.status === 'active'))).catch(() => setSounds([]));
  const load = () => { setErr(''); return call<Sticker[]>('GET', `/sparks/${id}/stickers`).then(setItems).catch(e => setErr(e.message)); };
  useEffect(() => { if (online()) load(); else setErr('Sign in to add stickers.'); }, [id]);
  const add = async () => {
    const body: any = { kind, prompt };
    if (kind === 'quiz') Object.assign(body, { options: opts.filter(o => o.trim()), correct });
    if (kind === 'poll') body.options = opts.slice(0, 2);
    if (kind === 'slider') body.emoji = emoji;
    if (kind === 'countdown') { body.endsAt = Date.now() + hours * 3_600_000; if (flip) body.tint = tint; }
    if (kind === 'link') Object.assign(body, { url, label });
    if (kind === 'mention') body.handle = label.trim();
    if (kind === 'music') { if (!soundId) return show('Pick a sound first', 'err'); body.soundId = soundId; }
    try { await call('POST', `/sparks/${id}/stickers`, body); setPrompt(''); setOpts(['', '']); load(); show('Sticker added'); } catch (e: any) { show(e.message, 'err'); }
  };
  const showResp = (sid: string) => call<any[]>('GET', `/stickers/${sid}/responses`).then(r => setResp(x => ({ ...x, [sid]: r }))).catch(e => show(e.message, 'err'));
  return (
    <Screen>
      <Header title={$t("app.components.BlinkStickers.blink_stickers", "Blink stickers")} sub={$t("app.components.BlinkStickers.up_to_3_per_blink_answers_are_visible_on", "Up to 3 per Blink. Answers are visible only to you.")} />
      {err ? <LoadError msg={err} onRetry={online() ? load : undefined} style={{ marginVertical: S.md }} /> : null}
      {items.map(s => (
        <Card key={s.id} style={{ marginBottom: S.sm }}>
          <Row title={`${kindName(s.kind)}: ${s.config.prompt ?? s.config.label ?? s.config.title ?? s.config.name ?? ''}`} sub={many(s.responses, $t('app.components.BlinkStickers.n_responses_1', '{n} response'), $t('app.components.BlinkStickers.n_responses', '{n} responses'))} onPress={() => showResp(s.id)} />
          {(resp[s.id] ?? []).map((r, i) => <Text key={i} style={[T.small, { marginTop: 4 }]}>{r.handle}: {r.value.text ?? (r.value.option != null ? s.config.options?.[r.value.option] : r.value.value != null ? `${r.value.value}%` : '✓')} · {ago(r.at)}</Text>)}
        </Card>
      ))}
      {!err && items.length < 3 ? (
        <Card>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{KINDS.filter(k => (k !== 'music' || musicOn) && (k !== 'poll' || pollOn)).map(k => <Chip key={k} label={kindName(k)} active={kind === k} onPress={() => setKind(k)} />)}</View>
          {kind === 'mention' ? <Field label={$t("app.components.BlinkStickers.mention_id", "Mention @ID")} value={label} onChangeText={setLabel} autoCapitalize="none" placeholder="@friend" maxLength={40} /> : null}
          {kind === 'music' ? <><Field label={$t("app.components.BlinkStickers.find_our_sound", "Find one of our own sounds")} value={label} onChangeText={v => { setLabel(v); if (v.trim().length >= 2) findSounds(v.trim()); }} maxLength={60} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{sounds.map(x => <Chip key={x.id} label={x.title} active={soundId === x.id} onPress={() => setSoundId(x.id)} />)}</View></> : null}
          {kind !== 'link' && kind !== 'mention' && kind !== 'music' ? <Field label={$t("app.components.BlinkStickers.question_title", "Question / title")} value={prompt} onChangeText={setPrompt} maxLength={120} /> : null}
          {kind === 'poll' ? [0, 1].map(i => <Field key={i} label={(i ? $t('app.components.BlinkStickers.answer_two', 'Second answer') : $t('app.components.BlinkStickers.answer_one', 'First answer'))} value={opts[i]} onChangeText={v => setOpts(x => x.map((y, j) => (j === i ? v : y)))} maxLength={40} />) : null}
          {kind === 'quiz' ? (<>
            {opts.map((o, i) => (
              <FieldRow key={i}>
                <View style={{ flex: 1 }}><Field label={`Option ${i + 1}`} value={o} onChangeText={v => setOpts(x => x.map((y, j) => (j === i ? v : y)))} maxLength={60} /></View>
                <Chip label={correct === i ? 'Correct' : 'Mark correct'} active={correct === i} onPress={() => setCorrect(i)} />
              </FieldRow>
            ))}
            {opts.length < 4 ? <Btn small kind="ghost" title={$t("app.components.BlinkStickers.add_option", "Add option")} onPress={() => setOpts(x => [...x, ''])} /> : null}
          </>) : null}
          {kind === 'slider' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{['😍', '🔥', '😂', '😮', '💜'].map(e => <Chip key={e} label={e} active={emoji === e} onPress={() => setEmoji(e)} />)}</View> : null}
          {kind === 'countdown' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{[1, 6, 24, 72].map(h => <Chip key={h} label={`${h}h`} active={hours === h} onPress={() => setHours(h)} />)}</View> : null}
          {kind === 'countdown' && flip ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{([['Coral', $t('app.components.BlinkStickers.coral', 'Coral')], ['Lagoon', $t('app.components.BlinkStickers.lagoon', 'Lagoon')], ['Violet', $t('app.components.BlinkStickers.violet', 'Violet')]] as const).map(([k, l]) => <Chip key={k} label={l} active={tint === k} onPress={() => setTint(k)} />)}</View> : null}
          {kind === 'link' ? (<><Field label={$t("app.components.BlinkStickers.link_https_only", "Link (https only)")} value={url} onChangeText={setUrl} autoCapitalize="none" maxLength={300} /><Field label={$t("app.components.BlinkStickers.button_text", "Button text")} value={label} onChangeText={setLabel} maxLength={40} /></>) : null}
          <Btn title={$t("app.components.BlinkStickers.add_sticker", "Add sticker")} icon="plus" onPress={add} />
        </Card>
      ) : null}
      {toast}
    </Screen>
  );
}

const st = liveSheet(() => StyleSheet.create({
  card: { backgroundColor: 'rgba(255,255,255,0.94)', borderRadius: 20, padding: 12 },
  q: { fontWeight: '700', fontSize: 15, textAlign: 'center', marginBottom: 8, color: C.ink },
  opt: { flexDirection: 'row', alignItems: 'center', borderRadius: 14, borderWidth: 2, borderColor: C.line, paddingHorizontal: 12, paddingVertical: 10, marginTop: 6, overflow: 'hidden' },
  fill: { position: 'absolute', left: 0, top: 0, bottom: 0 },
  emojiStep: { padding: 6, borderRadius: 12 },
  meta: { fontSize: 12, fontWeight: '700', color: C.inkSoft, textAlign: 'center', marginTop: 6 },
  input: { flex: 1, height: 40, borderRadius: 12, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: 10, fontSize: 14, color: C.ink },
  err: { color: '#fff', fontWeight: '700', textAlign: 'center' },
}));
