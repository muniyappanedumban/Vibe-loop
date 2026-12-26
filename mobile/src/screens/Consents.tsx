// Review and withdraw consents (Privacy dashboard → Consents). Marketing can be switched on/off freely. Terms and Privacy
// are needed to run the account: withdrawing them is the same as leaving, so we point to sign-out / Delete account.
import { t as $t, useSwitch } from '../lib/config';
import { linkInk } from '../lib/linkInk';
import { call } from '../lib/api';
import { dateTime, date } from '../lib/locale';
import React, { useEffect, useState } from 'react';
import { View, Text, Linking, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, LoadState, Toggle, Btn, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { online } from '../lib/api';
import { WorkConsentRow } from './MyWork';
import { MyVoices } from '../components/MyVoices';
import { useConsents, DOCS, DocKey, openDoc, NOT_PUBLISHED } from '../lib/consents';
import { websitePage } from '../lib/links';

const when = (t: number | null) => (t ? date(new Date(t), { day: 'numeric', month: 'short', year: 'numeric' }) : '—');

export function Consents({ navigation }: any) {
  const { c, load, give } = useConsents(); const [missing, setMissing] = useState<Record<string, boolean>>({}); const [loaded, setLoaded] = useState(false); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  // UX gap 13 (consentHistory, OFF): every version accepted or withdrawn, with dates, under each document.
  const histOn = useSwitch('consentHistory'); const [hist, setHist] = useState<{ document: string; version: string; accepted: boolean; at: number }[] | null>(null); const [histErr, setHistErr] = useState(false); const [opened, setOpened] = useState<string | null>(null); const thanks = websitePage('/licences');
  const loadHist = () => { setHistErr(false); call<{ items: any[] }>('GET', '/me/consents/history').then(r => setHist(r.items ?? [])).catch(() => setHistErr(true)); };
  const read = () => { setLoaded(false); load().finally(() => setLoaded(true)); }; useEffect(read, []);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (histOn) loadHist(); }, [histOn, c?.documents?.marketing?.at, c?.documents?.voice?.at, c?.documents?.face?.at]);      // a change here shows up in the list
  const setMarketing = async (on: boolean) => { setBusy(true); try { await give('marketing', on); show(on ? $t('app.screens.Consents.offers_on', 'Offers and news are on') : $t('app.screens.Consents.offers_off', 'Withdrawn. No more offers or news')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const setVoice = async (on: boolean) => { setBusy(true); try { await give('voice', on); show(on ? $t('app.screens.Consents.voice_on', 'Voice help is on') : $t('app.screens.Consents.voice_off', 'Withdrawn. Voice help is off')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const setFace = async (on: boolean) => { setBusy(true); try { await give('face', on); show(on ? $t('app.screens.Consents.face_on', 'Your phone may look at the photos you choose') : $t('app.screens.Consents.face_off', 'Withdrawn. The avatar from your photos is deleted')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Consents.consents", "Consents")} sub={$t("app.screens.Consents.what_you_agreed_to_and_when", "What you agreed to, and when")} />
      {!loaded ? <SkeletonCard media={false} /> : !c ? <LoadState offline={!online()} err={$t('app.ux6.load_failed', "Couldn't load this. Try again.")} onRetry={read} /> : (<>
        {(Object.keys(DOCS) as DocKey[]).map(d => { const x = c.documents[d]; if (!x) return null; return (
          <Card key={d} style={{ marginBottom: 10 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              <View style={{ flex: 1 }}>
                <Text style={T.h3}>{DOCS[d].title}</Text>
                <Text style={[T.small, { marginTop: 2 }]}>{x.accepted ? $t('app.screens.Consents.accepted_v', 'Accepted version {v} · {when}').replace('{v}', String(x.acceptedVersion)).replace('{when}', when(x.at)) : x.acceptedVersion ? $t('app.screens.Consents.accepted_old', 'You accepted version {v}. The current one is {now}').replace('{v}', String(x.acceptedVersion)).replace('{now}', String(x.current)) : d === 'marketing' || d === 'voice' || d === 'face' ? $t('app.screens.Consents.not_given', 'Not given') : $t('app.screens.Consents.not_yet', 'Not accepted yet')}</Text>
              </View>
              {d === 'marketing' ? <Toggle value={!!x.accepted} onChange={v => !busy && setMarketing(v)} label={$t("app.screens.Consents.offers_and_news", "Offers and news")} /> : d === 'voice' ? <Toggle value={!!x.accepted} onChange={v => !busy && setVoice(v)} label={$t("app.screens.Consents.voice_help", "Voice help")} /> : d === 'face' ? <Toggle value={!!x.accepted} onChange={v => !busy && setFace(v)} label={$t("app.screens.Consents.face_label", "My avatar from my photos")} /> : null}
            </View>
            {d === 'face' && x.acceptedVersion && !x.accepted ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={$t('app.screens.Consents.face_back', 'Take back my yes')} disabled={busy} onPress={() => void setFace(false)} /> : null}
            <Text style={[T.small, { marginTop: 6 }]}>{DOCS[d].what}</Text>
            <Pressable onPress={() => openDoc(d).then(ok => !ok && setMissing(m => ({ ...m, [d]: true })))} accessibilityRole="link" hitSlop={{ top: 13, bottom: 13 }} style={{ marginTop: 6 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Consents.read_it", "Read it →")}</Text></Pressable>
            {missing[d] ? <Text style={[T.small, { marginTop: 4 }]}>{NOT_PUBLISHED}</Text> : null}
            {histOn ? (() => { const mine = (hist ?? []).filter(h => h.document === d); const on = opened === d; return <>
              <Pressable onPress={() => (histErr ? loadHist() : setOpened(on ? null : d))} disabled={!histErr && !mine.length} accessibilityRole="button" accessibilityState={{ expanded: on }} style={{ minHeight: 44, justifyContent: 'center' }}>
                <Text style={{ color: histErr || mine.length ? linkInk() : C.inkSoft, fontWeight: '700' }}>{histErr ? $t('app.screens.Consents.hist_retry', 'Could not load the history. Try again') : !hist ? $t('app.screens.Consents.hist_loading', 'Loading the history…') : !mine.length ? $t('app.screens.Consents.hist_none', 'No history yet') : on ? $t('app.screens.Consents.hist_hide', 'Hide the history') : $t('app.screens.Consents.hist_show', 'Every version ({n})').replace('{n}', String(mine.length))}</Text>
              </Pressable>
              {on ? mine.map((h, i) => <Text key={i} style={[T.small, { marginTop: 2 }]}>{(h.accepted ? $t('app.screens.Consents.hist_yes', 'Agreed to version {v}') : $t('app.screens.Consents.hist_no', 'Withdrew version {v}')).replace('{v}', h.version)} · {dateTime(h.at, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })}</Text>) : null}
            </>; })() : null}
          </Card>); })}
        <WorkConsentRow navigation={navigation} />
        <MyVoices />
        <Card style={{ marginTop: S.sm }}>
          <Text style={T.h3}>{$t("app.screens.Consents.withdraw_terms_or_privacy_consent", "Withdraw Terms or Privacy consent")}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Consents.these_are_needed_to_run_your_account_so_", "These are needed to run your account, so withdrawing them means leaving LoopVib. You can delete your account (with a grace period) and download your data first.")}</Text>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 10 }}>
            <Btn small kind="ghost" title={$t("app.screens.Consents.download_my_data", "Download my data")} icon="download" onPress={() => navigation.navigate('MyData')} />
            <Btn small kind="danger" title={$t("app.screens.Consents.delete_account", "Delete account")} icon="trash" onPress={() => navigation.navigate('DeleteAccount')} />
          </View>
        </Card>
      </>)}
      {loaded && thanks ? <Card style={{ marginTop: S.sm }}>
        <Text style={T.h3}>{$t("app.screens.Consents.free_software", "Free software in LoopVib")}</Text>
        <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Consents.free_software_what", "The parts of this app that other people wrote and shared, with their names and licences.")}</Text>
        <Pressable onPress={() => Linking.openURL(thanks).catch(() => {})} accessibilityRole="link" hitSlop={{ top: 13, bottom: 13 }} style={{ marginTop: 6 }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.Consents.read_it", "Read it →")}</Text></Pressable>
      </Card> : null}
    </Screen>{toast}</View>
  );
}
