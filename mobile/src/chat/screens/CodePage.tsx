// Simple version, duplicates row 14 (owner, 13 Dec): one page for codes. "My code" shows yours, "Scan" reads somebody else's; a link or a group's
// code is pasted under the camera. MyCode and QrJoin both open this page, each on its own tab, and keep their own code.
import React, { useState } from 'react';
import { View } from 'react-native';
import { t as $t } from '../../lib/config';
import { S } from '../../theme/tokens';
import { CHeader, CSegmented } from '../ui';

const K = 'app.chat.screens.CodePage.';
export type CodeTab = 'mine' | 'scan';
export function CodePage({ first, mine, scan }: { first: CodeTab; mine: (top: React.ReactNode) => React.ReactNode; /** left out while scanning is switched off */ scan?: (top: React.ReactNode) => React.ReactNode }) {
  const [tab, setTab] = useState<CodeTab>(first);
  const top = <><CHeader title={$t(K + 'title', 'My code')} />
    {scan ? <CSegmented options={[{ key: 'mine' as CodeTab, label: $t(K + 'title', 'My code') }, { key: 'scan' as CodeTab, label: $t(K + 'scan', 'Scan') }]} value={tab} onChange={setTab} style={{ marginBottom: S.lg }} /> : null}</>;
  return <View style={{ flex: 1 }}>{tab === 'scan' && scan ? scan(top) : mine(top)}</View>;
}
