// Upload quality (INDIA-010): 720p (saves data), 1080p HD, or Original. Kept on this device.
// Honest limits: photos max 5 MB and videos max 50 MB on upload; posted videos are rendered for playback at up to
// 1280 px tall (render.MAX_HEIGHT). Android hands us the original video file whatever you pick; the resize choice for
// video applies on iPhone (export preset). Photos: Original skips our re-compression (quality 1).
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';
import * as ImagePicker from 'expo-image-picker';

export type UploadQuality = '720p' | '1080p' | 'original';
export const UPLOAD_QUALITY: { key: UploadQuality; label: string; sub: string }[] = [
  { key: '720p', label: '720p', sub: 'Smallest files — best on mobile data' },
  { key: '1080p', label: '1080p HD', sub: 'Sharper; bigger uploads' },
  { key: 'original', label: 'Original', sub: 'No extra compression from us (5 MB photo / 50 MB video limit)' },
];
export const useUploadQuality = create<{ q: UploadQuality; set: (q: UploadQuality) => void }>()(persist(set => ({ q: '1080p', set: q => set({ q }) }),
  { name: 'vibeloop-upload-quality', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ q: s.q }) as any }));

/** Picker options for the current choice. */
export function pickerQuality(): Pick<ImagePicker.ImagePickerOptions, 'quality' | 'videoExportPreset'> {
  const q = useUploadQuality.getState().q;
  const photo = q === 'original' ? 1 : q === '1080p' ? 0.9 : 0.75;
  if (Platform.OS !== 'ios') return { quality: photo };
  return { quality: photo, videoExportPreset: q === 'original' ? ImagePicker.VideoExportPreset.Passthrough : q === '1080p' ? ImagePicker.VideoExportPreset.H264_1920x1080 : ImagePicker.VideoExportPreset.H264_1280x720 };
}
export const QUALITY_NOTE = 'Posted videos are rendered to at most 1280 px tall (720p for vertical video). On Android the video file is sent as recorded; 720p/1080p resizing for video works on iPhone. Photos up to 5 MB, videos up to 50 MB.';
