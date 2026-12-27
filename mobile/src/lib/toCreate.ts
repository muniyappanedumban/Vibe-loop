// A photo made on this phone goes to Create, into the same tray as the Gallery. Nothing is uploaded or posted here.
import { madeFile } from './artTray';
export async function toCreate(navigation: any, f: { uri: string; w: number; h: number }, name: string, mode?: 'story') { const file = await madeFile(f, `${name}-${Date.now()}.jpg`); navigation.navigate('Main', { screen: 'Create', params: { captured: [file], ...(mode ? { mode } : {}) } }, { pop: true }); }
