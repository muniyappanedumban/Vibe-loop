// Review and withdraw consents (Privacy dashboard → Consents). Marketing can be switched on/off freely. Terms and Privacy
// are needed to run the account: withdrawing them is the same as leaving, so we point to sign-out / Delete account.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Linking, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Toggle, Btn, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { WorkConsentRow } from './MyWork';
import { useConsents, DOCS, DocKey, openDoc, NOT_PUBLISHED } from '../lib/consents';

const when = (t: number | null) => (t ? new Date(t).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—');

export function Consents({ navigation }: any) {
  const { c, load, give } = useConsents(); const [missing, setMissing] = useState<Record<string, boolean>>({}); const [loaded, setLoaded] = useState(false); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  useEffect(() => { load().finally(() => setLoaded(true)); }, []);
  const setMarketing = async (on: boolean) => { setBusy(true); try { await give('marketing', on); show(on ? 'Offers & news on' : 'Withdrawn — no more offers or news'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const setVoice = async (on: boolean) => { setBusy(true); try { await give('voice', on); show(on ? 'Voice help on' : 'Withdrawn — voice help off'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Consents.consents", "Consents")} sub={$t("app.screens.Consents.what_you_agreed_to_and_when", "What you agreed to, and when")} />
      {!loaded ? <SkeletonCard media={false} /> : !c ? <Card><Text style={T.small}>{$t("app.screens.Consents.nothing_to_show_right_now", "Nothing to show right now.")}</Text></Card> : (<>
        {(Object.keys(DOCS) as DocKey[]).map(d => { const x = c.documents[d]; if (!x) return null; return (
          <Card key={d} style={{ marginBottom: 10 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              <View style={{ flex: 1 }}>
                <Text style={T.h3}>{DOCS[d].title}</Text>
                <Text style={[T.small, { marginTop: 2 }]}>{x.accepted ? `Accepted version ${x.acceptedVersion} · ${when(x.at)}` : x.acceptedVersion ? `Accepted an older version (${x.acceptedVersion}) — current is ${x.current}` : d === 'marketing' || d === 'voice' ? 'Not given' : 'Not accepted yet'}</Text>
              </View>
              {d === 'marketing' ? <Toggle value={!!x.accepted} onChange={v => !busy && setMarketing(v)} label={$t("app.screens.Consents.offers_and_news", "Offers and news")} /> : d === 'voice' ? <Toggle value={!!x.accepted} onChange={v => !busy && setVoice(v)} label={$t("app.screens.Consents.voice_help", "Voice help")} /> : null}
            </View>
            <Text style={[T.small, { marginTop: 6 }]}>{DOCS[d].what}</Text>
            <Pressable onPress={() => openDoc(d).then(ok => !ok && setMissing(m => ({ ...m, [d]: true })))} accessibilityRole="link" style={{ marginTop: 6 }}><Text style={{ color: C.violet, fontWeight: '700' }}>{$t("app.screens.Consents.read_it", "Read it →")}</Text></Pressable>
            {missing[d] ? <Text style={[T.small, { marginTop: 4 }]}>{NOT_PUBLISHED}</Text> : null}
          </Card>); })}
        <WorkConsentRow navigation={navigation} />
        <Card style={{ marginTop: S.sm }}>
          <Text style={T.h3}>{$t("app.screens.Consents.withdraw_terms_or_privacy_consent", "Withdraw Terms or Privacy consent")}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Consents.these_are_needed_to_run_your_account_so_", "These are needed to run your account, so withdrawing them means leaving LoopVib. You can delete your account (with a grace period) and download your data first.")}</Text>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 10 }}>
            <Btn small kind="ghost" title={$t("app.screens.Consents.download_my_data", "Download my data")} icon="download" onPress={() => navigation.navigate('MyData')} />
            <Btn small kind="danger" title={$t("app.screens.Consents.delete_account", "Delete account")} icon="trash" onPress={() => navigation.navigate('DeleteAccount')} />
          </View>
        </Card>
      </>)}
    </Screen>{toast}</View>
  );
}
