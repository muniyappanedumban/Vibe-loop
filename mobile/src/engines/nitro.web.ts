// The web app reads photos with the browser (glBake readPhoto, webCopy): nothing asks for this one.
export async function openImage(_uri: string): Promise<any> { throw new Error('not on the web'); }
