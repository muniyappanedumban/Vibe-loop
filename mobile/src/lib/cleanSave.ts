// The one line under "Save without watermark": what it costs this person now. Pure.
import { rupeeText } from './applyFee';
import type { MakerStatus } from './maker';
export function cleanLine(s: MakerStatus): string {
  if (s.unlimited) return 'Included for you';
  if ((s.freeLeft ?? 0) > 0) return s.freeLeft === 1 ? '1 free one left today' : `${s.freeLeft} free ones left today`;
  if ((s.credits ?? 0) > 0) return s.credits === 1 ? '1 left in your pack' : `${s.credits} left in your pack`;
  return s.nextPaise > 0 ? `${rupeeText(s.nextPaise)} for this one` : 'Not part of your plan';
}
