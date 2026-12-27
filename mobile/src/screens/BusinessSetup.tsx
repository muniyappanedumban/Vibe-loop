// LoopVib Business step 1 (features.loopvibBusiness + businessPage, both OFF until the admin turns them on): "Open a business account"
// in five small steps over routes that were there already: POST /business/account (only when there is none), then PUT /org/page.
// Nothing is sent before the last step (with formResume ON the phone keeps what was typed until then), and no money is asked for anywhere here.
import React, { useEffect, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Pressable, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Screen, Header, Btn, Field, Chip, ToggleRow, LoadState, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useFormResume } from '../lib/drafts';
import { t as $t, useConfig } from '../lib/config';
import { STEPS, empty, firstProblem, pageBody, problem, type Setup } from '../lib/businessSetup';

const K = 'app.screens.BusinessSetup.';
const KINDS = ['retail', 'food', 'education', 'entertainment', 'tech', 'services', 'travel', 'beauty', 'fitness', 'local', 'other'];
const kindName = (k: string) => $t(K + 'kind_' + k, k.charAt(0).toUpperCase() + k.slice(1));
const WHY = (): Record<string, string> => ({
  name: $t(K + 'why_name', 'Type the name of your business.'), email: $t(K + 'why_email', 'Type an email address for the business.'),
  handle: $t(K + 'why_handle', 'The @ID needs 3 to 20 small letters, numbers, dots or underscores.'),
  hours: $t(K + 'why_hours', 'Write the hours like 9:00-18:00, or leave the day empty.'), closed: $t(K + 'why_closed', 'Write a closed day like 2026-12-25.'),
});
const DAYS = () => [$t(K + 'mon', 'Monday'), $t(K + 'tue', 'Tuesday'), $t(K + 'wed', 'Wednesday'), $t(K + 'thu', 'Thursday'), $t(K + 'fri', 'Friday'), $t(K + 'sat', 'Saturday'), $t(K + 'sun', 'Sunday')];

export function BusinessSetup() {
  const on = useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).businessPage === true);
  const navigation = useNavigation<any>(); const { toast, show } = useToast();
  const [has, setHas] = useState<boolean | null>(null); const [no, setNo] = useState<string | null>(null), [again, setAgain] = useState(0); const [kinds, setKinds] = useState<string[]>(KINDS); const [f, setF] = useState<Setup>(empty()); const [i, setI] = useState(0);
  const [busy, setBusy] = useState(false); const sending = useRef(false);
  const review = useConfig(x => (x.cfg.features as any).bizSetupReview === true); const [back, setBack] = useState(false);
  useEffect(() => { if (!on) return; let live = true; setNo(null);
    call<any>('GET', '/org/page').then(r => { if (!live) return; setHas(true); if (r.categories?.length) setKinds(r.categories);
      setF(x => ({ ...x, name: r.name ?? '', category: r.category ?? 'other', handle: r.page?.handle ?? '', about: r.page?.about ?? '' })); }).catch(e => { if (!live) return; if (e?.status === 404) setHas(false); else setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again.")); });      // only 404 means: no business yet
    return () => { live = false; }; }, [on, again]);
  const kept = useFormResume<{ f: Setup; i: number }>('businessSetup', { f, i }, on && has !== null, i > 0 || !!(f.name.trim() || f.email.trim() || f.handle.trim() || f.about.trim()), v => { setF(x => ({ ...x, ...v.f })); setI(Math.min(Math.max(0, v.i || 0), STEPS.length - 1)); });      // UX gap 16 (formResume, OFF): kept on this phone until it is opened
  const title = $t(K + 'title', 'Open a business account');
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "Business accounts aren't available right now.")} of={['loopvibBusiness', 'businessPage']} /></Screen>;
  if (has === null) return <Screen><Header title={title} /><LoadState loading={!no} err={no} onRetry={() => setAgain(n => n + 1)} /></Screen>;
  const step = STEPS[i]; const set = (p: Partial<Setup>) => setF(x => ({ ...x, ...p }));
  const next = () => { const w = problem(step, f, has); if (w) return show(WHY()[w], 'err'); setI(i + 1); };
  const open = async () => {
    const bad = firstProblem(f, has); if (bad) { setI(STEPS.indexOf(bad.step)); return show(WHY()[bad.why], 'err'); }
    if (sending.current) return; sending.current = true; setBusy(true);
    try {
      if (!has) { await call('POST', '/business/account', { businessName: f.name.trim(), email: f.email.trim(), category: f.category }); setHas(true); }
      await call('PUT', '/org/page', pageBody(f)); void kept.clear(); navigation.replace('BusinessHome');
    } catch (e: any) { show(e?.message ?? 'Not saved', 'err'); } finally { sending.current = false; setBusy(false); }
  };
  // bizSetupReview: an Edit link next to each answer on the last page, and a way straight back to it.
  const toCheck = () => { const w = problem(step, f, has); if (w) return show(WHY()[w], 'err'); setBack(false); setI(STEPS.length - 1); };
  const editTo = (to: (typeof STEPS)[number] | undefined, label: string) => (review && to ? <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'rv_edit_a', 'Edit {what}').replace('{what}', label)} onPress={() => { setBack(true); setI(STEPS.indexOf(to)); }} hitSlop={8} style={{ minHeight: 44, minWidth: 44, justifyContent: 'center', alignItems: 'flex-end' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t(K + 'rv_edit', 'Edit')}</Text></Pressable> : null);
  const line = (label: string, value: string, to?: (typeof STEPS)[number]) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm, marginBottom: S.xs, ...(review ? { alignItems: 'center' as const } : {}) }}><Text style={[T.small, { color: C.inkSoft }]}>{label}</Text><Text style={[T.small, { flexShrink: 1, textAlign: 'right' }, review ? { marginLeft: 'auto' } : null]}>{value || '-'}</Text>{editTo(to, label)}</View>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={`${$t(K + 'step', 'Step')} ${i + 1} / ${STEPS.length}`} />
    {kept.resumed ? <Card style={{ marginBottom: S.md }}><Text style={T.small}>{$t(K + 'resumed', 'We kept what you typed. Go on where you stopped.')}</Text>
      <Btn small kind="ghost" title={$t(K + 'start_over', 'Start over')} disabled={busy} onPress={() => { void kept.clear(true); setF(x => ({ ...empty(), ...(has ? { name: x.name, category: x.category } : {}) })); setI(0); }} style={{ alignSelf: 'flex-start', marginTop: S.xs }} /></Card> : null}
    <View style={{ flexDirection: 'row', gap: 4, marginBottom: S.md }} accessibilityLabel={`${i + 1} / ${STEPS.length}`}>{STEPS.map((s, n) => <View key={s} style={{ flex: 1, height: 4, borderRadius: 2, backgroundColor: n <= i ? C.violet : C.line }} />)}</View>
    {step === 'name' ? <Card>
      <Text style={T.h3}>{$t(K + 'h_name', 'What is your business?')}</Text>
      {has ? <Text style={[T.small, { marginTop: S.xs }]}>{f.name} · {$t(K + 'has', 'this account already has a business. Choose its kind.')}</Text> : <>
        <Field label={$t(K + 'name', 'Business name')} value={f.name} onChangeText={v => set({ name: v })} maxLength={120} />
        <Field label={$t(K + 'email', 'Business email')} value={f.email} onChangeText={v => set({ email: v })} autoCapitalize="none" keyboardType="email-address" maxLength={200} /></>}
      <Text style={[T.small, { color: C.inkSoft, marginVertical: S.xs }]}>{$t(K + 'kind', 'Kind of business')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{kinds.map(k => <Chip key={k} label={kindName(k)} active={f.category === k} onPress={() => set({ category: k })} />)}</View>
    </Card> : null}
    {step === 'page' ? <Card>
      <Text style={T.h3}>{$t(K + 'h_page', 'Your page')}</Text>
      <Field label={$t(K + 'id', 'Business @ID')} value={f.handle} onChangeText={v => set({ handle: v.replace(/^@/, '').toLowerCase() })} autoCapitalize="none" autoCorrect={false} maxLength={20} />
      <Text style={[T.small, { color: C.inkSoft, marginBottom: S.xs }]}>{$t(K + 'id_how', 'People find and share your business with this. It can be changed once in 30 days.')}</Text>
      <Field label={$t(K + 'about', 'About (what you sell or do)')} value={f.about} onChangeText={v => set({ about: v })} multiline maxLength={600} />
    </Card> : null}
    {step === 'hours' ? <Card>
      <Text style={T.h3}>{$t(K + 'h_hours', 'Hours and closed days')}</Text>
      <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'hours_how', 'Like 9:00-18:00. Leave a day empty when you are closed.')}</Text>
      {DAYS().map((d, n) => <Field key={n} label={d} value={f.days[n]} onChangeText={v => set({ days: f.days.map((y, j) => (j === n ? v : y)) })} maxLength={15} />)}
      <Btn small kind="ghost" title={$t(K + 'copy', 'Use Monday for every day')} onPress={() => set({ days: Array(7).fill(f.days[0]) })} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} />
      <Field label={$t(K + 'closed', 'Closed days (holidays)')} value={f.closed} onChangeText={v => set({ closed: v })} placeholder="2026-12-25, 2027-01-26" maxLength={700} />
    </Card> : null}
    {step === 'buttons' ? <Card>
      <Text style={T.h3}>{$t(K + 'h_buttons', 'Buttons on your page')}</Text>
      <ToggleRow label={$t(K + 'b_message', 'Message')} value={f.buttons.message} onChange={(v: boolean) => set({ buttons: { ...f.buttons, message: v } })} />
      <ToggleRow label={$t(K + 'show_phone', 'Show the phone number of my account')} value={f.showPhone} onChange={(v: boolean) => set({ showPhone: v, buttons: { ...f.buttons, call: v && f.buttons.call } })} />
      {f.showPhone ? <ToggleRow label={$t(K + 'b_call', 'Call')} value={f.buttons.call} onChange={(v: boolean) => set({ buttons: { ...f.buttons, call: v } })} /> : null}
      <ToggleRow label={$t(K + 'show_address', 'Show the address we verified')} value={f.showAddress} onChange={(v: boolean) => set({ showAddress: v, buttons: { ...f.buttons, directions: v && f.buttons.directions } })} />
      {f.showAddress ? <ToggleRow label={$t(K + 'b_directions', 'Directions')} value={f.buttons.directions} onChange={(v: boolean) => set({ buttons: { ...f.buttons, directions: v } })} /> : null}
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'later', 'The number and address appear to people once your business is verified. Until then only Message is shown.')}</Text>
    </Card> : null}
    {step === 'check' ? <Card>
      <Text style={T.h3}>{$t(K + 'h_check', 'Check and open')}</Text>
      {line($t(K + 'name', 'Business name'), f.name, has ? undefined : 'name')}{review && !has ? line($t(K + 'email', 'Business email'), f.email, 'name') : null}{line($t(K + 'kind', 'Kind of business'), kindName(f.category), 'name')}{line($t(K + 'id', 'Business @ID'), f.handle ? '@' + f.handle : '', 'page')}
      {review ? line($t(K + 'rv_about', 'About'), f.about.trim() ? (f.about.trim().length > 60 ? f.about.trim().slice(0, 60) + '…' : f.about.trim()) : $t(K + 'no_hours', 'Not given'), 'page') : null}
      {line($t(K + 'h_hours', 'Hours and closed days'), f.days.some(d => d.trim()) ? DAYS().filter((_, n) => f.days[n].trim()).map((d, n) => d.slice(0, 3)).join(', ') : $t(K + 'no_hours', 'Not given'), 'hours')}
      {line($t(K + 'h_buttons', 'Buttons on your page'), [f.buttons.message && $t(K + 'b_message', 'Message'), f.buttons.call && f.showPhone && $t(K + 'b_call', 'Call'), f.buttons.directions && f.showAddress && $t(K + 'b_directions', 'Directions')].filter(Boolean).join(', '), 'buttons')}
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'free', 'Opening the page costs nothing. You can change all of this later.')}</Text>
    </Card> : null}
    <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.md }}>
      {i > 0 ? <Btn kind="ghost" title={$t(K + 'back', 'Back')} disabled={busy} onPress={() => setI(i - 1)} style={{ flex: 1 }} /> : null}
      {step === 'check' ? <Btn title={$t(K + 'open', 'Open my business page')} disabled={busy} onPress={open} style={{ flex: 2 }} /> : review && back ? <Btn title={$t(K + 'rv_back', 'Back to the summary')} onPress={toCheck} style={{ flex: 2 }} /> : <Btn title={$t(K + 'next', 'Next')} onPress={next} style={{ flex: 2 }} />}
    </View>
  </Screen>{toast}</View>;
}
