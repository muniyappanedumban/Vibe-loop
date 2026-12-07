// Who sits on the other side of a board game on this phone: a friend, or the computer (features.gameComputer, OFF).
import React from 'react';
import { View } from 'react-native';
import { Chip } from './UI';
import { S } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';

export function GameOpponent({ computer, onChange }: { computer: boolean; onChange: (computer: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).gameComputer === true);
  if (!on) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.sm }}>
    <Chip label={$t("app.components.GameOpponent.friend", "Friend on this phone")} active={!computer} onPress={() => onChange(false)} />
    <Chip label={$t("app.components.GameOpponent.computer", "Computer")} active={computer} onPress={() => onChange(true)} />
  </View>;
}
