// The creator's refund rule, shown before paying. Not read = said so; nothing is claimed about it.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { call } from '../lib/api';
import { policyLine, type JarAnswer } from '../lib/earnTools';
export function RefundRule({ creatorId }: { creatorId: string }) {
  const [line, setLine] = useState('');
  useEffect(() => { let live = true; setLine(''); call<JarAnswer>('GET', `/creators/${creatorId}/tip-jar`).then(r => live && setLine(policyLine(r?.refundPolicy ?? null))).catch(() => live && setLine('The creator’s refund rule couldn’t be read. VibeLoop’s own refund rules always apply.')); return () => { live = false; }; }, [creatorId]);
  return <Text style={[T.small, { marginVertical: 8 }]}>{line || 'Reading the refund rule…'}</Text>;
}
