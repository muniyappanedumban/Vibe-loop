// Simple LoopVib: the person's own switch back to the full app ("More tools"). Shown in Settings (Glow and Hush) only while the
// admin has Simple on. Nothing is removed by Simple: this brings every tab, tool and shortcut back for this person, on all their phones.
import React from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Card, ToggleRow } from './UI';
import { t as $t, useConfig } from '../lib/config';
import { useStore } from '../store/useStore';
import { OwnLookCard } from './OwnLook';
import { setMoreTools } from '../lib/simple';

/** LoopVib names and places (ownNames) shares this spot, so the card is in every settings page. */
export function MoreTools() { return <><OwnLookCard /><MoreToolsCard /></>; }
function MoreToolsCard() {
  const on = useConfig(s => (s.cfg.features as any)?.simpleMode === true); const more = useStore(s => (s.settings as any)?.moreTools === true);
  if (!on) return null;
  return <Card style={{ marginBottom: 12 }}>
    <ToggleRow label={$t("app.components.MoreTools.title", "More tools")} value={more} onChange={setMoreTools} />
    <Text style={T.small}>{$t("app.components.MoreTools.note", "Off: the simple app, with the main things only. On: every tab, tool and shortcut. Nothing is deleted either way.")}</Text>
  </Card>;
}
