// An error in Hush with a way on: the words we have and "Try again". The look CallsTop, CommunityTools and Board already use, written once.
import { t as $t } from '../lib/config';
import React from 'react';
import { Text } from 'react-native';
import { S } from '../theme/tokens';
import { CBtn, CCard, ct } from './ui';

export const Again = ({ text, onPress }: { text: string; onPress: () => void }) => <CCard style={{ gap: S.sm, marginBottom: S.md }}><Text accessibilityRole="alert" style={ct.small}>{text}</Text>
  <CBtn small kind="ghost" title={$t('app.components.UI.try_again', 'Try again')} onPress={onPress} style={{ alignSelf: 'flex-start' }} /></CCard>;
