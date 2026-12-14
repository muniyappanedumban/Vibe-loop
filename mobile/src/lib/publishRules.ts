// R187 section 18: which media each destination takes, enforced when features.publishRules is ON (OFF = today's behaviour).
// Pure: no React, no network. The destinations are the post modes the composer already has: a Drop (post), a Blink (story), a thought (text only).
// Drift is not a destination: a Drop shows in Drift (owner, 8 Dec). Flicks has its own screen and is not checked here.
export type Destination = 'post' | 'story' | 'thought' | 'flick';
export type Media = { photos: number; videos: number };

/** Null when the media fits the destination, else the reason in plain words. */
export function publishProblem(dest: Destination, m: Media, maxPhotos = 10): string | null {
  const photos = Math.max(0, m.photos | 0), videos = Math.max(0, m.videos | 0), total = photos + videos;
  if (dest === 'thought') return total ? 'A thought is text only. Remove the photo or video, or share it as a post.' : null;
  if (dest === 'flick') return videos === 1 && photos === 0 ? null : 'A video post takes one video and no photos.';
  if (dest === 'story') {
    if (total > 1) return 'A story takes one photo or one video.';
    return null;
  }
  // post: a carousel of photos, or one video; never photos and a video together
  if (videos > 1) return 'A post takes one video. Remove the extra video.';
  if (videos === 1 && photos > 0) return 'A post is photos or one video, not both.';
  if (photos > maxPhotos) return `A post takes up to ${maxPhotos} photos.`;
  return null;
}
