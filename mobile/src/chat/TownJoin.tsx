// Joining a Hood from an invitation (or as a visitor of an open one). A closed Hood shows only its name, words and rules until one has joined.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { chat, type Town } from './useChat';
import { CBtn, CCard, CHeader, CScreen, ct } from './ui';

type Door = Pick<Town, 'id' | 'name' | 'about' | 'members' | 'rules'> & { approval?: boolean; requested?: boolean };
export function TownJoin({ id, code, town, show, onIn }: { id: string; code?: string; town?: Town; show: (m: string, err?: boolean) => void; onIn: () => void }) {
  const [door, setDoor] = useState<Door | null>(town ?? null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [asked, setAsked] = useState(false);
  const load = () => { if (town) return; setErr(null); call<Door>('POST', `/towns/${encodeURIComponent(id)}/invited`, { code: code ?? '' }).then(setDoor).catch(e => setErr(e?.message ?? $t("app.chat.TownJoin.closed", "This Hood can't be opened."))); };
  useEffect(load, [id, code]);      // the code is never put in an address
  const join = async () => {
    setBusy(true);
    try {
      const r = await chat.joinTown(id, code, true);
      if (r?.requested) { setAsked(true); show($t("app.chat.TownJoin.asked", "The Hood's moderators were asked to let you in.")); } else { show($t("app.chat.TownJoin.joined", "You joined the Hood.")); onIn(); }
    } catch (e: any) { show(e?.message ?? $t("app.chat.TownJoin.failed", "You couldn't join. Try again."), true); } finally { setBusy(false); }
  };
  const waits = asked || !!(town ?? door)?.requested;
  const card = door ? <CCard style={{ marginBottom: 14 }}>
    {town ? null : <Text style={ct.h3}>{door.name}</Text>}
    {!town && door.about ? <Text style={[ct.small, { marginTop: 4 }]}>{door.about}</Text> : null}
    {door.rules ? <View style={{ marginTop: town ? 0 : 12 }}><Text style={ct.tiny}>{$t("app.chat.TownJoin.rules", "HOOD RULES")}</Text><Text style={[ct.small, { marginTop: 4 }]}>{door.rules}</Text></View> : null}
    <CBtn style={{ marginTop: 14 }} disabled={busy || waits} onPress={join}
      title={waits ? $t("app.chat.TownJoin.waiting", "Waiting for the moderators") : door.rules ? $t("app.chat.TownJoin.accept", "I accept the rules, join") : $t("app.chat.TownJoin.join", "Join this Hood")} />
  </CCard> : null;
  if (town) return card;
  return <CScreen><CHeader title={$t("app.chat.TownJoin.title", "Hood invitation")} />
    {card ?? <><Text accessibilityRole={err ? 'alert' : undefined} style={ct.small}>{err ?? $t("app.chat.TownJoin.loading", "Loading…")}</Text>
      {err ? <CBtn small kind="ghost" title={$t("app.chat.TownJoin.again", "Try again")} style={{ marginTop: 12, alignSelf: 'flex-start' }} onPress={load} /> : null}</>}
  </CScreen>;
}
