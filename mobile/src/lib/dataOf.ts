// A picture from an address as text in the page itself (data:): a drawing that becomes a file (DesignSheet, lib/svgFile) only holds what is in it, never what is still loading.
import { Platform } from 'react-native';
export async function dataOf(uri: string): Promise<string> {
  if (uri.startsWith('data:')) return uri;
  if (Platform.OS === 'web') { const r = await fetch(uri); if (!r.ok) throw new Error('The picture could not be loaded'); const b = await r.blob(); return new Promise((ok, no) => { const f = new FileReader(); f.onload = () => ok(String(f.result)); f.onerror = () => no(new Error('The picture could not be loaded')); f.readAsDataURL(b); }); }
  const F: any = await import('expo-file-system/legacy'), kind = /\.(webp|jpe?g)(\?|$)/i.exec(uri)?.[1]?.toLowerCase() ?? 'png', mime = `image/${kind === 'jpg' ? 'jpeg' : kind}`; if (uri.startsWith('file:')) return `data:${mime};base64,${await F.readAsStringAsync(uri, { encoding: 'base64' })}`;
  const to = `${F.cacheDirectory}pic-${Date.now()}.${kind}`; try { const out = await F.downloadAsync(uri, to); if (out.status >= 400) throw new Error('The picture could not be loaded'); return `data:${mime};base64,${await F.readAsStringAsync(to, { encoding: 'base64' })}`; } finally { F.deleteAsync(to, { idempotent: true }).catch(() => {}); }
}
