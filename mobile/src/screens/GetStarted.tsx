// Get started (VibeReach U1): the app side of Onboarding v2 (backend/app/routes_onboarding.py, flag onboardingV2).
// Two short steps: pick what you're into (PUT /me/interests) → follow a few people (GET /onboarding/suggestions,
// POST /onboarding/follow). Progress is saved (POST /onboarding/progress), so it resumes; skipping is always allowed.
// Admins choose which steps run (defaults.onboarding.steps); a step the server doesn't list is skipped here too.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Avatar, Row, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online, useSession } from '../lib/api';
import { useFeature } from '../lib/config';

type Ob = { steps: string[]; step: string | null; done: boolean; interests: string[]; catalog: string[] };
type Sug = { user: { id: string; handle: string; name: string; hue?: number; avatar?: string | null; verified?: boolean }; reason: string; private: boolean };
const MAX_INTERESTS = 10;
const abs = (u?: string | null) => (u ? (u.startsWith('/') ? useSession.getState().apiUrl + u : u) : null);

/** Shown on your profile until onboarding is done (or skipped). Renders nothing when it isn't needed. */
export function GetStartedCard({ navigation }: any) {
  const on = useFeature('onboardingV2'); const [need, setNeed] = useState(false);
  useEffect(() => { if (on && online()) call<Ob>('GET', '/onboarding').then(r => setNeed(!r.done)).catch(() => setNeed(false)); }, [on]);
  if (!need) return null;
  return (
    <Card style={{ marginTop: S.md }} onPress={() => navigation.navigate('GetStarted')}>
      <Row icon="spark" title="Finish setting up" sub="Pick what you're into and follow a few people, so your Stream has something for you" />
    </Card>
  );
}

export function GetStarted({ navigation }: any) {
  const [ob, setOb] = useState<Ob | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [step, setStep] = useState<'interests' | 'follow'>('interests'); const [picked, setPicked] = useState<string[]>([]);
  const [sug, setSug] = useState<Sug[] | null>(null); const [sel, setSel] = useState<string[]>([]); const [busy, setBusy] = useState(false);
  const load = () => {
    if (!online()) { setErr('Sign in to set up your account.'); return; }
    setErr(null);
    call<Ob>('GET', '/onboarding').then(r => {
      setOb(r); setPicked(r.interests ?? []);
      const first = r.steps.includes('interests') && r.step !== 'follow' ? 'interests' : 'follow';
      if (!r.steps.includes('interests') && !r.steps.includes('follow')) setErr('Nothing to set up right now.'); else setStep(first);
    }).catch(e => setErr(e.status === 403 ? 'Setup is switched off right now.' : e.message));
  };
  useEffect(load, []);
  const [sugErr, setSugErr] = useState<string | null>(null);
  const loadSug = () => { setSugErr(null); call<Sug[]>('GET', '/onboarding/suggestions?limit=12').then(r => { setSug(r); setSel(r.filter(x => !x.private).slice(0, 5).map(x => x.user.id)); }).catch((e: any) => setSugErr(e?.message || 'Could not load suggestions')); };
  useEffect(() => { if (step === 'follow' && !sug) loadSug(); }, [step]);
  const progress = (body: { step?: string; done?: boolean }) => call('POST', '/onboarding/progress', body).catch(() => {});
  const finish = async () => { await progress({ step: 'done', done: true }); show('All set'); setTimeout(() => navigation.canGoBack() ? navigation.goBack() : navigation.navigate('Main'), 500); };
  const saveInterests = async () => {
    setBusy(true);
    try {
      await call('PUT', '/me/interests', { interests: picked });
      if (ob?.steps.includes('follow')) { await progress({ step: 'follow' }); setStep('follow'); } else await finish();
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const follow = async () => {
    setBusy(true);
    try {
      if (sel.length) { const r = await call<{ following: number; requested: number }>('POST', '/onboarding/follow', { ids: sel }); show(`Following ${r.following}${r.requested ? ` · ${r.requested} requests sent` : ''}`); }
      await finish();
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const toggle = (arr: string[], v: string, max = 99) => (arr.includes(v) ? arr.filter(x => x !== v) : arr.length >= max ? arr : [...arr, v]);
  const hasBoth = !!ob && ob.steps.includes('interests') && ob.steps.includes('follow');
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Get started" sub={hasBoth ? (step === 'interests' ? 'Step 1 of 2' : 'Step 2 of 2') : 'Quick setup'} />
      {err ? <LoadError msg={err} onRetry={load} /> : !ob ? <SkeletonCard media={false} /> : step === 'interests' ? (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>What are you into?</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>Pick up to {MAX_INTERESTS}. This shapes your Interests stream. You can change it any time.</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{ob.catalog.map(i => <Chip key={i} label={i} active={picked.includes(i)} onPress={() => setPicked(p => toggle(p, i, MAX_INTERESTS))} />)}</View>
        <Btn title={busy ? 'Saving…' : picked.length ? `Continue with ${picked.length}` : 'Continue'} icon="check" disabled={busy || !picked.length} style={{ marginTop: S.xl }} onPress={saveInterests} />
      </>) : (<>
        <Text style={[T.h3, { marginBottom: 6 }]}>People you might like</Text>
        <Text style={[T.small, { marginBottom: S.md }]}>Based on what you picked, plus popular creators. Private accounts get a follow request.</Text>
        {sugErr && !sug ? <Card><Text style={[T.small, { color: C.danger }]}>{sugErr}</Text><Btn small kind="ghost" title="Try again" onPress={loadSug} style={{ marginTop: 8 }} /></Card> : !sug ? <SkeletonCard media={false} /> : !sug.length ? <Card><Text style={T.small}>No suggestions yet. You can find people any time in Search.</Text></Card> :
          sug.map(x => (
            <Card key={x.user.id} style={{ marginBottom: 8 }} onPress={() => setSel(s => toggle(s, x.user.id))}>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
                <Avatar name={x.user.name} hue={x.user.hue ?? 260} size={44} uri={abs(x.user.avatar)} />
                <View style={{ flex: 1 }}>
                  <Text style={T.h3} numberOfLines={1}>{x.user.name}</Text>
                  <Text style={T.small} numberOfLines={1}>@{x.user.handle.replace(/^@/, '')}{x.private ? ' · private' : ''}</Text>
                  <Text style={[T.small, { color: C.inkSoft }]} numberOfLines={1}>{x.reason}</Text>
                </View>
                {/* nothing is followed until "Follow N and finish", so the chip says Added/Request, never "Following" */}
                <Chip label={sel.includes(x.user.id) ? (x.private ? '✓ Request' : '✓ Added') : 'Follow'} active={sel.includes(x.user.id)} onPress={() => setSel(s => toggle(s, x.user.id))} />
              </View>
            </Card>))}
        <Btn title={busy ? 'Saving…' : sel.length ? `Follow ${sel.length} and finish` : 'Finish'} icon="check" disabled={busy} style={{ marginTop: S.lg }} onPress={follow} />
      </>)}
      {ob || err ? <Btn kind="ghost" title="Skip for now" style={{ marginTop: S.md }} disabled={busy} onPress={finish} /> : null}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>Your interests are only used to rank your Stream and for privacy-safe ad topics. You can change them in Ad preferences.</Text>
    </Screen>{toast}</View>
  );
}
