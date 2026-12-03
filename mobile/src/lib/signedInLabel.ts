/** Control Room sync card: the signed-in account by its @ID (email only as a fallback), never "null" (seen in a capture, 1 Dec). */
export const signedInLabel = (handle?: string | null, email?: string | null) => `Signed in · ${handle || email || 'your account'}`;
