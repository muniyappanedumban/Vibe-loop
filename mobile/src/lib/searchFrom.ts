// R187 §3: search opened from a place in the app starts where that place is: Flicks on Videos, Drift on Posts, a profile on that person's posts.
export type From = 'home' | 'explore' | 'flicks' | 'drift' | 'stories' | 'profile';
const START: Record<From, string> = { home: 'all', explore: 'all', flicks: 'videos', drift: 'posts', stories: 'all', profile: 'all' };

export function searchParams(from: From, who?: { id: string; name?: string }): Record<string, string> {
  const p: Record<string, string> = { tab: START[from] ?? 'all' };
  if (from === 'profile' && who?.id) { p.author = who.id; if (who.name) p.authorName = who.name; }
  return p;
}

export const openSearch = (navigation: { navigate: (n: string, p?: object) => void }, from: From, who?: { id: string; name?: string }) =>
  navigation.navigate('SearchAll', searchParams(from, who));
