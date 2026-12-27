// Get started (VibeReach U1): the app side of Onboarding v2 (backend/app/routes_onboarding.py, flag onboardingV2).
// Steps (in server order, only those the server lists): Vibe Quiz (POST /onboarding/quiz) → interests (PUT /me/interests)
// → privacy preset (POST /me/privacy-preset) → feed prefs (PUT /me/feed-dial) → follow people (GET /onboarding/suggestions,
// POST /onboarding/follow). Progress is saved (POST /onboarding/progress), so it resumes; skipping is always allowed.
// Admins choose which steps run (defaults.onboarding.steps); a step the server doesn't list is skipped here too.
import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import { pushAnswered, registerPush } from '../lib/push';
import { catalogOn, itemId } from '../lib/catalog10k';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Avatar, Row, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { MyShortId } from '../components/ShortIdChip';
import { call, online, useSession } from '../lib/api';
import { useFeature } from '../lib/config';
import { askSetup, useSetupLeft } from '../lib/setupLeft';
import { shownNext } from '../lib/setupRule';
import { useFocusEffect } from '@react-navigation/native';

type Quiz = { id: string; q: string; options: { id: string; label: string }[] };
type Ob = { steps: string[]; step: string | null; done: boolean; interests: string[]; catalog: string[]; quiz?: Quiz[]; presets?: { id: string; label: string; blurb: string }[]; preset?: string | null };
type Step = 'vibeQuiz' | 'interests' | 'privacy' | 'feedPrefs' | 'follow' | 'notifications';
const ORDER: Step[] = ['vibeQuiz', 'interests', 'privacy', 'feedPrefs', 'follow', 'notifications'];
const LEVELS = [{ v: 0.2, l: 'Less' }, { v: 0.5, l: 'Balanced' }, { v: 0.85, l: 'More' }];
type Sug = { user: { id: string; handle: string; name: string; hue?: number; avatar?: string | null; verified?: boolean }; reason: string; private: boolean };
const MAX_INTERESTS = 10;
const abs = (u?: string | null) => (u ? (u.startsWith('/') ? useSession.getState().apiUrl + u : u) : null);

/** Shown on your profile until onboarding is done (or skipped). Renders nothing when it isn't needed. */
export function GetStartedCard({ navigation }: any) {
  const on = useFeature('onboardingV2'), id = useSession(x => x.activeId), left = useSetupLeft(x => x.left), mine = on && left?.id === id ? left : null, need = mine?.need === true, pct = mine?.pct ?? null;
  const [shown, setShown] = useState(need); const now = useRef(need); now.current = need;
  useFocusEffect(React.useCallback(() => { setShown(o => shownNext(o, now.current, true)); void askSetup(); }, [on, id]));
  useEffect(() => { setShown(o => shownNext(o, need, false)); }, [need]);
  if (!shown || !need) return null;
  return (
    <Card style={{ marginTop: S.md }} onPress={() => navigation.navigate('GetStarted')}>
      <Row icon="spark" title={$t("app.screens.GetStarted.finish_setting_up", "Finish setting up")} sub={$t("app.screens.GetStarted.pick_what_you_re_into_and_follow_a_few_p", "Pick what you're into and follow a few people, so your Stream has something for you")} />
      {pct != null && catalogOn(itemId(54, 10, 1), 'glow') ? <View accessibilityLabel={$t('app.screens.GetStarted.progress', 'Set-up progress')} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: pct }} style={{ marginTop: 8 }}>
        <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line }}><View style={{ width: `${Math.max(4, pct)}%`, height: 6, borderRadius: 3, backgroundColor: C.violet }} /></View>
        <Text style={[T.tiny, { marginTop: 4 }]}>{pct}% done</Text></View> : null}
    </Card>
  );
}

export function GetStarted({ navigation }: any) {
  const [ob, setOb] = useState<Ob | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [step, setStep] = useState<Step>('interests'); const [picked, setPicked] = useState<string[]>([]);
  const [sug, setSug] = useState<Sug[] | null>(null); const [sel, setSel] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  const load = () => {
    if (!online()) { setErr($t('app.screens.GetStarted.sign_in_first', 'Sign in to set up your account.')); return; }
    setErr(null);
    call<Ob>('GET', '/onboarding').then(r => {
      setOb(r); setPicked(r.interests ?? []); setPreset(r.preset ?? null);      // null: the person's own mix. Nothing is picked for them, or Continue would open a private account
      const mine = ORDER.filter(x => r.steps.includes(x) && (x !== 'vibeQuiz' || (r.quiz?.length ?? 0) >= 3) && (x !== 'privacy' || (r.presets?.length ?? 0) > 0));
      setSteps(mine);
      if (!mine.length) setErr($t('app.screens.GetStarted.nothing_to_set_up', 'Nothing to set up right now.')); else setStep(mine.includes(r.step as Step) ? (r.step as Step) : mine[0]);
    }).catch(e => setErr(e.status === 403 ? 'Setup is switched off right now.' : e.message));
  };
  useEffect(load, []);
  const [steps, setSteps] = useState<Step[]>([]); const [ans, setAns] = useState<Record<string, string>>({});
  const [vibe, setVibe] = useState<{ title: string; blurb: string } | null>(null); const [preset, setPreset] = useState<string | null>(null);
  const [dial, setDial] = useState<{ friends: number; hype: number }>({ friends: 0.5, hype: 0.5 }); const dialMine = useRef(false);      // changed here (a chip or the quiz): only then is it saved
  // the person's own dial is shown first; Continue without a tap changes nothing
  useEffect(() => { if (step !== 'feedPrefs' || dialMine.current) return; call<any>('GET', '/me/feed-dial').then(d => { if (!dialMine.current) setDial({ friends: d?.friends ?? 0.5, hype: d?.hype ?? 0.5 }); }).catch(() => {}); }, [step]);
  const next = async (from: Step) => { const i = steps.indexOf(from); const n = steps[i + 1]; if (!n) return finish(); void progress({ step: n }); setStep(n); };      // the place is saved behind the page: a slow line never holds the next step up
  const run = async (fn: () => Promise<void>) => { setBusy(true); try { await fn(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const saveQuiz = () => run(async () => {
    const r = await call<{ vibe: { title: string; blurb: string }; interests: string[]; feedDial: { friends: number; hype: number } }>('POST', '/onboarding/quiz', { answers: ans });
    setVibe(r.vibe); setPicked(r.interests ?? picked);
    if (r.feedDial && (ans.pace || ans.circle)) { const mine = await call<any>('GET', '/me/feed-dial').catch(() => null); if (mine) { dialMine.current = true; setDial({ friends: ans.circle ? r.feedDial.friends : mine.friends ?? 0.5, hype: ans.pace ? r.feedDial.hype : mine.hype ?? 0.5 }); } }      // only what was answered moves the dial
  });
  const savePreset = () => run(async () => { if (preset && preset !== ob?.preset) await call('POST', '/me/privacy-preset', { preset }); await next('privacy'); });
  const saveDial = () => run(async () => { if (dialMine.current) { const d = await call<any>('GET', '/me/feed-dial'); await call('PUT', '/me/feed-dial', { ...d, friends: dial.friends, hype: dial.hype }); } await next('feedPrefs'); });
  const [sugErr, setSugErr] = useState<string | null>(null);
  const loadSug = () => { setSugErr(null); call<Sug[]>('GET', '/onboarding/suggestions?limit=12').then(r => { setSug(r); setSel(r.filter(x => !x.private).slice(0, 5).map(x => x.user.id)); }).catch((e: any) => setSugErr(e?.message || 'Could not load suggestions')); };
  useEffect(() => { if (step === 'follow' && !sug) loadSug(); }, [step]);
  const progress = (body: { step?: string; done?: boolean }) => call('POST', '/onboarding/progress', body).catch(() => {});
  const finish = async () => { await progress({ step: 'done', done: true }); show($t('app.screens.GetStarted.all_set', 'All set')); setTimeout(() => navigation.canGoBack() ? navigation.goBack() : navigation.navigate('Main'), 500); };
  const saveInterests = async () => {
    setBusy(true);
    try {
      await call('PUT', '/me/interests', { interests: picked });
      await next('interests');
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const follow = async () => {
    setBusy(true);
    try {
      if (sel.length) { const r = await call<{ following: number; requested: number }>('POST', '/onboarding/follow', { ids: sel }); show([r.following ? $t('app.screens.GetStarted.following_n', 'Following {n}').replace('{n}', String(r.following)) : '', r.requested ? $t('app.screens.GetStarted.asked_n', '{n} asked to be followed').replace('{n}', String(r.requested)) : ''].filter(Boolean).join(', ') || $t('app.screens.GetStarted.saved_choice', 'Saved')); }
      await next('follow');
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const toggle = (arr: string[], v: string, max = 99) => (arr.includes(v) ? arr.filter(x => x !== v) : arr.length >= max ? arr : [...arr, v]);
  return (
    <View style={{ flex: 1 }}><Screen key={step /* each step begins at its top, not where the last one was scrolled to */}>
      <Header title={$t("app.screens.GetStarted.get_started", "Get started")} sub={steps.length > 1 ? `Step ${steps.indexOf(step) + 1} of ${steps.length}` : 'Quick setup'} onBack={steps.indexOf(step) > 0 ? () => setStep(steps[steps.indexOf(step) - 1]) : undefined} />
      <MyShortId onCopied={() => show($t('app.screens.GetStarted.id_copied', 'ID copied'))} />
      <StepArt step={step} />
      {err ? <LoadError msg={err} onRetry={load} /> : !ob ? <SkeletonCard media={false} /> : step === 'vibeQuiz' ? (vibe ? (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.you_re", "You're")} {vibe.title}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{vibe.blurb}</Text>
        <Btn title={$t("app.screens.GetStarted.continue", "Continue")} icon="check" disabled={busy} onPress={() => run(() => next('vibeQuiz'))} />
      </>) : (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.vibe_quiz", "Vibe Quiz")}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.GetStarted.a_few_taps_to_tune_your_stream_answer_at", "A few taps to tune your Stream. Answer at least 3.")}</Text>
        {ob.quiz!.map(q => (
          <Card key={q.id} style={{ marginBottom: 8 }}>
            <Text style={[T.h3, { marginBottom: 8 }]}>{q.q}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{q.options.map(o => <Chip key={o.id} label={o.label} active={ans[q.id] === o.id} onPress={() => setAns(a => ({ ...a, [q.id]: o.id }))} />)}</View>
          </Card>))}
        <Btn title={busy ? 'Saving…' : 'See my vibe'} icon="spark" disabled={busy || Object.keys(ans).length < 3} style={{ marginTop: S.md }} onPress={saveQuiz} />
      </>)) : step === 'privacy' ? (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.how_open_do_you_want_to_be", "How open do you want to be?")}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.GetStarted.one_tap_sets_your_profile_messages_and_c", "One tap sets your profile, messages and calls. You can change each one later in Settings.")}</Text>
        {ob.presets!.map(x => <Card key={x.id} style={{ marginBottom: 8, borderWidth: 2, borderColor: preset === x.id ? C.violet : 'transparent' }} onPress={() => setPreset(x.id)}><Row icon={preset === x.id ? 'check' : 'lock'} title={x.label} sub={x.blurb} /></Card>)}
        {preset ? null : <Text style={T.small}>{$t("app.screens.GetStarted.keep_mine", "You have your own mix now. It stays as it is unless you choose one here.")}</Text>}
        <Btn title={busy ? 'Saving…' : 'Continue'} icon="check" disabled={busy} style={{ marginTop: S.md }} onPress={savePreset} />
      </>) : step === 'notifications' ? (<>
        {/* EM-17-013: say why before the phone's own permission prompt appears; skipping is fine */}
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.get_told_when_it_matters", "Get told when it matters")}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.GetStarted.messages_and_calls_from_people_you_know_", "Messages and calls from people you know, replies to your Drops, and sign-in alerts. You choose each type later in Settings, and quiet hours keep nights calm. Your phone will ask next.")}</Text>
        <Btn title={busy ? 'Asking…' : 'Allow notifications'} icon="bell" disabled={busy} onPress={() => run(async () => { pushAnswered(); const r = await registerPush(); show(r.message, r.ok ? undefined : 'err'); await next('notifications'); })} />
        <Btn kind="ghost" title={$t("app.screens.GetStarted.not_now", "Not now")} style={{ marginTop: 8 }} disabled={busy} onPress={() => { pushAnswered(); next('notifications'); }} />
      </>) : step === 'feedPrefs' ? (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.tune_your_stream", "Tune your Stream")}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.GetStarted.you_can_change_this_any_time_from_the_st", "You can change this any time from the Stream dial.")}</Text>
        {([['friends', 'Posts from people you follow'], ['hype', 'Trending and new creators']] as const).map(([k, label]) => (
          <Card key={k} style={{ marginBottom: 8 }}>
            <Text style={[T.h3, { marginBottom: 8 }]}>{label}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{LEVELS.map(l => <Chip key={l.l} label={l.l} active={Math.abs(dial[k] - l.v) < 0.17} onPress={() => { dialMine.current = true; setDial(d => ({ ...d, [k]: l.v })); }} />)}</View>
          </Card>))}
        <Btn title={busy ? 'Saving…' : 'Continue'} icon="check" disabled={busy} style={{ marginTop: S.md }} onPress={saveDial} />
      </>) : step === 'interests' ? (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.what_are_you_into", "What are you into?")}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{sayWith($t('app.screens.GetStarted.pick_up_to', "Pick up to {x}"), MAX_INTERESTS)}. This shapes your Interests stream. You can change it any time.</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{ob.catalog.map(i => <Chip key={i} label={i} active={picked.includes(i)} onPress={() => setPicked(p => toggle(p, i, MAX_INTERESTS))} />)}</View>
        <Btn title={busy ? 'Saving…' : picked.length ? `Continue with ${picked.length}` : 'Continue'} icon="check" disabled={busy || !picked.length} style={{ marginTop: S.xl }} onPress={saveInterests} />
      </>) : (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.GetStarted.people_you_might_like", "People you might like")}</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.GetStarted.based_on_what_you_picked_plus_popular_cr", "Based on what you picked, plus popular creators. Private accounts get a follow request.")}</Text>
        {sugErr && !sug ? <Card><Text accessibilityRole="alert" accessibilityLiveRegion="polite" style={[T.small, { color: C.danger }]}>{sugErr}</Text><Btn small kind="ghost" title={$t("app.screens.GetStarted.try_again", "Try again")} onPress={loadSug} style={{ marginTop: 8 }} /></Card> : !sug ? <SkeletonCard media={false} /> : !sug.length ? <Card><Text style={T.small}>{$t("app.screens.GetStarted.no_suggestions_yet_you_can_find_people_a", "No suggestions yet. You can find people any time in Search.")}</Text></Card> :
          sug.map(x => (
            <Card holds key={x.user.id} style={{ marginBottom: 8 }} onPress={() => setSel(s => toggle(s, x.user.id))}>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
                <Avatar name={x.user.name} hue={x.user.hue ?? 260} size={44} uri={abs(x.user.avatar)} />
                <View style={{ flex: 1 }}>
                  <Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.user.name}</Text>
                  <Text style={T.small} numberOfLines={1}>@{x.user.handle.replace(/^@/, '')}{x.private ? ' · private' : ''}</Text>
                  <Text style={[T.small, { color: C.inkSoft }]} numberOfLines={1}>{x.reason}</Text>
                </View>
                {/* nothing is followed until "Follow N and finish", so the chip says Added/Request, never "Following" */}
                <Chip label={sel.includes(x.user.id) ? (x.private ? '✓ Request' : '✓ Added') : 'Follow'} active={sel.includes(x.user.id)} onPress={() => setSel(s => toggle(s, x.user.id))} />
              </View>
            </Card>))}
        <Btn title={busy ? 'Saving…' : steps[steps.length - 1] !== 'follow' ? (sel.length ? `Follow ${sel.length} and continue` : 'Continue') : sel.length ? `Follow ${sel.length} and finish` : 'Finish'} icon="check" disabled={busy} style={{ marginTop: S.lg }} onPress={follow} />
      </>)}
      {ob || err ? <Btn kind="ghost" title={$t("app.screens.GetStarted.skip_for_now", "Skip for now")} style={{ marginTop: S.md }} disabled={busy} onPress={finish} /> : null}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.GetStarted.your_interests_are_only_used_to_rank_you", "Your interests are only used to rank your Stream and for privacy-safe ad topics. You can change them in Ad preferences.")}</Text>
    </Screen>{toast}</View>
  );
}

// EM-04-028: admin-chosen illustration per step (GET /onboarding/art); nothing shows when none is set.
function StepArt({ step }: { step: string }) {
  const [art, setArt] = useState<Record<string, { url: string; alt: string }>>({});
  useEffect(() => { call<any>('GET', '/onboarding/art').then(setArt).catch(() => {}); }, []);
  const a = art[step]; if (!a) return null;
  const { Image } = require('react-native'); const uri = a.url.startsWith('/media/') ? useSession.getState().apiUrl + a.url : a.url;
  return <Image source={{ uri }} accessibilityLabel={a.alt} accessible style={{ width: '100%', height: 180, borderRadius: 18, marginBottom: 12 }} resizeMode="contain" />;
}
