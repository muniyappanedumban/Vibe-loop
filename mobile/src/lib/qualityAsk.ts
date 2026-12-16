// The question "Quality for this upload" without the phone parts, so it can be tested. components/AskQuality shows it, lib/uploadQuality asks it.
import { create } from 'zustand';
import type { UploadQuality } from './uploadQuality';

type Answer = UploadQuality | null;
export const useAskQuality = create<{ ask: ((q: Answer) => void) | null }>()(() => ({ ask: null }));
export function answerQuality(q: Answer) { const done = useAskQuality.getState().ask; if (!done) return; useAskQuality.setState({ ask: null }); done(q); }
/** One question at a time: a second pick closes the first, which then picks nothing. */
export const askOnce = () => { answerQuality(null); return new Promise<Answer>(res => useAskQuality.setState({ ask: res })); };
export const bothSay = (features: any, mine: boolean) => features?.uploadQualityEach === true && mine;
/** Photo quality for the picker, 0 to 1. */
export const photoQuality = (q: UploadQuality) => (q === 'original' ? 1 : q === '1080p' ? 0.9 : 0.75);
