// R44 #6 like / comment ON/OFF (contract with vibeloop2). The server folds the admin master switches
// (features.glowLikes / glowComments) into each post's likesOff / commentsOff, so the app has one rule per post.
// The author's per-post switches show only while features.postInteractionControls is exactly true (new feature: OFF by default).
export type Interactive = { likesOff?: boolean; commentsOff?: boolean };
export const canLike = (p: Interactive) => p.likesOff !== true;
export const canComment = (p: Interactive) => p.commentsOff !== true;
export const controlsOn = (features: Record<string, unknown>) => features.postInteractionControls === true;
export const LIKES_OFF = 'Likes are turned off for this Drop';
export const COMMENTS_OFF = 'Comments are turned off for this Drop';
