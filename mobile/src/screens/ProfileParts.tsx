// What others see of me, and who can find me (owner, 16 Dec). Server: backend/app/profile_parts.py. The settings that exist already (private account, the @ID and
// number search, who may write to me or add me to groups) are read and saved where they always were; nothing is kept twice.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { chat, useChat } from '../chat/useChat';
import { hushSettings, patchHush } from '../chat/hushPrefs';
import { call, online, useSession } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { hushShown } from '../lib/sides';
import { usePulled } from '../lib/usePulled';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';

const K = 'app.screens.ProfileParts.';
type Say = (m: string, k?: any) => void;
export type Who = 'everyone' | 'friends' | 'nobody';
export type Parts = { line: Who; reposts: boolean; together: boolean; numbers: boolean; links: boolean; aiPerson: boolean; glowInHush: boolean; suggest: boolean; gender: '' | 'woman' | 'man' | 'other'; now?: { text?: string; moji: number; at: number } | null };
export const whoWords = (): [Who, string][] => [['everyone', $t(K + 'everyone', 'Everyone')], ['friends', $t(K + 'friends', 'Friends')], ['nobody', $t(K + 'nobody', 'Nobody')]];
/** My choices. A change shows at once and goes back if the server says no. */
export function useParts(on: boolean, show: Say) {
  const ready = useSession(s => s.mode === 'online' && !!s.token);
  const [v, setV] = useState<Parts | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!on || !online()) return; setErr(null); call<Parts>('GET', '/me/profile-parts').then(setV).catch((e: any) => setErr(e?.message ?? '')); };
  useEffect(load, [on, ready]); usePulled(load);
  const put = (b: Partial<Parts>) => { const was = v; setV(x => x && { ...x, ...b }); return call<Parts>('PUT', '/me/profile-parts', b).then(setV).catch((e: any) => { setV(was); show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), 'err'); }); };
  return { v, put, load, err };
}
export const Switch = ({ title, sub, value, onChange }: { title: string; sub?: string; value: boolean; onChange: (v: boolean) => void }) => <Row title={title} sub={sub} right={<Toggle label={title} value={value} onChange={onChange} />} />;
export function Pick<V extends string>({ title, opts, value, onPick }: { title: string; opts: [V, string][]; value: V; onPick: (v: V) => void }) {
  return <View style={{ marginVertical: S.sm }}><Text style={[T.body, { fontWeight: '700', marginBottom: 6 }]}>{title}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{opts.map(([k, l]) => <Chip key={k} label={l} active={value === k} onPress={() => onPick(k)} />)}</View></View>;
}

/** The line that ends by itself after 24 hours (the Mood Drop's own words and emoji), and who sees it. Glow and Hush show the same one. */
export function LineCard({ show }: { show: Say }) {
  const on = useSwitch('profileLine'); const { v, put, load } = useParts(on, show); const [text, setText] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (!on || !v) return null;
  const now = v.now?.text ?? ''; const cur = text ?? now; const left = v.now ? Math.max(1, Math.ceil((v.now.at + 86_400_000 - Date.now()) / 3_600_000)) : 0;
  const run = (go: () => Promise<any>, ok: string) => { setBusy(true); go().then(() => { setText(null); load(); show(ok); }).catch((e: any) => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), 'err')).finally(() => setBusy(false)); };
  return <Card style={{ marginBottom: S.md }}>
    <Field label={$t(K + 'line', "Today's line")} value={cur} onChangeText={setText} maxLength={80} placeholder={$t(K + 'line_eg', 'Chai or coffee?')} />
    <Text style={T.small}>{now ? $t(K + 'line_left', 'Ends by itself in {n} hours.').replace('{n}', String(left)) : $t(K + 'line_day', 'Ends by itself after 24 hours.')}</Text>
    <Pick title={$t(K + 'line_who', 'Who sees it')} opts={whoWords()} value={v.line} onPick={line => put({ line })} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      <Btn small title={$t(K + 'line_save', 'Show this line')} disabled={busy || !cur.trim() || cur.trim() === now} onPress={() => run(() => call('PUT', '/me/mood', { moji: v.now?.moji ?? 118, text: cur.trim() }), $t(K + 'line_saved', 'Your line is shown for 24 hours'))} />
      {v.now ? <Btn small kind="ghost" title={$t(K + 'line_off', 'Take it away')} disabled={busy} onPress={() => run(() => call('DELETE', '/me/mood'), $t(K + 'line_gone', 'Your line is gone'))} /> : null}
    </View></Card>;
}

/** Edit profile, "More": the ways to pages that exist, the AI label, and gender, which only I see. */
export function EditMore({ show }: { show: Say }) {
  const nav = useNavigation<any>(); const tabs = useSwitch('profileTabs'); const ai = useSwitch('aiPersonLabel'); const f = useConfig(s => s.cfg.features as any); const on = tabs || ai; const { v, put } = useParts(on, show);
  if (!on || !v) return null;
  const go = (r: string, p?: any) => () => nav.navigate(r, p);
  return <Card style={{ marginBottom: S.md }}>
    <Text accessibilityRole="header" style={T.h3}>{$t(K + 'more', 'More')}</Text>
    {tabs ? <><Row icon="eye" title={$t(K + 'others', 'What others see')} onPress={go('WhatOthersSee')} />
      {f.profileOrder === true || f.profileLayout === true ? <Row icon="layers" title={$t(K + 'arrange', 'Arrange my posts')} onPress={go('ProfileOptions')} /> : null}
      <Row icon="lock" title={$t(K + 'private', 'Private account')} onPress={go('Settings', { section: 'privacy' })} />
      {f.accountTypes !== false ? <Row icon="user" title={$t(K + 'account', 'Business or creator account')} onPress={go('AccountMode')} /> : null}</> : null}
    {ai ? <Switch title={$t(K + 'ai', 'This profile shows an AI-made person')} sub={$t(K + 'ai_sub', 'Adds a label to your profile')} value={v.aiPerson} onChange={aiPerson => put({ aiPerson })} /> : null}
    {tabs ? <Pick title={$t(K + 'gender', 'Gender (only you see it)')} opts={[['', $t(K + 'g_none', 'Not said')], ['woman', $t(K + 'g_woman', 'Woman')], ['man', $t(K + 'g_man', 'Man')], ['other', $t(K + 'g_other', 'Another')]]} value={v.gender} onPick={gender => put({ gender })} /> : null}
  </Card>;
}

export function WhatOthersSee({ navigation }: any) {
  const knownOn = useSwitch('knownAboutMe');
  const { toast, show } = useToast(); const on = useSwitch('profileTabs'); const line = useSwitch('profileLine'), reposts = useSwitch('repostsTab'), tagged = useSwitch('taggedTab'), preview = useSwitch('profilePreview'); const { v, put, err, load } = useParts(on, show);
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'others', 'What others see')} />
    {!on ? <Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text> : !v ? <LoadState loading={err === null} err={err} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}>
        {line ? <Pick title={$t(K + 'line', "Today's line")} opts={whoWords()} value={v.line} onPick={x => put({ line: x })} /> : null}
        {reposts ? <Switch title={$t(K + 'reposts', 'Posts I passed on')} value={v.reposts} onChange={x => put({ reposts: x })} /> : null}
        {tagged ? <Switch title={$t(K + 'together', 'Posts with me in them')} sub={$t(K + 'together_sub', 'I say yes first')} value={v.together} onChange={x => put({ together: x })} /> : null}
        <Switch title={$t(K + 'numbers', 'Follower numbers')} sub={$t(K + 'numbers_sub', 'Off also hides who follows you and whom you follow')} value={v.numbers} onChange={x => put({ numbers: x })} />
        <Switch title={$t(K + 'links', 'Links')} value={v.links} onChange={x => put({ links: x })} />
      </Card>
      {preview ? <Card><Row icon="eye" title={$t(K + 'preview', 'Show me how others see it')} onPress={() => navigation.navigate('ProfilePreview')} /></Card> : null}
    </>}{knownOn ? <Card style={{ marginTop: S.md }}><Row icon="shield" title={$t('app.screens.Reads.known', 'What is known about me')} onPress={() => navigation.navigate('KnownAboutMe')} /></Card> : null}</Screen>{toast}</View>;
}

/** One page over settings that exist: the @ID search (profile.hidden), the number search (contact_match), suggestions, who may write and who may add me to groups. */
export function WhoFindsMe({ navigation }: any) {
  const { toast, show } = useToast(); const on = useSwitch('findRequest'); const number = useSwitch('contactMatch'), addOn = useSwitch('groupAddChoice'); const p = useChat(s => s.profile); const { v, put, err, load } = useParts(on, show);
  const ready = useSession(s => s.mode === 'online' && !!s.token); const [byNumber, setByNumber] = useState<boolean | null>(null); const [add, setAdd] = useState<string | null>(null);
  const bad = (e: any) => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), 'err');
  useEffect(() => { if (!on || !online()) return; if (!p) chat.loadAll().catch(() => {}); if (number) call<any>('GET', '/me/contacts/findable').then(r => setByNumber(r.on)).catch(() => {});
    if (addOn) hushSettings<any>().then(r => setAdd(r.settings.whoCanAdd ?? 'everyone')).catch(() => {}); }, [on, number, addOn, ready]);   // eslint-disable-line react-hooks/exhaustive-deps
  const numbers = (x: boolean) => { setByNumber(x); call<any>('PUT', '/me/contacts/findable', { on: x }).then(r => setByNumber(r.on)).catch(e => { setByNumber(!x); bad(e); }); };
  const groups = (x: string) => { const was = add; setAdd(x); patchHush({ whoCanAdd: x } as any).then(() => {}, (e: any) => { setAdd(was); bad(e); }); };
  return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'find_me', 'Who can find me')} />
    {!on ? <Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text> : !v || !p ? <LoadState loading={err === null} err={err} onRetry={load} /> : <>
      <Card style={{ marginBottom: S.md }}>
        <Switch title={$t(K + 'by_id', 'By my @ID and name')} value={!p.hidden} onChange={x => { chat.saveProfile({ hidden: !x }).catch(bad); }} />
        {number && byNumber !== null ? <Switch title={$t(K + 'by_number', 'By my phone number')} sub={$t(K + 'by_number_sub', 'Only people who have your number. Nobody sees it.')} value={byNumber} onChange={numbers} /> : null}
        <Switch title={$t(K + 'suggest', 'Suggest me to friends of friends')} value={v.suggest} onChange={x => put({ suggest: x })} />
      </Card>
      {hushShown() ? <Card style={{ marginBottom: S.md }}>
        <Pick title={$t(K + 'write', 'Who can message me')} opts={whoWords()} value={p.who_can_message as Who} onPick={x => { chat.saveProfile({ who_can_message: x }).catch(bad); }} />
        {addOn && add ? <Pick title={$t(K + 'add', 'Who can add me to groups')} opts={[...whoWords().slice(0, 2), ['ask', $t(K + 'ask', 'Ask me first')], whoWords()[2]] as [string, string][]} value={add} onPick={groups} /> : null}
        <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'strangers', 'A person you do not know waits for your yes first.')}</Text>
      </Card> : null}
      {number ? <Card><Row icon="users" title={$t(K + 'contacts', 'Find people from my contacts')} onPress={() => navigation.navigate('FindByNumber')} /></Card> : null}
    </>}</Screen>{toast}</View>;
}
