// Upload quality (INDIA-010): 720p (saves data), 1080p HD, or Original. Kept on this device.
// Honest limits: photo/video upload maxima come from the admin (limits.photoUploadMaxMB / videoUploadMaxMB, R96; defaults 5/50); posted videos are rendered for playback at up to
// 1280 px tall (render.MAX_HEIGHT). Android hands us the original video file whatever you pick; the resize choice for
// video applies on iPhone (export preset). Photos: Original skips our re-compression (quality 1).
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { mediaLimitsMB } from './uploadLoop';
import { repaired, oneOf } from './prefsRepair';

export type UploadQuality = '720p' | '1080p' | 'original';
export const UPLOAD_QUALITY: { key: UploadQuality; label: string; sub: string }[] = [
  { key: '720p', label: '720p', sub: 'Smallest files — best on mobile data' },
  { key: '1080p', label: '1080p HD', sub: 'Sharper; bigger uploads' },
  { key: 'original', label: 'Original', sub: 'No extra compression from us' },
];
export const qualitySub = (q: UploadQuality, limits?: any) => { const o = UPLOAD_QUALITY.find(x => x.key === q); if (!o) return ''; if (q !== 'original') return o.sub; const m = mediaLimitsMB(limits); return `${o.sub} (${m.photo} MB photo / ${m.video} MB video limit)`; };
export const useUploadQuality = create<{ q: UploadQuality; each: boolean; set: (q: UploadQuality) => void; setEach: (v: boolean) => void }>()(persist(set => ({ q: '1080p', each: false, set: q => set({ q }), setEach: each => set({ each }) }),
  { name: 'vibeloop-upload-quality', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ q: s.q, each: s.each }) as any, ...repaired<any>({ q: oneOf(UPLOAD_QUALITY.map(o => o.key)), each: (v: unknown) => typeof v === 'boolean' }) }));

/** Ask for each upload (owner "OK all", 15 Dec): the admin's switch uploadQualityEach and this person's own "Ask each time". */
export const askEachOn = (features: any) => features?.uploadQualityEach === true && useUploadQuality.getState().each;
/** The question itself is components/AskQuality (App.tsx shows it). One at a time: a second pick closes the first. */
export const useAskQuality = create<{ ask: ((q: UploadQuality | null) => void) | null }>()(() => ({ ask: null }));
export function answerQuality(q: UploadQuality | null) { const done = useAskQuality.getState().ask; if (!done) return; useAskQuality.setState({ ask: null }); done(q); }
/** The choice for one upload, or null when the person closes the question (nothing is picked then). Web has no sheet: the usual choice. */
export async function askQuality(): Promise<UploadQuality | null> {
  if (Platform.OS === 'web') return useUploadQuality.getState().q;
  answerQuality(null);
  const q = await new Promise<UploadQuality | null>(res => useAskQuality.setState({ ask: res }));
  if (q) await new Promise(r => setTimeout(r, 400));   // iOS can't open the photo picker while the sheet is still closing
  return q;
}

/** Picker options for the current choice. */
export function pickerQuality(one?: UploadQuality): Pick<ImagePicker.ImagePickerOptions, 'quality' | 'videoExportPreset'> {
  const q = one ?? useUploadQuality.getState().q;
  const photo = q === 'original' ? 1 : q === '1080p' ? 0.9 : 0.75;
  if (Platform.OS !== 'ios') return { quality: photo };
  return { quality: photo, videoExportPreset: q === 'original' ? ImagePicker.VideoExportPreset.Passthrough : q === '1080p' ? ImagePicker.VideoExportPreset.H264_1920x1080 : ImagePicker.VideoExportPreset.H264_1280x720 };
}
/** Hush "Original quality" (features.chatMultiSend): photos at quality 1, videos passed through, whatever the saved choice. */
export function originalQuality(): Pick<ImagePicker.ImagePickerOptions, 'quality' | 'videoExportPreset'> {
  return Platform.OS === 'ios' ? { quality: 1, videoExportPreset: ImagePicker.VideoExportPreset.Passthrough } : { quality: 1 };
}
export const qualityNote = (limits?: any) => { const m = mediaLimitsMB(limits); return `Posted videos are rendered to at most 1280 px tall (720p for vertical video). On Android the video file is sent as recorded; 720p/1080p resizing for video works on iPhone. Photos up to ${m.photo} MB, videos up to ${m.video} MB.`; };
