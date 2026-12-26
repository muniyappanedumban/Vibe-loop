// A drawing of react-native-svg as a PNG file on this phone (a week card for a story, my drawn face as a profile photo). Nothing is uploaded here.
import { Platform } from 'react-native';
export async function svgFile(svg: any, w: number, h: number, name: string): Promise<{ uri: string; w: number; h: number }> {
  if (!svg?.toDataURL) throw new Error('This phone could not make the picture');
  const raw = await new Promise<string>((ok, no) => { const t = setTimeout(() => no(new Error('This phone could not make the picture')), 6000); svg.toDataURL((d: string) => { clearTimeout(t); ok(d); }, { width: w, height: h }); }); const data = raw.replace(/^data:[^,]*,/, '').replace(/\s/g, '');
  if (Platform.OS === 'web') return { uri: `data:image/png;base64,${data}`, w, h };
  const F: any = await import('expo-file-system/legacy'); const uri = `${F.cacheDirectory}${name}-${Date.now()}.png`; await F.writeAsStringAsync(uri, data, { encoding: 'base64' }); return { uri, w, h };
}
