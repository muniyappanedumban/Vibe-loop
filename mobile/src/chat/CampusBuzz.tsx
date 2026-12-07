// L997 Campus Buzz (features.campusBuzz, OFF): a "Campus" section on Hoods. Find your college (the list staff keep), join its Town with a code
// sent to your college e-mail (POST /campus/verify/start + /confirm), or ask its moderators (the ordinary Hood join, always a request here).
// Adults only (the server says why). Nothing at all while OFF.
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { S } from '../theme/tokens';
import { CCard, CBtn, CInput, ct } from './ui';
import { chat } from './useChat';
import { College, onCampusDomain, campusPath, campusPlace } from '../lib/campusBuzz';

export function CampusBuzz({ navigation, show }: { navigation: any; show: (m: string, bad?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).campusBuzz === true);
  const [q, setQ] = useState(''); const [items, setItems] = useState<College[] | null>(null); const [open, setOpen] = useState<string | null>(null);
  const [email, setEmail] = useState(''); const [code, setCode] = useState(''); const [sent, setSent] = useState(false); const [busy, setBusy] = useState(false);
  if (!on || !online()) return null;
  const find = () => call<{ items: College[] }>('GET', campusPath(q)).then(r => setItems(r.items)).catch(e => show(e.message, true));
  const pick = (id: string) => { setOpen(open === id ? null : id); setEmail(''); setCode(''); setSent(false); };
  const start = (c: College) => {
    if (!onCampusDomain(email, c.domains)) return show($t("app.chat.CampusBuzz.wrong_domain", "Use your college e-mail address"), true);
    setBusy(true); call<any>('POST', '/campus/verify/start', { college: c.id, email: email.trim() }).then(r => { setSent(true); if (r?.demoCode) setCode(r.demoCode); }).catch(e => show(e.message, true)).finally(() => setBusy(false));
  };
  const confirm = () => { setBusy(true); call<any>('POST', '/campus/verify/confirm', { code: code.trim() }).then(async r => { await chat.loadTowns().catch(() => {}); navigation.navigate('TownRoom', { id: r.town }); }).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const ask = (c: College) => { if (c.town) chat.joinTown(c.town, undefined, true).then(() => show($t("app.chat.CampusBuzz.asked", "Request sent to the college Town's moderators"))).catch(e => show(e.message, true)); };
  return (
    <View style={{ marginBottom: S.md }}>
      <Text style={[ct.tiny, { marginBottom: S.sm }]}>{$t("app.chat.CampusBuzz.title", "CAMPUS")}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><CInput placeholder={$t("app.chat.CampusBuzz.search", "Find your college")} value={q} onChangeText={setQ} onSubmitEditing={find} /></View><CBtn small title={$t("app.chat.CampusBuzz.find", "Find")} onPress={find} style={{ height: 50 }} /></View>
      {items && !items.length ? <Text style={ct.small}>{$t("app.chat.CampusBuzz.none", "No college by that name yet.")}</Text> : null}
      {(items ?? []).map(c => (
        <CCard key={c.id} onPress={() => (c.member && c.town ? navigation.navigate('TownRoom', { id: c.town }) : pick(c.id))} style={{ marginTop: S.sm }} holds>
          <Text style={ct.h3}>{c.name}</Text><Text style={ct.small}>{campusPlace(c)}{c.member ? ` · ${$t("app.chat.CampusBuzz.member", "You're in")}` : ''}</Text>
          {open === c.id && !c.member ? <View style={{ marginTop: S.sm }}>
            {!sent ? <><CInput placeholder={`you@${c.domains[0] ?? ''}`} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
              <CBtn small disabled={busy} title={$t("app.chat.CampusBuzz.send_code", "Send a code to this e-mail")} onPress={() => start(c)} /></>
            : <><CInput placeholder={$t("app.chat.CampusBuzz.code", "6-digit code")} value={code} onChangeText={setCode} keyboardType="number-pad" maxLength={6} />
              <CBtn small disabled={busy || code.trim().length !== 6} title={$t("app.chat.CampusBuzz.join", "Join")} onPress={confirm} /></>}
            {c.town ? <CBtn small kind="ghost" title={$t("app.chat.CampusBuzz.ask", "No college e-mail? Ask the moderators")} onPress={() => ask(c)} style={{ marginTop: 6 }} /> : null}
          </View> : null}
        </CCard>))}
    </View>
  );
}
