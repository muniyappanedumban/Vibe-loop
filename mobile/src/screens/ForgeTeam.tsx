import { withParams } from '../components/RouteGuard';
import { OffNote } from '../components/OffNote';
/* R167-06 VibeForge (tab vibeloop6): create one Drop together. The author invites up to 8 editors; an invited person says yes or no;
   anyone leaves any time. Your own off: Settings, or the switch at the bottom here. features.vibeForge, strict OFF. */
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { cleanHandle, forgeActions, forgeOn, type Editor } from '../lib/forge';
import { Btn, Card, Field, Header, LoadState, Screen } from '../components/UI';
import { Mark } from '../components/Mark';
import { C, S, T } from '../theme/tokens';

function ForgeTeamPage({ route }: any) {
  const on = useConfig(s => forgeOn(s.cfg.features)); const pid: string = route?.params?.id; const me = useSession(s => s.activeId) ?? '';
  const [d, setD] = useState<{ author: string; editors: Editor[]; max: number } | null>(null); const [loadErr, setLoadErr] = useState<string | null>(null); const [off, setOff] = useState<boolean | null>(null); const [offErr, setOffErr] = useState<string | null>(null);
  const [handle, setHandle] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = () => { if (!online()) return; setLoadErr(null); call<any>('GET', `/posts/${pid}/forge`).then(setD).catch((e: any) => { setD(null); setLoadErr(e?.message ?? $t("app.screens.ForgeTeam.load_failed", "Couldn't load the team.")); }); setOffErr(null); call<any>('GET', '/me/forge').then(r => setOff(!!r?.off)).catch((e: any) => setOffErr(e?.message ?? null)); };
  useEffect(() => { if (on && pid) load(); }, [on, pid]);
  const go = (p: Promise<any>, ok: string) => { setBusy(true); setMsg(null); p.then(() => { setMsg({ ok: true, t: ok }); load(); }).catch((e: any) => setMsg({ ok: false, t: e?.message ?? $t("app.screens.ForgeTeam.not_done", "That didn't work. Try again.") })).finally(() => setBusy(false)); };
  const invite = async () => {
    const h = cleanHandle(handle); if (!h) return;
    go(call('POST', `/posts/${pid}/forge/invite`, { handle: h }), $t("app.screens.ForgeTeam.invited", "Invited. They get one notice."));
  };
  const a = d ? forgeActions(me, d.author, d.editors) : null; const team = (d?.editors ?? []).filter(e => e.status !== 'declined');
  return <Screen>
    <Header title={$t("app.screens.ForgeTeam.title", "Create together")} sub={$t("app.screens.ForgeTeam.sub", "People who may edit this Drop with you")} />
    {!on ? <OffNote text={$t("app.screens.ForgeTeam.off", "Creating together isn't available right now.")} /> : <>
      <Card>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Mark id="VL_MODULE_VIBEFORGE" size={22} /><Text style={T.h3}>{$t("app.screens.ForgeTeam.team", "Team")}</Text></View>
        {loadErr ? <View style={{ marginTop: S.sm }}><Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{loadErr}</Text><Btn small kind="ghost" title={$t("app.screens.ForgeTeam.retry", "Try again")} onPress={load} style={{ marginTop: S.sm }} /></View>
          : !d ? <LoadState loading={online()} offline={!online()} onRetry={load} />
          : !team.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.ForgeTeam.none", "Nobody else edits this Drop yet.")}</Text>
          : team.map(e => <View key={e.userId} style={{ flexDirection: 'row', alignItems: 'center', marginTop: S.sm }}>
            <Text style={[T.body, { flex: 1 }]}>{e.name} (@{e.handle}) · {e.status === 'accepted' ? $t("app.screens.ForgeTeam.editing", "editing") : $t("app.screens.ForgeTeam.waiting", "waiting for a yes")}</Text>
            {a?.canRemove(e) ? <Btn small kind="ghost" title={$t("app.screens.ForgeTeam.remove", "Remove")} disabled={busy} onPress={() => go(call('DELETE', `/posts/${pid}/forge/${e.userId}`), $t("app.screens.ForgeTeam.removed", "Removed"))} /> : null}
          </View>)}
        {a?.canAccept ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
          <Btn title={$t("app.screens.ForgeTeam.yes", "Yes, edit together")} disabled={busy} onPress={() => go(call('POST', `/posts/${pid}/forge/accept`), $t("app.screens.ForgeTeam.joined", "You can edit this Drop now"))} />
          <Btn kind="ghost" title={$t("app.screens.ForgeTeam.no", "No thanks")} disabled={busy} onPress={() => go(call('DELETE', `/posts/${pid}/forge/${me}`), $t("app.screens.ForgeTeam.said_no", "Said no. They can't ask again for this Drop."))} />
        </View> : null}
        {a?.canLeave && !a.canAccept ? <Btn kind="ghost" title={$t("app.screens.ForgeTeam.leave", "Leave")} disabled={busy} style={{ marginTop: S.md }} onPress={() => go(call('DELETE', `/posts/${pid}/forge/${me}`), $t("app.screens.ForgeTeam.left", "You left"))} /> : null}
      </Card>
      {a?.canInvite ? <Card style={{ marginTop: S.md }}>
        <Field label={$t("app.screens.ForgeTeam.invite_label", "Invite by @ID")} value={handle} onChangeText={setHandle} autoCapitalize="none" />
        <Btn title={$t("app.screens.ForgeTeam.invite", "Invite")} disabled={busy || !cleanHandle(handle)} onPress={invite} style={{ marginTop: S.sm }} />
      </Card> : null}
      {off === null ? (offErr && !loadErr ? <LoadState err={offErr} onRetry={load} /> : null) : <Card style={{ marginTop: S.md }}>
        <Text style={T.small}>{off ? $t("app.screens.ForgeTeam.you_off", "You turned invitations off. Nobody can invite you.") : $t("app.screens.ForgeTeam.you_on", "People can invite you to create together.")}</Text>
        <Btn small kind="ghost" title={off ? $t("app.screens.ForgeTeam.turn_on", "Allow invitations") : $t("app.screens.ForgeTeam.turn_off", "Turn invitations off")} disabled={busy} style={{ marginTop: S.sm }}
          onPress={() => go(call('PUT', '/me/forge', { off: !off }), off ? $t("app.screens.ForgeTeam.allowed", "Invitations allowed") : $t("app.screens.ForgeTeam.turned_off", "Invitations off. Open ones ended."))} />
      </Card>}
      {msg ? <Text accessibilityRole={msg.ok ? undefined : 'alert'} style={[T.small, { marginTop: S.sm, color: msg.ok ? C.ink : C.danger }]}>{msg.t}</Text> : null}
    </>}
  </Screen>;
}
export const ForgeTeam = withParams(ForgeTeamPage, ['id'], 'Create together');
