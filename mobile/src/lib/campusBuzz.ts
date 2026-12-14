// L997 Campus Buzz (features.campusBuzz, OFF): college Towns. Pure helpers for the Hoods section.
export type College = { id: string; name: string; city: string; state: string; domains: string[]; town: string | null; member: boolean };

/** The address is on one of the college's domains (the server checks again). */
export function onCampusDomain(email: string, domains: string[]): boolean {
  const m = /^[^@\s]+@([^@\s]+)$/.exec(email.trim().toLowerCase());
  return !!m && domains.map(d => d.toLowerCase()).includes(m[1]);
}

export function campusPath(q: string): string {
  const t = q.trim().slice(0, 60);
  return t ? `/campus/colleges?q=${encodeURIComponent(t)}` : '/campus/colleges';
}

export function campusPlace(c: Pick<College, 'city' | 'state'>): string {
  return [c.city, c.state].filter(Boolean).join(', ');
}
