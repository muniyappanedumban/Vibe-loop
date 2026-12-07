// V3: the big emoji of a message plays its mood once. Motion place hush.r72_hush_messages_emoji_only_big_settle (off until the admin turns it on).
import React from 'react';
import { Fx, useMotion } from '../lib/motion';
import { BUBBLEMOJI } from './bubblemoji';
import { BubbleMoji } from './BubbleMojiView';
import { toneOf } from './toneRule';
export function ToneMoji({ id, size }: { id: number; size: number }) {
  const on = useMotion('hush.r72_hush_messages_emoji_only_big_settle');
  return <Fx on={on} kind={toneOf(BUBBLEMOJI[id - 1]?.category)} loop={false}><BubbleMoji id={id} size={size} /></Fx>;
}
