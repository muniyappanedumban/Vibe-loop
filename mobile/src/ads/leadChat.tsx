// Owner 12 Dec, leads part B: open a Hush chat with a lead who agreed to be contacted (features.leadChat, OFF).
// The server checks consent and ownership; a stranger gets it as a message request, and blocks win.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { T } from '../theme/tokens';
import { Btn } from '../components/UI';
import { Card } from '../components/CompactCard';
import { moduleCall, ApiError } from '../lib/api';
const call = moduleCall('ads');   // X-Module: ads on every Ads Manager call (adsManagerApp)
import { useConfig } from '../lib/config';
import { switchModule } from '../components/ModuleSwitch';
import { num } from '../lib/locale';

export const leadChatPath = (lid: string) => `/business/leads/${encodeURIComponent(lid)}/chat`;

export function LeadChatBtn({ lid }: { lid: string }) {
  const on = useConfig(s => (s.cfg.features as any)?.leadChat === true);
  const nav = useNavigation<any>(); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  const open = async () => {
    setBusy(true); setErr(null);
    try { const r = await call<{ convId: string }>('POST', leadChatPath(lid), { module: 'hush' }); switchModule(nav, 'chat', { screen: 'ChatRoom', params: { id: r.convId } }); }
    catch (e: unknown) { setErr(e instanceof ApiError && e.message?.trim() ? e.message : 'The chat could not be opened. Try again.'); }
    finally { setBusy(false); }
  };
  return <>
    <Btn small kind="ghost" title={$t("app.ads.leadChat.chat_in_hush", "Chat in Hush")} style={{ marginTop: 10 }} disabled={busy} onPress={open} />
    {err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
  </>;
}

// vl5 audit #45: the web's "Make a Hush group for this form" in the app too. Same route (POST /lead-forms/{id}/auto-group): made once per
// form, run by its owner, every join asks the ban check; the size limit is the admin's leads joinCaps.group. Hidden while leadChat is off.
type MyForm = { id: string; name: string; join?: { kind: string; refId: string; auto?: boolean } | null };
export const autoGroupPath = (fid: string) => `/lead-forms/${encodeURIComponent(fid)}/auto-group`;
export const hasAutoGroup = (f: MyForm) => !!(f.join && f.join.kind === 'group' && f.join.auto);

export function FormGroups() {
  const on = useConfig(s => (s.cfg.features as any)?.leadChat === true);
  const [forms, setForms] = useState<MyForm[] | null>(null); const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ id: string; text: string } | null>(null);
  React.useEffect(() => { if (on) call<MyForm[]>('GET', '/lead-forms').then(setForms).catch(() => setForms([])); }, [on]);
  if (!on || !forms?.length) return null;
  const make = async (f: MyForm) => {
    setBusy(f.id); setMsg(null);
    try { const r = await call<{ join: MyForm['join']; cap: number }>('POST', autoGroupPath(f.id));
      setForms(cur => (cur ?? []).map(x => x.id === f.id ? { ...x, join: r.join } : x));
      setMsg({ id: f.id, text: `Group ready · up to ${num(r.cap, 3)} people` }); }
    catch (e: unknown) { setMsg({ id: f.id, text: e instanceof ApiError && e.message?.trim() ? e.message : 'The group could not be made. Try again.' }); }
    finally { setBusy(null); }
  };
  return <>
    <Text style={[T.h3, { marginTop: 16, marginBottom: 8 }]}>{$t("app.ads.leadChat.groups_for_your_forms", "Groups for your forms")}</Text>
    {forms.map(f => <Card key={f.id} style={{ marginBottom: 10 }}><View style={{ gap: 8 }}>
      <Text style={T.body}>{f.name}</Text>
      {hasAutoGroup(f) ? <Text style={T.small}>{$t("app.ads.leadChat.has_a_hush_group_people_who_answer_can_c", "Has a Hush group. People who answer can choose to join.")}</Text>
        : <Btn small kind="ghost" title={$t("app.ads.leadChat.make_a_hush_group_for_this_form", "Make a Hush group for this form")} disabled={busy === f.id} onPress={() => make(f)} />}
      {msg?.id === f.id ? <Text style={T.small} accessibilityLiveRegion="polite">{msg.text}</Text> : null}
    </View></Card>)}
  </>;
}
