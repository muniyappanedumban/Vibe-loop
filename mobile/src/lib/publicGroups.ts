// R44 #2 public group CHATS (vibeloop1 decision B, server vibeloop2 d3c20a46, features.publicGroups OFF by default).
// They are group chats that can be made public; Hoods stay local communities. The words keep the two apart.
export const CATEGORIES = ['friends', 'study', 'work', 'neighbourhood', 'hobbies', 'sports', 'music', 'faith', 'parents', 'health', 'local_business', 'other'] as const;
export type Category = typeof CATEGORIES[number];
export const catLabel = (c?: string | null) => (c ? c.replace('_', ' ').replace(/^\w/, x => x.toUpperCase()) : 'Other');
export const publicGroupsOn = (features: Record<string, unknown>) => features.publicGroups === true;
export const LABEL_GROUP = 'Public group chat', LABEL_HOOD = 'Local group (community)';
/** What the join answer means for the screen: open the chat, or say the admins were asked. */
export const joinResult = (r: any): { open: string } | { asked: true } => (r?.requested ? { asked: true } : { open: String(r?.id ?? '') });
