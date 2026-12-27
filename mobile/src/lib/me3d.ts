// My 3D person (owner 27 Dec 2026, switch features.me3d, OFF): the address of the page our server gives (backend app/me3d_page.py).
// The page asks the server only for its own files; the app sends it nothing of the person.
export const me3dAddress = (server: string) => `${server.replace(/\/$/, '')}/me3d`;
