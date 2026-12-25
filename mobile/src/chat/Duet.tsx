// RAJI Duet controls for a 1:1 Hush chat (owner 13 Dec, behind features.rji + rjiTools + rjiDuet, all OFF by default).
// DuetToggle sits in the chat's settings; DuetAsk sits above the message box and shows only once both people turned Duet on.
// RAJI never reads the chat: only the question typed here is sent, and the answer goes into the chat only when I tap Post.
import { t as $t } from '../lib/config';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { create } from 'zustand';
import { Text, View } from 'react-native';
import { CC } from './theme';
import { CBtn, CInput, CRow, CToggle, ct } from './ui';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';

/** Text colours from the live Skyline tokens (light, dark, glass); the earlier fixed greys while Skyline is off. */
function useInk() { const sky = useSkyline('hush'); return { ink: sky?.c.ink ?? CC.ink, soft: sky?.c.inkSoft ?? CC.inkSoft, line: sky?.c.line ?? CC.line, bad: sky?.c.danger ?? CC.coral }; }
import { DUET_PRIVACY, DUET_Q_MAX, duetCanAsk, duetPost, duetShown, duetSub, type DuetState } from './duetRules';

const useDuet = create<{ by: Record<string, DuetState>; set: (id: string, st: DuetState) => void }>(set => ({ by: {}, set: (id, st) => set(s => ({ by: { ...s.by, [id]: st } })) }));
const path = (id: string) => `/rji/duet/${encodeURIComponent(id)}`;

function useDuetState(convId: string, on: boolean) {
  const st = useDuet(s => s.by[convId]) ?? null; const put = useDuet(s => s.set); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<DuetState>('GET', path(convId)).then(r => { put(convId, r); setErr(null); }).catch(e => setErr(e?.message ?? $t('app.chat.Duet.could_not_load_duet', 'Could not load Duet'))); }, [on, convId, put]);
  return { st, err, setErr, put };
}

export function DuetToggle({ c }: { c: { id: string; group?: boolean; title?: string } }) {
  const on = useConfig(x => duetShown(x.cfg.features as any, c)); const { st, err, setErr, put } = useDuetState(c.id, on); const [busy, setBusy] = useState(false); const k = useInk();
  if (!on) return null;
  const flip = (v: boolean) => { if (busy) return; setBusy(true); call<DuetState>('PUT', path(c.id), { on: v }).then(r => { put(c.id, r); setErr(null); }).catch(e => setErr(e?.message ?? $t('app.chat.Duet.not_saved', 'Not saved'))).finally(() => setBusy(false)); };
  return <View>
    <CRow icon="spark" title={c.group ? $t("app.chat.Duet.group", "RAJI in this group") : "RAJI Duet"} sub={duetSub(st, c.title || 'your friend')} right={c.group && !st?.canChange ? undefined : <CToggle value={!!st?.you} onChange={flip} label={$t("app.chat.Duet.raji_duet_in_this_chat", "RAJI Duet in this chat")} />} />
    <Text style={[ct.small, { marginBottom: 6, color: k.soft }]}>{DUET_PRIVACY}</Text>
    {err ? <Text style={[ct.small, { color: k.bad }]} accessibilityRole="alert">{err}</Text> : null}</View>;
}

export function DuetAsk({ c, post }: { c: { id: string; group?: boolean }; post: (text: string) => Promise<any> }) {
  const on = useConfig(x => duetShown(x.cfg.features as any, c)); const { st } = useDuetState(c.id, on); const k = useInk();
  const [open, setOpen] = useState(false); const [q, setQ] = useState(''); const [busy, setBusy] = useState(false);
  const [ans, setAns] = useState<{ q: string; text: string } | null>(null); const [note, setNote] = useState<string | null>(null);
  if (!on || !st?.active) return null;
  if (!open) return <View style={{ flexDirection: 'row', marginBottom: 6 }}><CBtn small kind="ghost" icon="spark" title={$t("app.chat.Duet.ask_raji", "Ask RAJI")} onPress={() => setOpen(true)} /></View>;
  const ask = () => { const asked = q.trim(); setBusy(true); setNote(null); setAns(null);
    call<{ available: boolean; text: string | null; note: string | null }>('POST', `${path(c.id)}/ask`, { q: asked })
      .then(r => (r.available && r.text ? setAns({ q: asked, text: r.text }) : setNote(r.note ?? $t('app.chat.Duet.raji_could_not_answer_right_no', 'RAJI could not answer right now.')))).catch(e => setNote(e?.message ?? $t('app.chat.Duet.raji_could_not_answer_right_no', 'RAJI could not answer right now.'))).finally(() => setBusy(false)); };
  const send = () => { if (!ans) return; setBusy(true); post(duetPost(ans.q, ans.text)).then(() => { setAns(null); setQ(''); setOpen(false); }).catch(e => setNote(e?.message ?? $t('app.chat.Duet.not_sent', 'Not sent'))).finally(() => setBusy(false)); };
  return <View style={{ borderWidth: 1, borderColor: k.line, borderRadius: 16, padding: vsp(10), marginBottom: 6, gap: 6 }}>
    <Text style={[ct.tiny, { color: k.soft }]}>{c.group ? "RAJI" : "RAJI DUET"}</Text>
    <CInput label={$t("app.chat.Duet.ask_raji", "Ask RAJI")} value={q} onChangeText={setQ} maxLength={DUET_Q_MAX} multiline placeholder={c.group ? $t("app.chat.Duet.group_ph", "Type a question for the group") : "Type a question for both of you"} />
    <Text style={[ct.small, { color: k.soft }]}>{DUET_PRIVACY}</Text>
    {ans ? <View style={{ gap: 4 }}><Text style={[ct.tiny, { color: k.soft }]}>{$t("app.chat.Duet.raji_ai_written", "RAJI (AI-WRITTEN)")}</Text><Text style={{ color: k.ink }}>{ans.text}</Text></View> : null}
    {note ? <Text style={[ct.small, { color: k.soft }]} accessibilityRole="alert">{note}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      {ans ? <CBtn small title={$t("app.chat.Duet.post_to_chat", "Post to chat")} disabled={busy} onPress={send} /> : null}
      <CBtn small kind={ans ? 'ghost' : 'aqua'} title={busy && !ans ? 'Thinking…' : ans ? 'Ask again' : 'Ask'} disabled={!duetCanAsk(st, q, busy)} onPress={ask} />
      <CBtn small kind="ghost" title={$t("app.chat.Duet.close", "Close")} onPress={() => { setOpen(false); setAns(null); setNote(null); }} /></View>
  </View>;
}
