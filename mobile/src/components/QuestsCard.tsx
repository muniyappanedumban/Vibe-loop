// R167.11 VibeQuest missions (features.vibeQuest, OFF; server backend/app/vibequest.py, check-ins backend/app/quest_checkin.py): a short list of
// places set by staff; start one, and each place is ticked when you check in there after starting. Nothing is shown to anybody else.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { flash } from '../lib/flash';
import { call, online } from '../lib/api';
import { Card, Row } from './UI';
import { S, T } from '../theme/tokens';

type Q = { id: string; title: string; places: string[]; started: number | null; done: boolean[]; complete: boolean };

export function QuestsCard() {
  const on = useConfig(c => (c.cfg.features as any)?.vibeQuest === true); const [items, setItems] = useState<Q[]>([]);
  const load = () => { if (on && online()) call<{ items: Q[] }>('GET', '/quests').then(r => setItems(r.items ?? [])).catch(() => setItems([])); };
  useEffect(() => { setItems([]); load(); }, [on]);
  if (!on || !items.length) return null;
  const toggle = (q: Q) => call(q.started ? 'DELETE' : 'POST', `/quests/${q.id}/start`).then(load).catch((e: any) => flash(e?.message || $t("app.ux6.not_done", "That didn't work. Try again."), 'err'));
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{$t("app.components.QuestsCard.title", "Missions")}</Text>
    <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.components.QuestsCard.sub", "Visit the places and check in to tick them off")}</Text>
    {items.slice(0, 5).map(q => <Row key={q.id} icon="flag" title={q.title}
      sub={q.complete ? $t("app.components.QuestsCard.complete", "Done!") : q.started ? `${q.done.filter(Boolean).length}/${q.places.length} · ${q.places.filter((_, i) => !q.done[i]).join(', ')}` : $t("app.components.QuestsCard.tap_start", "Tap to start")}
      onPress={() => toggle(q)} />)}
  </Card>;
}
