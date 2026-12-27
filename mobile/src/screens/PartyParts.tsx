// Party (owner approved, 15 Dec): the people, invites and host tools, how you join with your voice, words beside the video, and RAJI. Backend party_plus.py, all OFF.
import { vfs } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Pressable, Share, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { t as $t, useFeature } from '../lib/config';
import { call, useSession } from '../lib/api';
import { flash } from '../lib/flash';
import { onEvent, rtSend } from '../lib/realtime';
import { block } from '../lib/blocked';
import { blockAndReport } from '../lib/blockReport';
import { sendReport } from '../lib/report';
import { aboutVideo, chatSoFar, type Say } from '../lib/partyRaji';
import { partyPos } from '../lib/partyClock';
import { useChat } from '../chat/useChat';
import { useSwitch } from '../lib/config';
import { Avatar, Btn, Card, Field, ToggleRow } from '../components/UI';
import { PhoneField, storedPhone } from '../components/PhoneField';
import { C, R, S, T } from '../theme/tokens';

const K = 'app.screens.PartyParts.';
export type PartyPerson = { id: string; name: string; hue?: number; avatar?: string | null; host: boolean; guest: boolean; muted: boolean };
type Show = (m: string, k?: any) => void;
const linkOf = (code: string) => `loopvib://open/PartyJoin?code=${code}`;
const wrap = { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm } as const;

/** Who is in the party, in one line; a tap opens the people. */
export function PartyFaces({ people, onPress }: { people: PartyPerson[]; onPress: () => void }) {
  if (!people.length) return null;
  return <Pressable accessibilityRole="button" onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs, marginTop: S.md, minHeight: 44 }}>
    {people.slice(0, 5).map(p => <Avatar key={p.id} name={p.name} hue={p.hue} uri={p.avatar} size={32} />)}
    <Text style={[T.small, { marginLeft: S.xs }]}>{$t(K + 'count', '{n} in this party').replace('{n}', String(people.length))}</Text></Pressable>;
}

/** Faces are optional: watching needs no voice. The call is the ordinary one, so its mic, camera and small window work as always. */
export function PartyHow({ pick, close }: { pick: (m: 'audio' | 'video') => void; close: () => void }) {
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'how', 'How you join')}</Text>
    <View style={[wrap, { marginTop: S.sm }]}><Btn small title={$t(K + 'voice', 'Voice')} icon="mic" onPress={() => pick('audio')} /><Btn small title={$t(K + 'video', 'Voice and video')} icon="users" onPress={() => pick('video')} /><Btn small kind="ghost" title={$t(K + 'watch_only', 'Watch only')} onPress={close} /></View>
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'how_note', 'The video gets quieter while you talk.')}</Text></Card>;
}

// vl6 preview idea 23 (partyBreak, OFF): the host calls a short break; everyone sees the time it ends.
export function PartyBreak({ convId, state, host }: { convId: string; state: any; host?: boolean }) {
  const on = useFeature('partyBreak'); const [, tick] = useState(0);
  const left = Math.max(0, Math.ceil(((state?.breakUntil ?? 0) - Date.now()) / 60_000));
  useEffect(() => { if (!left) return; const t = setInterval(() => tick(x => x + 1), 15_000); return () => clearInterval(t); }, [left]);
  if (!on) return null;
  const go = (minutes: number) => call('POST', `/conv/${convId}/party/break`, { minutes }).catch((e: any) => flash(e?.message || $t('app.ux6.not_done', "That didn't work. Try again."), 'err'));
  return <View style={[wrap, { marginTop: S.sm, alignItems: 'center' }]}>
    {left ? <Text style={T.small}>{$t('app.screens.PartyParts.break_left', 'Break: back in {n} min').replace('{n}', String(left))}</Text> : null}
    {host ? (left ? <Btn small kind="ghost" title={$t('app.screens.PartyParts.break_end', 'End the break')} onPress={() => go(0)} />
      : [5, 10].map(m => <Btn key={m} small kind="ghost" title={$t('app.screens.PartyParts.break_n', 'Break {n} min').replace('{n}', String(m))} onPress={() => go(m)} />)) : null}
  </View>;
}

// vl6 preview idea 24 (partyHighlights, OFF): the moments with the most reactions, from the party state.
export function PartyMoments({ state }: { state: any }) {
  const on = useFeature('partyHighlights'); const pk: Record<string, number> = state?.peaks ?? {};
  const top = Object.entries(pk).sort((a, b) => b[1] - a[1]).slice(0, 5);
  if (!on || !top.length) return null;
  const mmss = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  return <View style={{ marginTop: S.sm }}><Text style={T.h3}>{$t('app.screens.PartyParts.best', 'Best moments')}</Text>
    {top.map(([b, n]) => <Text key={b} style={T.small}>{mmss(Number(b))} · {$t('app.screens.PartyParts.reacts', '{n} reactions').replace('{n}', String(n))}</Text>)}</View>;
}

export function PartyPanel({ convId, state, me, hostTools, people, join, invite, show }: { convId: string; state: any; me: string | null; hostTools: boolean; people: PartyPerson[]; join: boolean; invite: boolean; show: Show }) {
  const host = !!me && state.host === me; const [code, setCode] = useState(''); const [wait, setWait] = useState<any[]>([]); const [phone, setPhone] = useState(''); const [asked, setAsked] = useState<string[]>([]); const [who, setWho] = useState<string | null>(null); const [ask, setAsk] = useState<'block' | 'report' | null>(null);
  const friends = useChat(x => x.friends) as any[]; const here = new Set(people.map(p => p.id));
  const bad = (e: any) => show(e.message, 'err');
  // One press at a time: a second tap while the server answers sends no second invite, removal or mute (owner's grade check, 27 Dec).
  const [busy, setBusy] = useState(false); const once = <T,>(f: () => Promise<T>): Promise<T | void> => { if (busy) return Promise.resolve(); setBusy(true); return f().finally(() => setBusy(false)); };
  const load = () => { if (join && host) call<any>('GET', `/conv/${convId}/party/waiting`).then(r => setWait(r.waiting ?? [])).catch(bad); };
  useEffect(() => { const off = onEvent('party.waiting', e => { if (e.convId === convId) load(); }); return () => { off(); }; }, [convId, host]);
  useEffect(() => { load(); if (join && host) call<any>('POST', `/conv/${convId}/party/code`).then(r => setCode(r.code)).catch(bad); }, [convId, host]);
  const send = (path: string, body: object) => once(() => call('POST', `/conv/${convId}/party/${path}`, body).catch(bad));
  const sent = $t('app.screens.Chains.invite_sent', 'Invite sent. If this number is on LoopVib and allows invites, they will see it.');
  const number = () => once(() => call('POST', `/conv/${convId}/party/invite`, { phone: storedPhone(phone) }).then(() => { setPhone(''); show(sent); }).catch(bad));
  const friend = (id: string) => once(() => call('POST', `/conv/${convId}/party/invite`, { userId: id }).then(() => { setAsked(a => [...a, id]); show($t(K + 'asked', 'Invite sent. They choose whether to join.')); }).catch(bad));
  const out = (p: PartyPerson) => (host && p.guest ? send('remove', { userId: p.id }) : Promise.resolve());
  const blockOne = (p: PartyPerson) => block(p.id, true).then(() => { show($t(K + 'blocked', 'Blocked')); setWho(null); setAsk(null); return out(p); }).catch(bad);
  const report = (p: PartyPerson, reason: string) => sendReport(call, p.id, reason, s => { if (s === 'sent') { show($t(K + 'reported', 'Reported. A person on our team looks at it.')); setWho(null); setAsk(null); } }, w => show(w, 'err'));
  const both = (p: PartyPerson) => blockAndReport({ account: () => useSession.getState().activeId, block: () => block(p.id, true), report: () => call('POST', '/reports', { target: p.id, reason: 'Harassment' }) }).then(r => { show(r.words, r.ok ? undefined : 'err'); if (r.ok) { setWho(null); setAsk(null); } return out(p); }).catch(bad);
  const reasons: [string, string][] = [['Spam', $t(K + 'spam', 'Spam')], ['Harassment', $t(K + 'harassment', 'Harassment')], ['Scam', $t(K + 'scam', 'Scam')], ['Impersonation', $t(K + 'impersonation', 'Impersonation')]];
  return <>
    <PartySing convId={convId} host={host} show={show} />
    {join && host ? <Card style={{ marginBottom: S.md }}>
      {code ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
        <View style={{ backgroundColor: '#fff', padding: S.sm, borderRadius: R.sm }}><QRCode value={linkOf(code)} size={92} /></View>
        <View style={{ flex: 1, gap: S.xs }}><Text style={T.small}>{$t('app.screens.Chains.party_code', 'Party code')}</Text><Text selectable style={[T.h3, { letterSpacing: 3, fontSize: vfs(22) }]}>{code}</Text>
          <Btn small kind="ghost" icon="send" title={$t('app.screens.Chains.share_party', 'Share')} onPress={() => { Share.share({ message: $t('app.screens.Chains.share_text', 'Watch with me on LoopVib. Party code: {code}').replace('{code}', code) + '\n' + linkOf(code) }).catch(() => {}); }} /></View></View> : null}
      {wait.map(w => <View key={w.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.xs }}><Text style={[T.body, { flex: 1 }]}>{w.name}</Text>
        <Btn small disabled={busy} title={$t('app.screens.Chains.let_in', 'Let in')} onPress={() => send('admit', { userId: w.id, yes: true }).then(load)} /><Btn small kind="ghost" disabled={busy} title={$t('app.screens.Chains.no', 'No')} onPress={() => send('admit', { userId: w.id, yes: false }).then(load)} /></View>)}</Card> : null}
    <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'people', 'People')}</Text>
      {people.map(p => <View key={p.id} style={{ marginTop: S.sm }}>
        <Pressable accessibilityRole="button" disabled={p.id === me} onPress={() => { setWho(who === p.id ? null : p.id); setAsk(null); }} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 44 }}>
          <Avatar name={p.name} hue={p.hue} uri={p.avatar} size={36} /><View style={{ flex: 1 }}><Text style={T.body}>{p.id === me ? $t(K + 'you', 'You') : p.name}</Text>
            {p.host || p.muted ? <Text style={T.small}>{[p.host && $t(K + 'host', 'Host'), p.muted && $t(K + 'muted', 'Muted')].filter(Boolean).join(', ')}</Text> : null}</View></Pressable>
        {who === p.id ? <View style={[wrap, { marginTop: S.xs }]}>
          {!ask ? <>{host ? <Btn small kind="ghost" disabled={busy} title={p.muted ? $t(K + 'unmute', 'Unmute') : $t(K + 'mute', 'Mute')} onPress={() => send('mute', { userId: p.id, yes: !p.muted })} /> : null}
            {host && p.guest ? <Btn small kind="ghost" disabled={busy} title={$t(K + 'remove', 'Remove')} onPress={() => send('remove', { userId: p.id })} /> : null}
            <Btn small kind="ghost" title={$t(K + 'block', 'Block')} onPress={() => setAsk('block')} /><Btn small kind="ghost" title={$t(K + 'report', 'Report')} onPress={() => setAsk('report')} /></>
            : ask === 'block' ? <><Text style={[T.small, { width: '100%' }]}>{$t(K + 'block_ask', 'They can no longer invite, message or call you. They are not told.')}</Text>
              <Btn small kind="danger" title={$t(K + 'block', 'Block')} onPress={() => blockOne(p)} /><Btn small kind="ghost" title={$t(K + 'both', 'Block and report')} onPress={() => both(p)} /><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setAsk(null)} /></>
            : <><Text style={[T.small, { width: '100%' }]}>{$t(K + 'why', 'What is it about?')}</Text>{reasons.map(([r, l]) => <Btn key={r} small kind="ghost" title={l} onPress={() => report(p, r)} />)}<Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setAsk(null)} /></>}</View> : null}</View>)}
      <PartyMoments state={state} />{!host ? <PartyBreak convId={convId} state={state} /> : null}
      {host ? <View style={{ marginTop: S.sm }}>
        {hostTools ? <ToggleRow label={$t(K + 'only_me', 'Only I control the video')} value={!state.open} onChange={v => send('control', { on: !v })} /> : null}
        <ToggleRow label={$t(K + 'mute_all', 'Mute everyone')} value={people.length > 1 && people.every(p => p.host || p.muted)} onChange={v => send('mute-all', { on: v })} />
        {join ? <ToggleRow label={$t(K + 'lock', 'Lock the party: nobody new can ask to join')} value={!!state.locked} onChange={v => send('lock', { on: v })} /> : null}
        <PartyBreak convId={convId} state={state} host />
        <Text style={T.small}>{$t(K + 'mute_note', 'Muted people can watch, but not react or write here.')}</Text></View> : null}</Card>
    {invite ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'invite', 'Invite')}</Text>
      {(friends ?? []).filter(f => !here.has(f.id)).slice(0, 20).map(f => <View key={f.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.sm }}><Avatar name={f.name} hue={f.hue} uri={f.avatar} size={32} /><Text style={[T.body, { flex: 1 }]} numberOfLines={1}>{f.name}</Text>
        <Btn small kind="ghost" disabled={busy || asked.includes(f.id)} title={asked.includes(f.id) ? $t(K + 'sent', 'Sent') : $t(K + 'invite', 'Invite')} onPress={() => friend(f.id)} /></View>)}
      <View style={{ marginTop: S.sm }}><PhoneField label={$t('app.screens.Chains.invite_number', 'Invite by mobile number')} value={phone} onChange={setPhone} />
        <Btn small title={$t('app.screens.Chains.send_invite', 'Send invite')} disabled={busy || phone.replace(/\D/g, '').length < 10} onPress={number} style={{ marginTop: S.xs }} /></View></Card> : null}
  </>;
}

/** The party's words, kept by the party page for as long as it is open. */
export function usePartyWords(convId: string, on: boolean): Say[] {
  const [says, setSays] = useState<Say[]>([]);
  useEffect(() => { setSays([]); if (!on) return; const off = onEvent('party.say', e => { if (e.convId === convId) setSays(s => (s.some(x => x.id === e.id) ? s : [...s.slice(-99), e as any])); }); return () => { off(); }; }, [convId, on]);
  return says;
}

/** Words beside the video. Passed on to the people here and not kept: they are gone when you close the party. */
export function PartyTalk({ convId, me, muted, says }: { convId: string; me: string | null; muted: boolean; says: Say[] }) {
  const [txt, setTxt] = useState(''); const [re, setRe] = useState<Say | null>(null);
  const send = () => { const text = txt.trim(); if (!text) return; if (!rtSend({ type: 'party.say', convId, text, ...(re ? { re: { name: re.name, text: re.text } } : {}) })) return flash($t('app.CallExtras.not_sent', 'Not sent. Try again in a moment.'), 'err');      // no line: the words stay in the box
    setTxt(''); setRe(null); };
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'chat', 'Party chat')}</Text>
    {!says.length ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'chat_note', 'Only people in this party see it. It is gone when you close the party.')}</Text> : null}
    {says.slice(-30).map(s => { const mine = s.userId === me; return <Pressable key={s.id} accessibilityRole="button" accessibilityHint={$t(K + 'reply_hint', 'Tap to reply')} onPress={() => setRe(s)} style={{ alignSelf: mine ? 'flex-end' : 'flex-start', maxWidth: '86%', marginTop: S.sm, padding: S.sm, borderRadius: R.md, backgroundColor: mine ? C.violetSoft : C.line, borderWidth: 1, borderColor: C.line }}>
      {!mine ? <Text style={[T.small, { fontWeight: '800' }]}>{s.name}</Text> : null}
      {s.re ? <Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{`${s.re.name}: ${s.re.text}`}</Text> : null}<Text style={T.body}>{s.text}</Text></Pressable>; })}
    {re ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.sm }}><Text style={[T.small, { flex: 1 }]} numberOfLines={1}>{$t(K + 'reply_to', 'Reply to {name}').replace('{name}', re.name)}</Text><Btn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} onPress={() => setRe(null)} /></View> : null}
    {muted ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'you_muted', 'The host has muted you in this party.')}</Text>
      : <View style={{ marginTop: S.sm }}><Field label={$t(K + 'write', 'Message the party')} value={txt} onChangeText={setTxt} maxLength={500} onSubmitEditing={send} returnKeyType="send" />
        <Btn small icon="send" title={$t(K + 'send', 'Send')} disabled={!txt.trim()} onPress={send} style={{ marginTop: S.xs }} /></View>}</Card>;
}

/** RAJI here: two quick answers made on this phone, then the full RAJI page (type or speak) and help from a person. */
export function PartyRaji({ state, since, people, says, me, talk, go }: { state: any; since: { current: number }; people: PartyPerson[]; says: Say[]; me: string | null; talk: boolean; go: (route: string) => void }) {
  const [say, setSay] = useState('');
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t("app.screens.PartyParts.raji", "RAJI")}</Text><Text style={T.small}>{$t(K + 'raji_sub', 'Your personal agent, 24/7')}</Text>
    {say ? <Text accessibilityLiveRegion="polite" style={[T.body, { marginTop: S.sm }]}>{say}</Text> : null}
    <View style={[wrap, { marginTop: S.sm }]}>
      {state?.postId ? <Btn small kind="ghost" title={$t(K + 'about', 'What are we watching?')} onPress={() => setSay(aboutVideo(state, partyPos({ pos: state.pos ?? 0, playing: !!state.playing, at: since.current }, Date.now()), people.length))} /> : null}
      {talk ? <Btn small kind="ghost" title={$t(K + 'sum', 'Sum up the chat')} onPress={() => setSay(chatSoFar(says, me))} /> : null}
      <Btn small icon="spark" title={$t(K + 'ask', 'Ask or speak')} onPress={() => go('RajiAsk')} /><Btn small kind="ghost" title={$t(K + 'help', 'Help from a person')} onPress={() => go('ContactSupport')} /></View></Card>;
}

/** NP 60 Party sing-along (features.partyKaraoke, OFF): the host pastes the words ([mm:ss] optional); everyone sees the line that is now. */
export function PartySing({ convId, host, show }: { convId: string; host: boolean; show: Show }) {
  const on = useSwitch('partyKaraoke'); const [d, setD] = useState<any>(null); const [text, setText] = useState(''); const [edit, setEdit] = useState(false);
  const load = () => { call<any>('GET', `/conv/${convId}/party/lyrics`).then(setD).catch(() => setD(null)); };
  useEffect(() => { if (!on) return; load(); const off = onEvent('party.sing', e => { if (e.convId === convId) load(); }); const t = setInterval(load, 4000); return () => { off(); clearInterval(t); }; }, [on, convId]);
  if (!on) return null;
  const save = () => call('PUT', `/conv/${convId}/party/lyrics`, { text }).then(() => { setEdit(false); setText(''); load(); }).catch((e: any) => show(e.message, 'err'));
  const lines: any[] = d?.lines ?? [];
  return <Card style={{ marginBottom: S.md }}>
    <Text accessibilityRole="header" style={T.h3}>{d?.title || $t(K + 'sing', 'Sing along')}</Text>
    {lines.length ? lines.slice(Math.max(0, (d.now ?? 0) - 1), (d.now ?? 0) + 3).map((l, i) => { const now = d.now != null && lines.indexOf(l) === d.now;
      return <Text key={i} style={[now ? T.body : T.small, now ? { fontWeight: '700' } : null, { marginTop: S.xs }]}>{l.words}</Text>; })
      : <Text style={[T.small, { marginTop: S.xs }]}>{host ? $t(K + 'sing_empty_host', 'Paste the words to sing together.') : $t(K + 'sing_empty', 'No words yet.')}</Text>}
    {host ? (edit ? <View style={{ marginTop: S.sm, gap: S.sm }}>
      <Field value={text} onChangeText={setText} multiline placeholder={$t(K + 'sing_hint', '[00:12] First line')} />
      <View style={wrap}><Btn small title={$t(K + 'sing_save', 'Show the words')} onPress={save} /><Btn small title={$t(K + 'sing_cancel', 'Cancel')} onPress={() => setEdit(false)} /></View></View>
      : <View style={[wrap, { marginTop: S.sm }]}><Btn small title={lines.length ? $t(K + 'sing_change', 'Change words') : $t(K + 'sing_add', 'Add words')} onPress={() => setEdit(true)} />
        {lines.length ? <Btn small title={$t(K + 'sing_stop', 'Stop sing-along')} onPress={() => call('DELETE', `/conv/${convId}/party/lyrics`).then(load).catch((e: any) => show(e.message, 'err'))} /> : null}</View>) : null}
  </Card>;
}
