// Plain words when the phone did not give the microphone or the camera to a call (lib/callWait mediaWhy).
import { t as $t } from '../lib/config';
import { mediaWhy } from '../lib/callWait';
export function mediaWords(e: any, media: 'audio' | 'video' | string): string | null {
  const why = mediaWhy(e), cam = media === 'video'; if (!why) return null;
  if (why === 'not_allowed') return cam ? $t('app.chat.callWords.allow_cam', 'LoopVib may not use your camera or microphone. Allow both in the phone’s settings, then try again.') : $t('app.chat.callWords.allow_mic', 'LoopVib may not use your microphone. Allow it in the phone’s settings, then try again.');
  if (why === 'none') return cam ? $t('app.chat.callWords.no_cam', 'No camera or microphone was found.') : $t('app.chat.callWords.no_mic', 'No microphone was found.');
  return cam ? $t('app.chat.callWords.busy_cam', 'Another app is using your camera or microphone. Close it, then try again.') : $t('app.chat.callWords.busy_mic', 'Another app is using your microphone. Close it, then try again.');
}
