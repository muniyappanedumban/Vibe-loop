// Help with RAJI (number 13 of the 16, owner 16 Dec; features.rajiHelp OFF): under Help by RAJI, two things to try right here, what RAJI may never do, my tickets and a person.
// It uses the routes that own them (reminders, writing help, tickets); a thing whose switch is off isn't shown.
import React, { useState } from 'react';
import { View } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { dateTime } from '../lib/locale';
import { Btn, Field, Row } from '../components/UI';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.RajiHelpMore.';
export function RajiHelpMore({ navigation }: { navigation: any }) {
  const f = useConfig(x => x.cfg.features as any); const [open, setOpen] = useState<'' | 'remind' | 'reply' | 'never'>(''), [text, setText] = useState(''), [out, setOut] = useState(''), [err, setErr] = useState(''), [busy, setBusy] = useState(false);
  if (f.rji !== true || f.rajiHelp !== true) return null;
  const show = (k: typeof open) => { setErr(''); setOut(''); setText(k === 'remind' ? $t(K + 'eg_remind', 'Drink water') : k === 'reply' ? $t(K + 'eg_reply', 'Are you coming to the birthday on Sunday at 6?') : ''); setOpen(open === k ? '' : k); };
  const go = async () => { setBusy(true); setErr(''); try {
    if (open === 'remind') { const r = await call<{ dueAt?: number }>('POST', '/rji/reminders', { text: text.trim(), when: 'in 10 minutes' }); setOut(r.dueAt ? $t(K + 'will', 'Done. RAJI reminds you at {t}.').replace('{t}', dateTime(r.dueAt, { hour: 'numeric', minute: '2-digit' })) : $t(K + 'kept', 'Done. It is in your reminders.')); }
    else { const r = await call<{ text?: string | null; items?: unknown[]; note?: string | null }>('POST', '/rji/assist', { kind: 'reply', text: text.trim() }, 60000); setOut([r.text, ...(r.items ?? []).filter(x => typeof x === 'string')].filter(Boolean).join('\n') || r.note || $t(K + 'none', 'RAJI has no reply for this one.')); } } catch (e: any) { setErr(e?.message ?? $t(K + 'failed', 'That did not work. Please try again.')); } finally { setBusy(false); } };
  const tryIt = (button: string) => <View style={{ paddingVertical: S.sm }}><Field value={text} onChangeText={setText} maxLength={300} accessibilityLabel={$t(K + 'words', 'Your words')} multiline={open === 'reply'} /><Btn small title={button} disabled={busy || text.trim().length < 2} onPress={go} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} />
    {out || err ? <Text accessibilityLiveRegion="polite" style={[T.body, { marginTop: S.sm }, err ? { color: C.pink } : null]}>{err || out}</Text> : null}</View>;
  const never = [$t(K + 'n_pay', 'Pay, buy or send money'), $t(K + 'n_send', 'Send a message you have not allowed'), $t(K + 'n_code', 'Ask for a password, PIN or one-time code'), $t(K + 'n_call', 'Record your calls'), $t(K + 'n_person', 'Say that it is a person')];
  return <><Card><Text style={T.h3} accessibilityRole="header">{$t(K + 'learn', 'Learn RAJI in 2 minutes')}</Text>
    {f.rjiScheduling === true ? <><Row icon="bell" title={$t(K + 'remind', 'Set your first reminder')} sub={$t(K + 'here', 'Try it here')} onPress={() => show('remind')} />{open === 'remind' ? tryIt($t(K + 'in10', 'Remind me in 10 minutes')) : null}</> : null}
    {f.rjiAssist === true ? <><Row icon="chat" title={$t(K + 'reply', 'Let RAJI draft a reply')} sub={$t(K + 'nosend', 'Try it here. Nothing is sent.')} onPress={() => show('reply')} />{open === 'reply' ? tryIt($t(K + 'draft', 'Draft a reply')) : null}</> : null}
    <Row icon="shield" title={$t(K + 'never', 'What RAJI may never do')} onPress={() => show('never')} />{open === 'never' ? <View style={{ paddingBottom: S.sm }}>{never.map(x => <Text key={x} style={[T.body, { marginTop: 4 }]}>• {x}</Text>)}</View> : null}
    {f.rjiLearning === true ? <Row icon="bulb" title={$t(K + 'more', 'More lessons')} onPress={() => navigation.navigate('RjiLearn')} /> : null}</Card>
    <Card><Row icon="text" title={$t(K + 'tickets', 'My tickets')} onPress={() => navigation.navigate('SpeakUp', { tab: 'mine' })} /><Row icon="user" title={$t(K + 'person', 'Talk to a person')} sub={$t(K + 'person_sub', 'Our team answers in your tickets')} onPress={() => navigation.navigate('ContactSupport')} /></Card></>;
}
