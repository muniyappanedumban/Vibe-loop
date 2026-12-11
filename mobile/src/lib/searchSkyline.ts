// R190 Skyline, Search (owner's choice 1): a rounded search pill with the search mark, quiet section titles, Skyline card corners.
// Pure: the screen passes useSkyline('glow'); null (skyline OFF) gives null, and the screen keeps today's look.
type Sky = { c: { surface2: string; ink: string; inkSoft: string; line: string }; type: { body: object; h3: object }; radius: { pill: number; card: number }; space: { md: number; l: number }; font: { heading: string } } | null;

export function searchLook(sky: Sky) {
  if (!sky) return null;
  return {
    bar: { flexDirection: 'row' as const, alignItems: 'center' as const, gap: 8, minHeight: 48, borderRadius: sky.radius.pill, backgroundColor: sky.c.surface2, paddingHorizontal: sky.space.l, marginBottom: sky.space.md },
    input: { flex: 1, color: sky.c.ink, ...sky.type.body, paddingVertical: 10 },
    icon: sky.c.inkSoft,
    title: { ...sky.type.h3, fontFamily: sky.font.heading, color: sky.c.ink, marginBottom: 6 },
    card: { borderRadius: sky.radius.card, marginBottom: sky.space.md },
  };
}
