// RJI AI (owner GO 12 Dec): the assistant's chat, settings and plans screens. Skyline tokens when features.skyline is on; today's look otherwise.
// Everything is OFF until features.rji is on, and each engine has its own switch; the server answers 404 then and the screen says so.
// Replies are labelled automated. Nothing here sends, publishes or pays: actions are drafts the person approves.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { Screen, Header, Card, Btn, Chip, Field, Row, ToggleRow, Tag, useToast, LoadState } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';
import * as Speech from 'expo-speech';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { uploadMedia } from '../lib/uploads';
import { AudioPlayer } from '../components/AudioPlayer';

type Reply = { text: string; label: string; intent: string; source: string; model: string | null; actions: { label: string; route: string }[] };
type Line = { from: 'user' | 'rji'; text: string; label?: string; source?: string; actions?: Reply['actions'] };
type Status = { on: boolean; name: string; tier?: string; stopped?: boolean; ownAiOff?: boolean; engines?: Record<string, boolean>; features?: Record<string, { name: string; value: string | number; used: number; engineOn: boolean }>; settings?: Settings };
type Settings = { switches: Record<string, boolean>; approval: 'suggest' | 'approve' | 'auto'; paused: boolean; lang: string; voice: string; model: string; autoDetect?: boolean; saveVoiceTranscripts?: boolean; speechRate?: number };
type Speak = { engine: 'server' | 'device' | 'none'; url?: string; text?: string; lang: string; rate?: number };
type VoiceTurn = { heard: string; heardLang?: string; conversationId: string | null; reply: Reply | null; speak: Speak | null; stored: boolean; message?: string };
const LANGS: [string, string][] = [['en-IN', 'English'], ['hi-IN', 'हिन्दी'], ['ta-IN', 'தமிழ்'], ['te-IN', 'తెలుగు'], ['kn-IN', 'ಕನ್ನಡ'], ['ml-IN', 'മലയാളം'], ['mr-IN', 'मराठी'], ['bn-IN', 'বাংলা'], ['gu-IN', 'ગુજરાતી'], ['pa-IN', 'ਪੰਜਾਬੀ'], ['or-IN', 'ଓଡ଼ିଆ']];
type Plans = { mine: { tier: string; name: string; paid: { tier: string; endsAt: number; source: string } | null; bundled: string | null }; note: string; tiers: { tier: string; name: string; month: number; year: number; trialDays: number; blurb: string; features: Record<string, string | number> }[] };
const QUICK = ['Summarise my reminders', 'Remind me to call the customer at 5 pm', 'Remember my shop closes on Sunday', 'How do I get my payout?'];
const rupees = (m: number) => m ? `₹${(m / 100).toLocaleString('en-IN')}` : '₹0';

function useSky() { const sky = useSkyline('glow'); return { sky, accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft, surface: sky?.c.surface ?? C.surface, radius: sky?.radius.card ?? 16 }; }

export function RjiAi({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rjiChat === true);
  const k = useSky(); const { toast, show } = useToast();
  const [st, setSt] = useState<Status | null>(null); const [cid, setCid] = useState<string | null>(null); const [lines, setLines] = useState<Line[]>([]); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<Status>('GET', '/rji/status').then(setSt).catch(e => setErr(e?.message ?? 'Could not load')); }, [on]);
  if (!on) return <Screen><Header title="RJI AI" /><Text style={T.small}>{$t('app.screens.RjiAi.off', 'RJI AI is not available right now.')}</Text></Screen>;
  const send = (text?: string) => { const t = (text ?? txt).trim(); if (!t || busy) return; setBusy(true); setTxt(''); setErr(null); setLines(l => [...l, { from: 'user', text: t }]);
    call<{ conversationId: string; reply: Reply }>('POST', '/rji/chat', { text: t, conversationId: cid }).then(r => { setCid(r.conversationId); setLines(l => [...l, { from: 'rji', text: r.reply.text, label: r.reply.label, source: r.reply.source, actions: r.reply.actions }]); })
      .catch(e => setErr(e?.message ?? 'Not sent. Please try again.')).finally(() => setBusy(false)); };
  const voiceOn = useConfig(x => (x.cfg.features as any).rjiVoice === true); const [heardUrl, setHeardUrl] = useState<string | null>(null);
  const voiceTurn = async (f: { uri: string; durationSec: number }) => { setBusy(true); setErr(null);
    try { const up = await uploadMedia(f.uri, 'audio/m4a', 'voice.m4a'); const r = await call<VoiceTurn>('POST', '/rji/voice/turn', { url: up.url, conversationId: cid });
      if (!r.reply) { setErr(r.message ?? 'Not heard'); return; }
      if (r.conversationId) setCid(r.conversationId);
      setLines(l => [...l, { from: 'user', text: r.heard }, { from: 'rji', text: r.reply!.text, label: r.reply!.label, source: r.reply!.source, actions: r.reply!.actions }]);
      if (r.speak?.engine === 'device' && r.speak.text) Speech.speak(r.speak.text, { language: r.speak.lang, rate: r.speak.rate ?? 1 });
      else if (r.speak?.engine === 'server' && r.speak.url) setHeardUrl(r.speak.url);
    } catch (e: any) { setErr(e?.message ?? 'Not sent. Please try again.'); } finally { setBusy(false); } };
  const rec = useVoiceRecorder(voiceTurn, m => setErr(m));
  useEffect(() => () => { Speech.stop(); }, []);
  const tier = st?.tier ?? 'free'; const chat = st?.features?.chat;
  return <View style={{ flex: 1 }}><Screen>
    <Header title="RJI AI" sub={$t('app.screens.RjiAi.sub', 'Your assistant · automated · never shares passwords, OTPs or card numbers')}
      right={<Chip label={tier === 'free' ? 'Free Lifetime' : tier[0].toUpperCase() + tier.slice(1)} active color={k.accent} onPress={() => navigation.navigate('RjiPlans')} />} />
    {st?.stopped ? <Tag label="Paused by VibeLoop" color={C.pink} bg="#FFE4E8" /> : null}
    {st?.ownAiOff ? <Card><Text style={T.small}>{$t('app.screens.RjiAi.ownoff', 'AI features are off in your settings. Turn them on under Settings → AI to use RJI AI.')}</Text></Card> : null}
    {chat ? <Text style={[T.small, { color: k.soft, marginBottom: 6 }]}>{typeof chat.value === 'number' ? `${chat.used} of ${chat.value} messages today` : ''}</Text> : null}
    {lines.length === 0 ? <Card><Text style={[T.body, { color: k.ink }]}>{$t('app.screens.RjiAi.hello', 'Hi, I am RJI AI. I can set reminders, remember things for you, find help, and chat. Anything that sends, posts or pays waits for your OK.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>{QUICK.map(q => <Chip key={q} label={q} color={k.accent} onPress={() => send(q)} />)}</View></Card> : null}
    {lines.map((l, i) => <View key={i} style={{ alignSelf: l.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '86%', marginBottom: 8 }}>
      <View style={{ backgroundColor: l.from === 'user' ? k.accent : k.surface, borderRadius: k.radius, padding: 12 }}>
        <Text style={{ color: l.from === 'user' ? '#fff' : k.ink, fontSize: 15, lineHeight: 22 }}>{l.text}</Text>
        {l.from === 'rji' ? <Text style={{ color: k.soft, fontSize: 11, marginTop: 4 }}>{l.label}{l.source && l.source !== 'rules' ? ` · ${l.source} model` : ''}</Text> : null}
        {l.actions?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{l.actions.map(a => <Chip key={a.route} label={a.label} color={k.accent} onPress={() => { const [r, p] = a.route.split(':'); navigation.navigate(r, p ? { slug: p } : undefined); }} />)}</View> : null}
      </View></View>)}
    {heardUrl ? <AudioPlayer url={heardUrl} title="RJI AI" start /> : null}
    {err ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}
    {rec.on ? <Text style={[T.small, { color: k.accent }]}>{$t('app.screens.RjiAi.listening', 'Listening… tap the mic again to send. Nothing is kept unless you turned transcripts on.')}</Text> : null}
    <Field placeholder={$t('app.screens.RjiAi.ask', 'Ask RJI AI')} value={txt} onChangeText={setTxt} onSubmitEditing={() => send()} returnKeyType="send" />
    <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}><Btn title={busy ? '…' : $t('app.screens.RjiAi.send', 'Send')} onPress={() => send()} disabled={busy || !txt.trim()} small style={{ flex: 1 }} />
      {voiceOn && st?.settings?.switches?.voice !== false ? <Btn icon="mic" title={rec.on ? $t('app.screens.RjiAi.stop', 'Send') : $t('app.screens.RjiAi.speak', 'Speak')} kind={rec.on ? 'danger' : 'ghost'} small disabled={busy}
        onPress={() => { if (rec.on) rec.stop(true); else if (st?.settings?.switches?.microphone === false) { setErr($t('app.screens.RjiAi.micoff', 'Turn on Microphone access in RJI AI Settings first.')); } else rec.start(); }} /> : null}
      <Btn title={$t('app.screens.RjiAi.settings', 'Settings')} kind="ghost" small onPress={() => navigation.navigate('RjiSettings')} /></View>
  </Screen>{toast}</View>;
}

const GROUPS: [string, [string, string][]][] = [
  ['Assistant', [['chat', 'AI Chat'], ['voice', 'Voice assistant'], ['microphone', 'Microphone access'], ['voiceReplies', 'Voice replies'], ['support', 'Help and support by RJI AI']]],
  ['Automation', [['autoReply', 'Automatic replies'], ['autoComments', 'Automatic comments'], ['autoPost', 'Automatic posting'], ['scheduling', 'Post scheduling'], ['background', 'Background automation'], ['social', 'Social media automation']]],
  ['Messaging and phone', [['messaging', 'Messaging integrations'], ['whatsapp', 'WhatsApp Business'], ['telegram', 'Telegram'], ['email', 'Email'], ['sms', 'SMS'], ['phone', 'Phone assistance'], ['calls', 'Call assistance'], ['autoAnswer', 'Auto call accept']]],
  ['Content and ads', [['video', 'Video assistance'], ['avatarVideo', 'Avatar video'], ['voiceClone', 'My voice clone'], ['ads', 'Advertising assistant']]],
  ['Data', [['memory', 'AI memory'], ['notifications', 'Notification summaries'], ['externalApps', 'Open other apps']]],
];

export function RjiSettings({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const [s, setS] = useState<Settings | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on) call<Settings>('GET', '/rji/settings').then(setS).catch(e => setErr(e?.message ?? 'Could not load')); }, [on]);
  if (!on) return <Screen><Header title="RJI AI Settings" /><Text style={T.small}>{$t('app.screens.RjiAi.off', 'RJI AI is not available right now.')}</Text></Screen>;
  const save = (body: Partial<Settings> & { switches?: Record<string, boolean> }) => { setBusy(true); call<Settings>('PUT', '/rji/settings', body).then(setS).catch(e => setErr(e?.message ?? 'Not saved')).finally(() => setBusy(false)); };
  const pause = (onP: boolean) => call('POST', '/rji/pause', { on: onP }).then(() => setS(x => x ? { ...x, paused: onP } : x)).catch(e => setErr(e?.message));
  const stopAll = () => call<any>('POST', '/rji/stop').then(() => { show('Stopped. Chat stays on.'); return call<Settings>('GET', '/rji/settings').then(setS); }).catch(e => setErr(e?.message));
  return <View style={{ flex: 1 }}><Screen>
    <Header title="RJI AI Settings" sub={$t('app.screens.RjiSettings.sub', 'You control everything here. The admin can limit, never force a switch on for you.')} />
    <LoadState loading={!s && !err} err={err} />
    {s ? <>
      <Card><Text style={[T.tiny, { color: k.soft }]}>APPROVAL MODE</Text><View style={{ flexDirection: 'row', gap: 6, marginTop: 6 }}>{(['suggest', 'approve', 'auto'] as const).map(m => <Chip key={m} label={m === 'suggest' ? 'Suggest only' : m === 'approve' ? 'Approve each' : 'Automatic'} active={s.approval === m} color={k.accent} onPress={() => save({ approval: m })} />)}</View>
        <Text style={[T.small, { marginTop: 6, color: k.soft }]}>{$t('app.screens.RjiSettings.highrisk', 'Money, security and deletions always ask, whatever you choose.')}</Text></Card>
      <Card><Text style={[T.tiny, { color: k.soft }]}>{$t('app.screens.RjiSettings.lang', 'MY LANGUAGE')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{LANGS.map(([code, name]) => <Chip key={code} label={name} active={s.lang === code} color={k.accent} onPress={() => save({ lang: code })} />)}</View>
        <ToggleRow label={$t('app.screens.RjiSettings.autodetect', 'Reply in the language I speak or write (Hinglish too)')} value={s.autoDetect !== false} onChange={v => save({ autoDetect: v })} />
        <ToggleRow label={$t('app.screens.RjiSettings.transcripts', 'Keep transcripts of my voice chats')} value={s.saveVoiceTranscripts === true} onChange={v => save({ saveVoiceTranscripts: v })} />
        <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiSettings.voicenote', 'Voice is self-hosted or your phone\'s own voice. Nothing you say goes to a paid service. Off: voice chats are answered and forgotten.')}</Text></Card>
      {GROUPS.map(([g, items]) => <Card key={g}><Text style={[T.tiny, { color: k.soft, marginBottom: 4 }]}>{g.toUpperCase()}</Text>
        {items.map(([key, label]) => <ToggleRow key={key} label={label} value={s.switches[key] !== false} onChange={v => save({ switches: { [key]: v } })} />)}</Card>)}
      <Card><Row title="Plans and billing" sub={$t('app.screens.RjiSettings.plans', 'Free Lifetime, or Plus, Pro, Business')} onPress={() => navigation.navigate('RjiPlans')} />
        <Row title="Memory and data" sub={$t('app.screens.RjiSettings.memory', 'See, delete, export')} onPress={() => navigation.navigate('RjiAi')} /></Card>
      <Btn title={s.paused ? $t('app.screens.RjiSettings.resume', 'Resume automations') : $t('app.screens.RjiSettings.pause', 'Pause all automations')} kind="ghost" onPress={() => pause(!s.paused)} disabled={busy} />
      <View style={{ height: 8 }} /><Btn title={$t('app.screens.RjiSettings.stop', 'Stop all RJI AI activity')} kind="danger" onPress={stopAll} disabled={busy} />
    </> : null}
  </Screen>{toast}</View>;
}

export function RjiPlans({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true); const k = useSky(); const { toast, show } = useToast();
  const [p, setP] = useState<Plans | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<Plans>('GET', '/rji/plans').then(setP).catch(e => setErr(e?.message ?? 'Could not load'));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title="RJI AI plans" /><Text style={T.small}>{$t('app.screens.RjiAi.off', 'RJI AI is not available right now.')}</Text></Screen>;
  const trial = (tier: string) => { setBusy(true); call('POST', '/rji/trial', { tier }).then(() => { show('Trial started'); return load(); }).catch(e => setErr(e?.message ?? 'No trial')).finally(() => setBusy(false)); };
  const buy = (tier: string, period: 'month' | 'year') => { setBusy(true); call<any>('POST', '/rji/subscribe', { tier, period }).then(o => { if (o?.payUrl) navigation.navigate('Pay', { url: o.payUrl, orderId: o.orderId }); else show('Payment page is not available yet'); }).catch(e => setErr(e?.message ?? 'Not available')).finally(() => setBusy(false)); };
  const cancel = () => call<any>('POST', '/rji/cancel').then(r => { show(r.message); return load(); }).catch(e => setErr(e?.message));
  return <View style={{ flex: 1 }}><Screen>
    <Header title="RJI AI plans" sub={p ? `${p.mine.name}${p.mine.paid ? ` · until ${new Date(p.mine.paid.endsAt).toLocaleDateString('en-IN')}` : ' · no card needed, ever'}` : ''} />
    <LoadState loading={!p && !err} err={err} />
    {p ? <>
      {p.tiers.map(t => { const mine = t.tier === p.mine.tier; return <Card key={t.tier} style={mine ? { borderColor: k.accent, borderWidth: 1 } : undefined}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><View style={{ flex: 1 }}><Text style={[T.h3, { color: k.ink }]}>{t.name} {mine ? <Text style={{ color: k.accent, fontSize: 12 }}>· current</Text> : null}</Text><Text style={[T.small, { color: k.soft }]}>{t.blurb}</Text></View>
          <Text style={[T.h3, { color: k.ink }]}>{t.month ? rupees(t.month) : t.tier === 'free' ? '₹0' : 'Contact'}</Text></View>
        <Text style={[T.small, { color: k.soft, marginTop: 6 }]}>{`Chat ${t.features.chat} a day · memory ${t.features.memory} · automations ${t.features.automations} · voice ${t.features.voice}`}</Text>
        {!mine && t.month ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>{t.trialDays ? <Btn title={`${t.trialDays}-day trial`} kind="ghost" small onPress={() => trial(t.tier)} disabled={busy} /> : null}
          <Btn title={`${rupees(t.month)} / month`} small onPress={() => buy(t.tier, 'month')} disabled={busy} />{t.year ? <Btn title={`${rupees(t.year)} / year`} kind="ghost" small onPress={() => buy(t.tier, 'year')} disabled={busy} /> : null}</View> : null}
      </Card>; })}
      <Text style={[T.small, { color: k.soft }]}>{p.note}</Text>
      {p.mine.paid && p.mine.paid.source !== 'admin' ? <Btn title={$t('app.screens.RjiPlans.cancel', 'Cancel my plan at its end date')} kind="ghost" onPress={cancel} /> : null}
      {p.mine.bundled ? <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiPlans.bundled', 'Included in your VibeLoop plan: ')}{p.mine.bundled}</Text> : null}
    </> : null}
  </Screen>{toast}</View>;
}
