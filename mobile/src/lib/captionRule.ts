// Owner 30 Nov: captions and collaborators are optional wherever media is posted (Glow and Hush).
// Text is needed only when there is nothing else to post. Safety checks (age, consent, rights) are separate and stay.
export const captionMissing = (text: string | null | undefined, hasMedia: boolean) => !hasMedia && !(text ?? '').trim();
