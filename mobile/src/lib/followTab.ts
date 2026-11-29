/** A link can carry any ?tab=; it becomes part of the request path, so only the two real lists are accepted. */
export const followTab = (v: unknown): 'followers' | 'following' => (v === 'following' ? 'following' : 'followers');
