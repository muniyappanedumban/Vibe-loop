// Opens a photo of this phone with the phone's own reader. Apart, because the web app has no such reader and its build can't read that package (nitro.web.ts).
export async function openImage(uri: string): Promise<any> { const { loadImage } = require('react-native-nitro-image'); return loadImage({ filePath: uri }); }
