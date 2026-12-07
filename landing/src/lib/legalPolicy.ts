// The published legal policy from the server (admin-managed, versioned). Returns null when it can't be read, so the page
// falls back to its built-in text.
import { config } from '../config';

export type PublishedPolicy = { title: string; body: string; summary: string; updatedAt?: number };

export async function fetchPublishedPolicy(slug: string, fetchImpl: typeof fetch = fetch): Promise<PublishedPolicy | null> {
  try {
    const r = await fetchImpl(`${config.apiBaseUrl}/pages/${encodeURIComponent(slug)}`, { headers: { Accept: 'application/json' } });
    if (!r.ok) return null;
    const j = (await r.json()) as Partial<PublishedPolicy & { published: boolean }>;
    if (j.published !== true || typeof j.body !== 'string' || !j.body.trim()) return null;
    return { title: j.title ?? '', body: j.body, summary: j.summary ?? '' };
  } catch {
    return null;
  }
}
