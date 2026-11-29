// Shown over the app when the server says a required document (Terms, Privacy) needs your consent: first sign-in, or a
// new version was published. Nothing shows on older servers without /me/consents. Declining means signing out — the
// service can't run without Terms + Privacy — and says so plainly.
import React, { useEffect, useState } from 'react';
import { Modal, View, Text, Pressable, ScrollView, Linking } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Toggle } from './UI';
import { Icon } from './Icon';
import { useSession } from '../lib/api';
import { useConsents, DOCS, DocKey, openDoc, NOT_PUBLISHED } from '../lib/consents';
import { signOut } from '../lib/sync';
import { claim, release } from '../lib/guard';
import { same, scope } from '../lib/accountScope';

export function ConsentGate() {
  const active = useSession(s => (s.mode === 'online' ? s.activeId : null)); const { c, load, give } = useConsents(); const [missing, setMissing] = useState<Record<string, boolean>>({});
  const [ticked, setTicked] = useState<Record<string, boolean>>({}); const [mkt, setMkt] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const mine = React.useRef(scope()).current; useEffect(() => () => release('consent'), []);   // App mounts this anew for every account
  useEffect(() => { if (active) load(); }, [active]);
  const need = (c?.needsConsent ?? []).filter(d => DOCS[d]?.required) as DocKey[];
  // highest-priority overlay: announcements, promos and toasts wait until consent is given (lib/guard)
  useEffect(() => { if (active && need.length) claim('consent'); else release('consent'); }, [active, need.length]);
  if (!active || !need.length) return null;
  const first = need.every(d => !c?.documents?.[d]?.acceptedVersion);
  const accept = async () => {
    if (!same(mine)) return; setBusy(true); setErr(null);
    try { for (const d of need) await give(d, true); if (mkt && !c?.documents?.marketing?.accepted) await give('marketing', true); }
    catch (e: any) { setErr(e?.message ?? 'Could not save — try again'); } finally { setBusy(false); }
  };
  return (
    <Modal visible animationType="slide" presentationStyle="fullScreen" onRequestClose={() => {}}>
      <ScrollView style={{ flex: 1, backgroundColor: C.bg }} contentContainerStyle={{ padding: S.lg, paddingTop: 56 }}>
        <Text style={T.h1}>{first ? 'Before you start' : 'We updated our terms'}</Text>
        <Text style={[T.small, { marginTop: 6, marginBottom: S.lg }]}>{first ? 'Please read and accept these to use VibeLoop.' : 'Please read what changed and accept to keep using VibeLoop.'} We keep a record of what you accepted and when, and you can review it any time in Privacy → Consents.</Text>
        {need.map(d => (
          <Card key={d} style={{ marginBottom: 10 }}>
            <Text style={T.h3}>{DOCS[d].title} <Text style={T.tiny}>· version {c!.documents[d].current}</Text></Text>
            <Text style={[T.small, { marginTop: 4 }]}>{DOCS[d].what}</Text>
            <Pressable onPress={() => openDoc(d).then(ok => !ok && setMissing(m => ({ ...m, [d]: true })))} accessibilityRole="link" style={{ marginTop: 6 }}><Text style={{ color: C.violet, fontWeight: '700' }}>Read the full {DOCS[d].title} →</Text></Pressable>
            {missing[d] ? <Text style={[T.small, { marginTop: 4 }]}>{NOT_PUBLISHED}</Text> : null}
            <Pressable onPress={() => setTicked(t => ({ ...t, [d]: !t[d] }))} accessibilityRole="checkbox" accessibilityState={{ checked: !!ticked[d] }} aria-checked={!!ticked[d]} style={{ flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: 10 }}>
              <View style={{ width: 22, height: 22, borderRadius: 6, borderWidth: 2, borderColor: C.violet, backgroundColor: ticked[d] ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{ticked[d] ? <Icon name="check" size={13} color="#fff" /> : null}</View>
              <Text style={[T.body, { flex: 1 }]}>I have read and accept the {DOCS[d].title}</Text>
            </Pressable>
          </Card>))}
        {c?.documents?.marketing && !c.documents.marketing.accepted ? <Card style={{ marginBottom: 10 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><View style={{ flex: 1 }}><Text style={T.h3}>{DOCS.marketing.title}</Text><Text style={[T.small, { marginTop: 4 }]}>{DOCS.marketing.what}</Text></View>
            <Toggle value={mkt} onChange={setMkt} label="Offers and news" /></View>
        </Card> : null}
        {err ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text> : null}
        <Btn title={busy ? 'Saving…' : 'Accept and continue'} icon="check" disabled={busy || !need.every(d => ticked[d])} onPress={accept} />
        <Btn kind="ghost" title="Decline and sign out" style={{ marginTop: 10 }} disabled={busy} onPress={() => signOut().catch(() => {})} />
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>VibeLoop can't run your account without the Terms and Privacy Policy. Declining signs you out; nothing else changes, and you can come back any time. To erase your data instead, sign in and use Delete account.</Text>
      </ScrollView>
    </Modal>
  );
}
