// Owner 15 Dec ("OK all"): small additions to Hush. Each reads its own switch (=== true). Server: social_extras.py; plain rules: lib/chatExtras.ts.
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { t as $t, useSwitch } from '../lib/config';
import { call, useSession } from '../lib/api';
import { LOCALE } from '../lib/locale';
import { monthGrid } from '../lib/myDayRest';
import { dayKey, isFuture } from '../lib/chatExtras';
import { CHOICES, HAIR, SKIN, START, type AvatarSpec } from '../lib/avatarSpec';
import { useExtras } from '../components/SocialExtras';
import { CC } from './theme';
import { Field } from '../components/UI';
import { PersonPick } from '../components/PersonPick';
import { nextFor, picsOf, type Who } from '../lib/people';
import { usePeople } from '../lib/usePeople';
import { CBtn, CCard, CChip, CIconBtn, CSegmented, CToggleRow, ct } from './ui';

const MOODS = [['happy', 'Happy'], ['laugh', 'Laughing'], ['love', 'Love'], ['sad', 'Sad'], ['wow', 'Wow'], ['cool', 'Cool'], ['sleepy', 'Sleepy'], ['party', 'Party']] as const;
const key = () => `vl_avatar_spec:${useSession.getState().activeId}`;
/** avatarStickers: my face in eight moods. Tap one to send it. The parts I chose are remembered on this phone. */
export function AvatarStickers({ onSend }: { onSend: (url: string) => void }) {
  const on = useSwitch('avatarStickers'); const [spec, setSpec] = useState<AvatarSpec | null>(null); const [img, setImg] = useState<Record<string, string>>({}); const [edit, setEdit] = useState(false); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on) AsyncStorage.getItem(key()).then(v => setSpec(v ? { ...START, ...JSON.parse(v) } : START)).catch(() => setSpec(START)); }, [on]);
  const [who, setWho] = useState<Who | null>(null), [words, setWords] = useState(''), { people } = usePeople('stickers', on), good = !who || (!!picsOf(people, who.who, who.wear) && (who.who !== 'mine' || nextFor(people?.mine, who.wear) === 'ready')), moods = MOODS.filter(([m]) => !who || m !== 'sad'), ask = who ? { who: who.who, wear: who.wear, words: words.trim() } : { spec };      // a person has no crying picture
  useEffect(() => { if (!on || !spec || !good) return; setImg({}); let live = true; const t = setTimeout(async () => { setErr(null);
    for (const [m] of moods) { if (!live) return; try { const r = await call<{ image: string }>('POST', '/me/avatar-stickers/preview', { ...ask, mood: m }); if (live) setImg(x => ({ ...x, [m]: r.image })); } catch (e: any) { if (live) setErr(e.message); return; } } }, who ? 600 : 300);
    return () => { live = false; clearTimeout(t); }; }, [on, good, JSON.stringify(ask)]);
  if (!on || !spec) return null;
  const set = (p: Partial<AvatarSpec>) => { const n = { ...spec, ...p }; setSpec(n); AsyncStorage.setItem(key(), JSON.stringify(n)).catch(() => {}); };
  const send = (mood: string) => { if (busy || !good) return; setBusy(true); call<{ url: string }>('POST', '/me/avatar-stickers', { ...ask, mood }).then(r => onSend(r.url)).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  const dots = (list: string[], v: number, pick: (i: number) => void, label: string) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 6 }}>{list.map((c, i) => <Pressable key={c} onPress={() => pick(i)} accessibilityRole="radio" accessibilityState={{ selected: v === i }} accessibilityLabel={`${label} ${i + 1}`} hitSlop={6} style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: c, borderWidth: v === i ? 3 : 1, borderColor: v === i ? CC.teal : CC.line }} />)}</View>;
  return <View>
    {people && (people.items.length || people.mine) ? <View style={{ gap: 8, marginBottom: 8 }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><CChip label={$t("app.chat.ChatExtras.by_parts", "Drawn from parts")} active={!who} onPress={() => setWho(null)} /><CChip label={$t("app.chat.ChatExtras.with_person", "With a person")} active={!!who} onPress={() => setWho(w => w ?? (people.mine?.have || !people.items.length ? { who: 'mine', wear: '' } : { who: people.items[0].id, wear: '' }))} /></View>
      {who ? <><PersonPick place="stickers" value={who} onChange={setWho} /><Field label={$t("app.chat.ChatExtras.sticker_words", "Words on the sticker")} value={words} onChangeText={setWords} maxLength={24} /></> : null}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>{moods.map(([m, l]) => <Pressable key={m} disabled={busy || !good} onPress={() => send(m)} accessibilityRole="button" accessibilityLabel={`${$t("app.chat.ChatExtras.send_sticker", "Send sticker")}: ${l}`} style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: CC.line }}>
      {img[m] ? <Image source={{ uri: img[m] }} style={{ width: 72, height: 72 }} /> : null}</Pressable>)}</View>
    {err ? <Text style={[ct.small, { marginTop: 6 }]} accessibilityLiveRegion="polite">{err}</Text> : null}
    {who ? null : <View style={{ flexDirection: 'row', marginTop: 8 }}><CChip icon="edit" active={edit} label={$t("app.chat.ChatExtras.change_avatar", "Change my avatar")} onPress={() => setEdit(!edit)} /></View>}
    {edit && !who ? <View style={{ marginTop: 6 }}>
      <Text style={ct.small}>{$t("app.chat.ChatExtras.skin", "Skin")}</Text>{dots(SKIN, spec.skin, skin => set({ skin }), $t("app.chat.ChatExtras.skin", "Skin"))}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{CHOICES.hair.map(([v, l]) => <CChip key={v} label={l} active={spec.hair === v} onPress={() => set({ hair: v })} />)}</View>
      {dots(HAIR, spec.hairColour, hairColour => set({ hairColour }), $t("app.chat.ChatExtras.hair_colour", "Hair colour"))}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{CHOICES.extra.map(([v, l]) => <CChip key={v} label={l} active={spec.extra === v} onPress={() => set({ extra: v })} />)}</View>
    </View> : null}
  </View>;
}

const WEEK = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
/** chatGoToDate: a month to pick a day from. find: opens the chat there and says what happened. */
export function GoToDate({ find }: { find: (day: string) => Promise<void> }) {
  const on = useSwitch('chatGoToDate'); const n = new Date(); const [open, setOpen] = useState(false); const [at, setAt] = useState({ y: n.getFullYear(), m: n.getMonth() }); const [busy, setBusy] = useState(false);
  if (!on) return null;
  if (!open) return <View style={{ flexDirection: 'row', marginBottom: 10 }}><CChip icon="clock" label={$t("app.chat.ChatExtras.go_to_date", "Go to a date")} onPress={() => setOpen(true)} /></View>;
  const go = (k: number) => setAt(a => { const d = new Date(a.y, a.m + k, 1); return { y: d.getFullYear(), m: d.getMonth() }; }); const last = isFuture(at.y, at.m + 1, 1);
  return <CCard style={{ marginBottom: 10 }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
      <CIconBtn name="back" label={$t("app.chat.ChatExtras.month_before", "Month before")} onPress={() => go(-1)} />
      <Text style={ct.h3} accessibilityLiveRegion="polite">{new Date(at.y, at.m, 1).toLocaleDateString(LOCALE, { month: 'long', year: 'numeric' })}</Text>
      <View style={{ opacity: last ? 0.3 : 1, transform: [{ rotate: '180deg' }] }}><CIconBtn name="back" label={$t("app.chat.ChatExtras.month_after", "Month after")} onPress={last ? undefined : () => go(1)} /></View></View>
    <View style={{ flexDirection: 'row' }} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>{WEEK.map((d, i) => <Text key={i} style={[ct.small, { flex: 1, textAlign: 'center' }]}>{d}</Text>)}</View>
    {monthGrid(at.y, at.m).map((w, i) => <View key={i} style={{ flexDirection: 'row' }}>{w.map((d, j) => { if (!d) return <View key={j} style={{ flex: 1 }} />; const off = busy || isFuture(at.y, at.m, d);
      return <Pressable key={j} disabled={off} accessibilityRole="button" accessibilityState={{ disabled: off }} accessibilityLabel={new Date(at.y, at.m, d).toLocaleDateString(LOCALE, { day: 'numeric', month: 'long' })} onPress={() => { setBusy(true); find(dayKey(at.y, at.m, d)).finally(() => setBusy(false)); }}
        style={{ flex: 1, height: 44, alignItems: 'center', justifyContent: 'center', opacity: off ? 0.35 : 1 }}><Text style={{ color: CC.ink, fontWeight: '700' }}>{d}</Text></Pressable>; })}</View>)}
    <CBtn small kind="ghost" title={busy ? $t("app.chat.ChatExtras.looking", "Looking…") : $t("app.chat.ChatExtras.close", "Close")} disabled={busy} onPress={() => setOpen(false)} />
  </CCard>;
}

/** groupEveryone: who may write @everyone. Admins choose; everybody can read it. */
export function EveryoneCard({ id, admin }: { id: string; admin: boolean }) {
  const on = useSwitch('groupEveryone'); const [v, setV] = useState<{ who: 'admins' | 'all' | 'off'; may: boolean; perHour: number } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<any>('GET', `/conv/${id}/everyone`).then(setV).catch(e => setErr(e.message)); }, [on, id]);
  if (!on || (!v && !err)) return null;
  const who = v?.who ?? 'admins'; const put = (w: typeof who) => call<any>('PUT', `/conv/${id}/everyone`, { who: w }).then(r => { setV(r); setErr(null); }).catch(e => setErr(e.message));
  return <CCard style={{ marginBottom: 10 }}><Text style={ct.h3}>@everyone</Text>
    <Text style={[ct.small, { marginBottom: 8 }]}>{$t("app.chat.ChatExtras.everyone_why", "Write @everyone in a message to alert the whole group. People who muted the group are not disturbed.")}</Text>
    {admin ? <CSegmented value={who} onChange={put} options={[{ key: 'admins', label: $t("app.chat.ChatExtras.only_admins", "Only admins") }, { key: 'all', label: $t("app.chat.ChatExtras.all_members", "All members") }, { key: 'off', label: $t("app.chat.ChatExtras.nobody", "Nobody") }]} />
      : <Text style={ct.small}>{v?.may ? $t("app.chat.ChatExtras.you_may", "You can use it here.") : $t("app.chat.ChatExtras.you_may_not", "Only the group's admins can use it here.")}</Text>}
    {err ? <Text style={ct.small}>{err}</Text> : null}</CCard>;
}

/** My two choices in Hush privacy. */
export function HushChoices() {
  const keep = useSwitch('chatKeepMsg'), every = useSwitch('groupEveryone'); const [v, put] = useExtras(keep || every); if (!v || (!keep && !every)) return null;
  return <CCard style={{ marginBottom: 12 }}>
    {keep ? <CToggleRow value={v.keepMine} onChange={x => put({ keepMine: x })} label={$t("app.chat.ChatExtras.keep_mine", "Others may keep my disappearing messages")} /> : null}
    {every ? <CToggleRow value={v.everyone} onChange={x => put({ everyone: x })} label={$t("app.chat.ChatExtras.everyone_me", "@everyone in groups can alert me")} /> : null}</CCard>;
}
