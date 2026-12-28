// A 12-week content plan (server: backend/app/content_plan.py; switch contentPlan, OFF). Teach, prove, invite: three posts a week.
// The server gives the ideas in the person's language. RAJI writes a first text when RAJI is on, else a plain template, and the screen says which. Nothing is posted by itself: the owner posts in Glow.
import React, { useCallback, useEffect, useState } from 'react';
import { Icon } from '../components/Icon';
import { Text, View } from 'react-native';
import { CBtn, CCard, CChip, CHeader, CInput, CScreen, CSegmented, ct, useCToast } from '../chat/ui';
import { CC } from '../chat/theme';
import { S } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { confirm } from '../lib/dialog';

type Lang = 'en' | 'ta' | 'ml';
type Slot = { id: string; format: 'video' | 'photo' | 'photos'; title: string; text: string; state: 'planned' | 'drafted' | 'posted' | 'skipped'; by: 'model' | 'template' | null };
type Week = { n: number; phase: 'teach' | 'prove' | 'invite'; slots: Slot[] };
type Plan = { weeks: Week[]; week: number; phases: Record<string, string>; counts: Record<string, number>; lang: Lang; over: boolean; reminders: boolean };
const K = 'app.screens.BizContentPlan.';
const FORMAT: Record<Slot['format'], string> = { video: 'Video', photo: 'Photo', photos: 'Several photos' };
const STATE: Record<Slot['state'], string> = { planned: 'Planned', drafted: 'Drafted', posted: 'Posted', skipped: 'Skipped' };
const LANGS: [Lang, string][] = [['en', 'English'], ['ta', 'தமிழ்'], ['ml', 'മലയാളം']];
const PLAIN_MOST = 200;      // the new-post page keeps this many letters of a text that RAJI didn't write
const phaseOf = (w: number): Week['phase'] => (w <= 4 ? 'teach' : w <= 8 ? 'prove' : 'invite');

export function BizContentPlan({ navigation }: any) {
  const { toast, show } = useCToast(); const [p, setP] = useState<Plan | null>(null); const [err, setErr] = useState<string | null>(null); const [phase, setPhase] = useState<Week['phase']>('teach');
  const [open, setOpen] = useState<string | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [by, setBy] = useState<Slot['by']>(null); const [lang, setLang] = useState<Lang>('en');
  const load = useCallback(() => { setErr(null); call<Plan>('GET', '/me/content-plan').then(x => { setP(x); setLang(x.lang); setPhase(phaseOf(x.week)); }).catch(e => setErr(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.'))); }, []);
  useEffect(load, [load]);
  const run = async (fn: () => Promise<void>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.'), true); } finally { setBusy(false); } };
  const at = (w: number, s: Slot) => `/me/content-plan/${w}/${Number(s.id.split('s')[1])}`;
  const save = (w: number, s: Slot, body: Partial<Slot>) => run(async () => { setP(await call<Plan>('PUT', at(w, s), body)); if (body.state) setOpen(null); show($t('app.chat.BizChatTools.saved', 'Saved')); });
  const draft = (w: number, s: Slot) => run(async () => { const r = await call<{ text: string; by: Slot['by']; plan: Plan }>('POST', `${at(w, s)}/draft`, { lang }); setP(r.plan); setText(r.text); setBy(r.by); });
  /** Saved first, then the ordinary new-post page with the text in it. The person adds the picture and posts. */
  const use = (w: number, s: Slot) => run(async () => { const t = text.trim(); if (t !== s.text) setP(await call<Plan>('PUT', at(w, s), { text: t, ...(s.state === 'planned' ? { state: 'drafted' } : {}) })); navigation.navigate('NewPost', by === 'model' ? { text: t, aiMade: true } : { text: t }); });
  const remind = (w: number, s: Slot) => run(async () => { const d = new Date(Date.now() + 19_800_000); d.setUTCHours(10, 0, 0, 0); await call('POST', `${at(w, s)}/remind`, { at: d.getTime() - 19_800_000 + 86_400_000 }); show($t(K + 'reminded', 'RAJI reminds you tomorrow at 10')); });      // 10 in the morning in India
  const again = async () => { if (await confirm({ title: $t(K + 'again_t', 'Begin again?'), message: $t(K + 'again_m', 'The 12 weeks start this week, and your texts in this plan go.'), ok: $t(K + 'again', 'Begin again'), destructive: true })) await run(async () => { const x = await call<Plan>('DELETE', '/me/content-plan'); setP(x); setOpen(null); setPhase('teach'); }); };
  const posted = p?.counts.posted ?? 0;
  return <View style={{ flex: 1 }}><CScreen onRefresh={load}>
    <CHeader title={$t(K + 'title', 'Content plan')} sub={p ? $t(K + 'sub_n', 'Week {w} of 12 · {n} of 36 posted').replace('{w}', String(p.week)).replace('{n}', String(posted)) : $t(K + 'sub', '12 weeks: teach, prove, invite')} />
    {!p ? <><Text style={ct.small}>{err ?? $t('app.chat.BizChatTools.loading', 'Loading…')}</Text>{err ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.retry', 'Try again')} onPress={load} /> : null}</> : <>
      <CSegmented options={[{ key: 'teach', label: $t(K + 'teach', 'Teach · 1–4') }, { key: 'prove', label: $t(K + 'prove', 'Prove · 5–8') }, { key: 'invite', label: $t(K + 'invite', 'Invite · 9–12') }]} value={phase} onChange={setPhase} style={{ marginBottom: S.sm }} />
      <Text style={[ct.small, { marginBottom: S.md }]}>{p.phases[phase]}</Text>
      {p.weeks.filter(w => w.phase === phase).map(w => <CCard key={w.n} style={{ marginBottom: S.md, gap: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={ct.h3}>{$t(K + 'week', 'Week {n}').replace('{n}', String(w.n))}</Text>{w.n === p.week ? <CChip active label={$t(K + 'now', 'This week')} /> : null}</View>
        {w.slots.map(s => { const isOpen = open === s.id; return <View key={s.id} style={{ gap: S.xs, paddingVertical: S.xs, borderTopWidth: 1, borderTopColor: CC.line }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
            <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: s.state === 'skipped' ? CC.inkSoft : CC.ink, textDecorationLine: s.state === 'skipped' ? 'line-through' : 'none' }}>{s.title}</Text>
              <Text style={ct.small}>{`${$t(K + 'f_' + s.format, FORMAT[s.format])} · ${$t(K + 's_' + s.state, STATE[s.state])}`}</Text></View>
            <CChip label={isOpen ? $t('app.chat.Upi.close', 'Close') : $t(K + 'open', 'Open')} active={isOpen} onPress={() => { setOpen(isOpen ? null : s.id); setText(s.text); setBy(s.by); }} /></View>
          {isOpen ? <View style={{ gap: S.sm }}>
            <CInput label={$t(K + 'words', 'Words for the post')} value={text} onChangeText={setText} maxLength={by === 'model' ? 2200 : PLAIN_MOST} multiline />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{LANGS.map(([k, n]) => <CChip key={k} label={n} active={lang === k} onPress={() => setLang(k)} />)}</View>
            {by ? <Text style={ct.small}>{by === 'model' ? $t(K + 'by_raji', 'Drafted by RAJI from your business facts. Check it before you post.') : $t(K + 'by_template', 'A plain template. Change it to sound like you.')}</Text> : null}
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
              <CBtn small kind="ghost" icon="spark" title={$t(K + 'draft', 'Write a first text')} disabled={busy} onPress={() => draft(w.n, s)} />
              <CBtn small title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy || text === s.text} onPress={() => save(w.n, s, { text, ...(s.state === 'planned' && text.trim() ? { state: 'drafted' as const } : {}) })} />
              <CBtn small kind="ghost" icon="plus" title={$t(K + 'use', 'Use it in a post')} disabled={busy || !text.trim()} onPress={() => use(w.n, s)} />
              {p.reminders && s.state !== 'posted' ? <CBtn small kind="ghost" title={$t(K + 'remind', 'Remind me tomorrow')} disabled={busy} onPress={() => remind(w.n, s)} /> : null}
              {s.state === 'posted' ? <View style={{ minHeight: 36, paddingHorizontal: S.md, borderRadius: 999, backgroundColor: CC.sunSoft, justifyContent: 'center' }} accessible accessibilityLabel={$t(K + 'is_posted', 'Posted')}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><Icon name="check" size={16} color={CC.ink} /><Text style={{ fontWeight: '800', color: CC.ink }}>{$t(K + 'is_posted', 'Posted')}</Text></View></View>
                : <CBtn small kind="ink" title={$t(K + 'posted', 'I posted it')} disabled={busy} onPress={() => save(w.n, s, { state: 'posted' })} />}
              <CBtn small kind="ghost" title={s.state === 'skipped' || s.state === 'posted' ? $t(K + 'back', 'Plan it again') : $t(K + 'skip', 'Skip')} disabled={busy} onPress={() => save(w.n, s, { state: s.state === 'skipped' || s.state === 'posted' ? 'planned' : 'skipped' })} /></View>
          </View> : null}</View>; })}
      </CCard>)}
      {p.over ? <Text style={ct.small}>{$t(K + 'over', 'These 12 weeks are over.')}</Text> : null}
      <CBtn small kind="ghost" title={$t(K + 'again', 'Begin again')} disabled={busy} onPress={again} />
    </>}
  </CScreen>{toast}</View>;
}
